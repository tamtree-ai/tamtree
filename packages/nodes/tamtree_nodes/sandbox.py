"""SEC-D1 sandbox primitives for `SubprocessToolRuntime` (T2.1).

SEC-D1 (architecture doc §7.1.D) is *normative* and leaves no security judgment
to this module: dedicated non-root UID, environment cleared to `PATH` plus
explicit passthrough, fresh per-invocation temp CWD deleted after, the five
rlimits, own process group killed as a group at `timeout_s`+2 s grace, 10 MB
stdin/stdout caps (over-cap = node error, never truncation), and network off via
`unshare(CLONE_NEWNET)` where the platform supports it with a logged warning
where it doesn't — with `lo` brought up inside that namespace, so a tool may
talk to itself and to nothing else (`_bring_up_loopback`). The two need
different capabilities: `unshare` needs `CAP_SYS_ADMIN`, bringing `lo` up needs
`CAP_NET_ADMIN`, and each is probed and warned about on its own.

The controls live here rather than in `code.py` because they are
language-agnostic: the JavaScript runtime (T2.2) spawns a different binary
through the *same* wrapper, so neither language can drift onto a weaker sandbox.
"""

from __future__ import annotations

import asyncio
import contextlib
import ctypes
import ctypes.util
import functools
import logging
import os
import shutil
import signal
import sys
import tempfile
from collections.abc import Callable, Sequence

__all__ = [
    "DEFAULT_FSIZE_BYTES",
    "MAX_PAYLOAD_BYTES",
    "PayloadTooLarge",
    "SandboxResult",
    "UnsafeWorkdirPath",
    "loopback_in_netns_available",
    "netns_isolation_available",
    "run_sandboxed",
    "safe_workdir_path",
    "sandbox_env",
]

logger = logging.getLogger(__name__)

# SEC-D1: 10 MB each way. Over-cap is a node error, not truncation — silently
# trimming a result would hand the next step a plausible-looking short answer.
MAX_PAYLOAD_BYTES = 10 * 1024 * 1024

_RLIMIT_NPROC = 64
#: SEC-D1 default max file size a sandboxed step may write. The opt-in P14 T7
#: `materialize_binaries` path raises this per-invocation for media outputs.
DEFAULT_FSIZE_BYTES = 64 * 1024 * 1024
_RLIMIT_NOFILE = 256

_KILL_GRACE_S = 2.0

_CLONE_NEWNET = 0x40000000

#: Env vars a deployment may pass through to sandboxed code, on top of `PATH`.
#: Everything else is cleared (MC-2) — the worker's environment holds DB URLs,
#: object-store keys, and the master encryption key.
_ENV_PASSTHROUGH = ("TAMTREE_SANDBOX_PASSTHROUGH",)


class PayloadTooLarge(Exception):
    """Raised when stdin or stdout exceeds `MAX_PAYLOAD_BYTES`."""

    def __init__(self, channel: str) -> None:
        super().__init__(channel)
        self.channel = channel


class UnsafeWorkdirPath(Exception):
    """A materialized-file name resolves outside the per-invocation workdir
    (traversal or symlink escape). SEC-D1: a node error, never a silent skip."""


def safe_workdir_path(workdir: str, name: str) -> str:
    """Resolve `name` against `workdir` and confirm it stays inside it (P14 T7).

    Rejects absolute paths, `..` traversal, and symlink escape by comparing the
    real, resolved path against the real workdir prefix — the same per-segment
    discipline the `WorkspaceObjectStore` (T1) applies to storage keys. Callers
    use this for both materialized inputs (runtime-named, trusted — defense in
    depth) and declared outputs (code-named, untrusted)."""
    if not name or os.path.isabs(name):
        raise UnsafeWorkdirPath(name)
    root = os.path.realpath(workdir)
    target = os.path.realpath(os.path.join(root, name))
    if target != root and not target.startswith(root + os.sep):
        raise UnsafeWorkdirPath(name)
    return target


class SandboxResult:
    __slots__ = ("output_files", "returncode", "stderr", "stdout", "timed_out")

    def __init__(
        self,
        *,
        returncode: int,
        stdout: bytes,
        stderr: bytes,
        timed_out: bool,
        output_files: dict[str, bytes] | None = None,
    ) -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        self.timed_out = timed_out
        # P14 T7: bytes read back from the workdir by a `collect` callback
        # before teardown (the code-node `materialize_binaries` path). Empty on
        # every non-materializing run.
        self.output_files = output_files or {}


def sandbox_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """SEC-D1 environment: `PATH` plus the explicit passthrough allowlist.

    `extra` is for values the *runtime* needs rather than the user's code — a
    package cache location, for instance. It is applied last but is still an
    allowlist: nothing from the worker's own environment reaches the sandbox
    unless it is named here or in the passthrough list.
    """
    env = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin")}
    for name in _ENV_PASSTHROUGH:
        value = os.environ.get(name)
        if value is not None:
            env[name] = value
    env.update(extra or {})
    return env


def _unshare_netns() -> None:
    libc_name = ctypes.util.find_library("c")
    if libc_name is None:  # pragma: no cover - no libc means no unshare either
        raise OSError("libc not found")
    libc = ctypes.CDLL(libc_name, use_errno=True)
    try:
        unshare = libc.unshare
    except AttributeError as error:  # no such syscall (macOS)
        raise OSError("unshare is not available on this platform") from error
    if unshare(_CLONE_NEWNET) != 0:
        raise OSError(ctypes.get_errno(), "unshare(CLONE_NEWNET) failed")


def _bring_up_loopback() -> None:
    """Bring `lo` up inside the *new* network namespace.

    A fresh netns arrives with a loopback interface that exists and is **down**,
    so a process in it cannot even talk to itself. That is more isolation than
    SEC-D1 asks for and it breaks a whole class of legitimate tool: anything
    that serves its own content to its own child over `127.0.0.1` — a browser
    renderer serving a bundle, a language server, a local test harness — dies
    with `ENETUNREACH` rather than being contained.

    Bringing it up weakens nothing. The namespace still has no route, no
    address and no interface to the outside world; `lo` reaches this process
    tree and nothing else, not the host, not another tenant, not another
    sandboxed step. The alternative — leaving it down — does not deny any
    capability an attacker wants, it only denies one honest tools need.

    Runs inside the child, after `unshare` and while still privileged.
    `SIOCSIFFLAGS` needs `CAP_NET_ADMIN` over the namespace — and because no
    user namespace is created, the new netns is owned by the *initial* user
    namespace, so that means `CAP_NET_ADMIN` on the worker itself. Creating
    the netns does **not** confer it: a container granted only `SYS_ADMIN` (the
    grant `unshare` needs) gets EPERM here, a namespace with `lo` down, and
    tools that fail with `ENETUNREACH` on their own loopback. The caller
    suppresses the error so the step still runs isolated;
    `loopback_in_netns_available` is the probe that turns it into a warning
    naming the missing capability (V3.5 acceptance, short-video renderer).
    """
    import fcntl
    import socket
    import struct

    siocgifflags, siocsifflags, iff_up = 0x8913, 0x8914, 0x1
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        request = struct.pack("16sh", b"lo", 0)
        flags = struct.unpack("16sh", fcntl.ioctl(sock.fileno(), siocgifflags, request))[1]
        fcntl.ioctl(sock.fileno(), siocsifflags, struct.pack("16sh", b"lo", flags | iff_up))
    finally:
        sock.close()


@functools.cache
def netns_isolation_available() -> bool:
    """Whether this host can put sandboxed code in an empty network namespace.

    Probed once in a forked child so the answer is real rather than assumed:
    `unshare(CLONE_NEWNET)` needs `CAP_SYS_ADMIN`, which a container may or may
    not have. Where it is unavailable the audit-hook deny (Python) and runtime
    permission flags (JavaScript, T2.2) still apply — but they are in-process
    defenses, so the operator gets a warning rather than silent downgrade.
    """
    if sys.platform != "linux":
        return False
    pid = os.fork()
    if pid == 0:  # pragma: no cover - runs in the probe child
        try:
            _unshare_netns()
        except OSError:
            os._exit(1)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    return os.waitstatus_to_exitcode(status) == 0


@functools.cache
def loopback_in_netns_available() -> bool:
    """Whether `lo` can actually be brought up inside the namespace SEC-D1
    creates — probed, like `netns_isolation_available`, in a forked child.

    A separate probe because it is a separate capability (`CAP_NET_ADMIN`, see
    `_bring_up_loopback`). False wherever there is no netns at all: on that
    fallback path the tool shares the host's `lo`, which is already up.
    """
    if not netns_isolation_available():
        return False
    pid = os.fork()
    if pid == 0:  # pragma: no cover - runs in the probe child
        try:
            _unshare_netns()
            _bring_up_loopback()
        except OSError:
            os._exit(1)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    return os.waitstatus_to_exitcode(status) == 0


@functools.cache
def _sandbox_uid() -> tuple[int, int] | None:
    """The dedicated non-root UID/GID to drop to, if the deployment set one and
    this process can actually do it. Warns (once) rather than failing when it
    cannot, so macOS dev and non-root containers keep working."""
    raw_uid = os.environ.get("TAMTREE_SANDBOX_UID")
    if not raw_uid:
        return None
    try:
        uid = int(raw_uid)
        gid = int(os.environ.get("TAMTREE_SANDBOX_GID", raw_uid))
    except ValueError:
        logger.warning("TAMTREE_SANDBOX_UID/GID must be numeric; running code as this user")
        return None
    if uid == 0:
        logger.warning("TAMTREE_SANDBOX_UID must not be root; running code as this user")
        return None
    if os.geteuid() != 0:
        logger.warning(
            "TAMTREE_SANDBOX_UID is set but this process is not root; "
            "running code as this user instead"
        )
        return None
    return uid, gid


def _warn_missing_controls(*, network_off: bool) -> None:
    if network_off and not netns_isolation_available():
        logger.warning(
            "network-namespace isolation is unavailable on this host; sandboxed code "
            "falls back to in-process network denial (SEC-D1 defense-in-depth only)"
        )
    elif network_off and not loopback_in_netns_available():
        # Isolation still holds — this is a *capability* loss, not a security
        # one — but it is a silent one without this line: the tool just sees
        # ENETUNREACH on 127.0.0.1 and reports it as its own failure.
        logger.warning(
            "sandboxed code runs in an isolated network namespace, but loopback cannot "
            "be brought up inside it (the worker lacks CAP_NET_ADMIN); tools that talk "
            "to 127.0.0.1 — a browser renderer, a local language server — will fail "
            "with ENETUNREACH. Grant CAP_NET_ADMIN alongside CAP_SYS_ADMIN."
        )
    _sandbox_uid()


def _child_setup(
    *, memory_mb: int | None, timeout_s: int, network_off: bool, fsize_bytes: int
) -> Callable[[], None]:
    """Build the `preexec_fn` that applies SEC-D1 inside the forked child, after
    fork and before exec.

    Everything that can log, probe, or fail loudly is resolved here in the
    parent; the child body only applies already-decided values, because a
    `preexec_fn` that raises turns into an opaque `SubprocessError`.

    `fsize_bytes` is the `RLIMIT_FSIZE` ceiling — the 64 MB SEC-D1 default for
    ordinary code, raised only on the opt-in `materialize_binaries` path (P14
    T7) where a code step writes media files to the workdir.
    """
    netns_available = netns_isolation_available()
    credentials = _sandbox_uid()

    def setup() -> None:
        import resource

        # Own session + process group, so a timeout kills the whole tree rather
        # than orphaning whatever the code forked.
        os.setsid()

        if network_off and netns_available:
            with contextlib.suppress(OSError):
                _unshare_netns()
                # Only inside a namespace we actually created. On the fallback
                # path there is no new netns, and `lo` is the *host's* — which
                # this must never touch.
                _bring_up_loopback()

        limits = [
            (resource.RLIMIT_CPU, (timeout_s, timeout_s)),
            (resource.RLIMIT_NPROC, (_RLIMIT_NPROC,) * 2),
            (resource.RLIMIT_FSIZE, (fsize_bytes,) * 2),
            (resource.RLIMIT_NOFILE, (_RLIMIT_NOFILE,) * 2),
        ]
        if memory_mb is not None:
            limits.append((resource.RLIMIT_AS, (memory_mb * 1024 * 1024,) * 2))
        for name, value in limits:
            # Platforms differ on which rlimits they honour (macOS refuses
            # RLIMIT_AS); a refused limit must not abort the whole run.
            with contextlib.suppress(ValueError, OSError):
                resource.setrlimit(name, value)

        if credentials is not None:
            uid, gid = credentials
            # Order matters: drop supplementary groups and the GID while still
            # privileged, then the UID last — the reverse cannot be undone.
            os.setgroups([])
            os.setgid(gid)
            os.setuid(uid)

    return setup


async def _kill_group(process: asyncio.subprocess.Process) -> None:
    """SIGTERM the process group, then SIGKILL it after the grace period."""
    try:
        pgid = os.getpgid(process.pid)
    except (ProcessLookupError, PermissionError):
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, signal.SIGTERM)
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(process.wait(), timeout=_KILL_GRACE_S)
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, signal.SIGKILL)
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(process.wait(), timeout=_KILL_GRACE_S)


async def _read_capped(stream: asyncio.StreamReader | None, channel: str) -> bytes:
    if stream is None:  # pragma: no cover - pipes are always requested
        return b""
    buffer = bytearray()
    while True:
        # `read(n)` returns as soon as *any* data is available, so this has to
        # loop to EOF rather than trust a single sized read.
        chunk = await stream.read(64 * 1024)
        if not chunk:
            return bytes(buffer)
        buffer += chunk
        if len(buffer) > MAX_PAYLOAD_BYTES:
            raise PayloadTooLarge(channel)


async def _write_stdin(process: asyncio.subprocess.Process, payload: bytes) -> None:
    stdin = process.stdin
    if stdin is None:  # pragma: no cover - pipes are always requested
        return
    # The child can exit before reading all of stdin (a syntax error, a kill);
    # a broken pipe there is the child's story to tell, not an error of ours.
    with contextlib.suppress(BrokenPipeError, ConnectionResetError):
        stdin.write(payload)
        await stdin.drain()
    with contextlib.suppress(BrokenPipeError, ConnectionResetError):
        stdin.close()


async def run_sandboxed(
    argv: Sequence[str] | Callable[[str], Sequence[str]],
    payload: bytes,
    *,
    memory_mb: int,
    timeout_s: int,
    network_off: bool,
    files: dict[str, str] | None = None,
    binary_files: dict[str, bytes] | None = None,
    collect: Callable[[str, SandboxResult], dict[str, bytes]] | None = None,
    fsize_limit_bytes: int = DEFAULT_FSIZE_BYTES,
    limit_address_space: bool = True,
    extra_env: dict[str, str] | None = None,
) -> SandboxResult:
    """Run `argv` under SEC-D1, feeding `payload` on stdin.

    `argv` may be a callable taking the per-invocation working directory, for
    runtimes whose permission flags have to name it. `files` are written into
    that directory (mode `0600`) before the process starts — the way a runtime
    that needs its launcher on disk gets one without a shared location.

    P14 T7 (`materialize_binaries`) adds three opt-in seams, all off by default
    so an ordinary code step behaves exactly as before:
    - `binary_files` — bytes written into the workdir before exec (media inputs
      the code reads by path), the byte-valued twin of `files`. Names are
      validated to stay inside the workdir; parent dirs are created.
    - `collect` — invoked with `(workdir, result)` **after exec and before
      teardown** on a clean completion, returning bytes read back out of the
      workdir (declared media outputs). SEC-D1 keeps sole ownership of the
      workdir's creation and removal; `collect` only reads.
    - `fsize_limit_bytes` — the `RLIMIT_FSIZE` ceiling, raised above the 64 MB
      default only for the media path.

    `limit_address_space=False` skips `RLIMIT_AS` for runtimes that reserve a
    large virtual-memory region at startup and would simply fail to boot under
    it; those must cap memory through their own runtime flag instead. Every
    other SEC-D1 control still applies.

    Raises `PayloadTooLarge` if either direction exceeds `MAX_PAYLOAD_BYTES`.
    """
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise PayloadTooLarge("stdin")
    _warn_missing_controls(network_off=network_off)

    # Fresh per-invocation CWD: a writable scratch area for user code that no
    # other run — or tenant (TI-2) — can see, removed however we exit.
    # Resolved, not as returned: on macOS `mkdtemp` hands back a path under the
    # `/var` symlink, and a runtime that checks permissions against the real
    # path (Deno) would refuse to touch its own scratch directory.
    workdir = os.path.realpath(tempfile.mkdtemp(prefix="tamtree-code-"))
    os.chmod(workdir, 0o700)
    process: asyncio.subprocess.Process | None = None
    try:
        for name, content in (files or {}).items():
            path = os.path.join(workdir, name)
            with open(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600), "w") as handle:
                handle.write(content)
        for name, blob in (binary_files or {}).items():
            path = safe_workdir_path(workdir, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600), "wb") as bhandle:
                bhandle.write(blob)
        command = argv(workdir) if callable(argv) else argv
        process = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            preexec_fn=_child_setup(
                memory_mb=memory_mb if limit_address_space else None,
                timeout_s=timeout_s,
                network_off=network_off,
                fsize_bytes=fsize_limit_bytes,
            ),
            env=sandbox_env(extra_env),
            cwd=workdir,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                _drain(process, payload), timeout=float(timeout_s)
            )
        except TimeoutError:
            await _kill_group(process)
            return SandboxResult(returncode=-1, stdout=b"", stderr=b"", timed_out=True)
        except PayloadTooLarge:
            await _kill_group(process)
            raise
        result = SandboxResult(
            returncode=process.returncode or 0, stdout=stdout, stderr=stderr, timed_out=False
        )
        # Read declared outputs while the workdir still exists — the runtime's
        # `collect` parses the stdout manifest and reads exactly those files.
        # Only on a clean exit: a crashed step has no trustworthy manifest.
        if collect is not None and result.returncode == 0:
            result.output_files = collect(workdir, result)
        return result
    finally:
        _close_pipes(process)
        shutil.rmtree(workdir, ignore_errors=True)


def _close_pipes(process: asyncio.subprocess.Process | None) -> None:
    """Close the subprocess transport explicitly.

    We read the pipes ourselves rather than via `communicate()`, so nothing else
    closes them; left to the garbage collector they surface as "Event loop is
    closed" noise from `BaseSubprocessTransport.__del__` long after the run.
    """
    if process is None:
        return
    transport = getattr(process, "_transport", None)
    if transport is not None:
        with contextlib.suppress(Exception):
            transport.close()


async def _drain(process: asyncio.subprocess.Process, payload: bytes) -> tuple[bytes, bytes]:
    """Feed stdin and read both output streams concurrently — sequential I/O
    deadlocks as soon as either side fills a pipe buffer."""
    writer = asyncio.create_task(_write_stdin(process, payload))
    out = asyncio.create_task(_read_capped(process.stdout, "stdout"))
    err = asyncio.create_task(_read_capped(process.stderr, "stderr"))
    try:
        stdout, stderr = await asyncio.gather(out, err)
    finally:
        for task in (writer, out, err):
            task.cancel()
        await asyncio.gather(writer, out, err, return_exceptions=True)
    await process.wait()
    return stdout, stderr
