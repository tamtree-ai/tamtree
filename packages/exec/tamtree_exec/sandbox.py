"""SEC-D1 sandbox primitives for `SubprocessToolRuntime` (T2.1).

SEC-D1 (architecture doc §7.1.D) is *normative* and leaves no security judgment
to this module: dedicated non-root UID, environment cleared to `PATH` plus
explicit passthrough, fresh per-invocation temp CWD deleted after, the five
rlimits, own process group killed as a group at `timeout_s`+2 s grace, 10 MB
stdin/stdout caps (over-cap = node error, never truncation), and network off via
`unshare(CLONE_NEWNET)` where the platform supports it with a logged warning
where it doesn't — with `lo` brought up inside that namespace, so a tool may
talk to itself and to nothing else (the shim's `bring_up_loopback`). The two need
different capabilities: `unshare` needs `CAP_SYS_ADMIN`, bringing `lo` up needs
`CAP_NET_ADMIN`, and each is probed and warned about on its own.

Two controls keep concurrent runs apart from each other, not just from the
worker (code-execution-independent, E1). With `TAMTREE_SANDBOX_UID_POOL` set,
each run gets its **own** uid, leased for its lifetime, so one run cannot read
another's workdir or signal its processes. Where the host allows it, each run
is also **PID 1 of its own PID namespace** with a private `/proc`, so it sees no
other process. The namespace is what makes reusing a uid safe: when PID 1 exits,
the kernel kills everything else in it, so nothing outlives the lease.

The controls live here rather than in `code.py` because they are
language-agnostic: the JavaScript runtime (T2.2) spawns a different binary
through the *same* wrapper, so neither language can drift onto a weaker sandbox.

They live in the **SDK** rather than in `packages/nodes` for the same reason one
layer out (D16, external-runtime batch 1): the App Runtime agent ships from its
own repo and applies these exact controls inside the workspace pod, and it gets
them by installing the published `tamtree-sdk` wheel. A repo boundary that
forked the isolation logic would be two implementations of one security
boundary, drifting apart at exactly the speed a CVE fix travels. Stdlib-only by
construction, so the kernel-only boot (§20.1) is unaffected.

The controls themselves are applied *after* exec, by `_sandbox_shim`, which
this module spawns in the command's place; see that module for why. What stays
here is everything that can log, probe, or decide — the shim only applies
already-decided values, exactly as the `preexec_fn` it replaced did.
"""

from __future__ import annotations

import asyncio
import contextlib
import errno
import functools
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Sequence

from tamtree_exec._sandbox_shim import (
    PROBE_LOOPBACK,
    PROBE_NETNS,
    PROBE_PIDNS,
    STATUS_DENIED,
    STATUS_NOT_FOUND,
)

__all__ = [
    "DEFAULT_FSIZE_BYTES",
    "MAX_PAYLOAD_BYTES",
    "PayloadTooLarge",
    "SandboxResult",
    "SandboxSetupError",
    "UnsafeWorkdirPath",
    "loopback_in_netns_available",
    "netns_isolation_available",
    "pidns_isolation_available",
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

#: The post-exec shim, run by *path*: the child has `PYTHONPATH` cleared and no
#: site-packages, so it must not have to import `tamtree_exec` to be found.
_SHIM_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_sandbox_shim.py")

#: `-I` isolates the shim (no `PYTHONPATH`, no user site, its directory off
#: `sys.path`) and `-S` skips the site-packages it never imports — together
#: about 15 ms of the interpreter start this indirection costs.
_SHIM_FLAGS = ("-I", "-S")

#: The netns probe runs the shim; a host that cannot answer in this long is
#: answering "no".
_PROBE_TIMEOUT_S = 30.0

#: Env vars a deployment may pass through to sandboxed code, on top of `PATH`.
#: Everything else is cleared (MC-2) — the worker's environment holds DB URLs,
#: object-store keys, and the master encryption key.
_ENV_PASSTHROUGH = ("TAMTREE_SANDBOX_PASSTHROUGH",)


class PayloadTooLarge(Exception):
    """Raised when stdin or stdout exceeds `MAX_PAYLOAD_BYTES`."""

    def __init__(self, channel: str) -> None:
        super().__init__(channel)
        self.channel = channel


class SandboxSetupError(Exception):
    """A SEC-D1 control could not be applied, so the command never ran.

    Distinct from a non-zero exit: the code did not execute at all. The shim
    reports these on a private pipe rather than through its exit status, so
    user code cannot dress its own failure up as one of ours.
    """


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


@functools.cache
def netns_isolation_available() -> bool:
    """Whether this host can put sandboxed code in an empty network namespace.

    Probed once in a throwaway process so the answer is real rather than
    assumed: `unshare(CLONE_NEWNET)` needs `CAP_SYS_ADMIN`, which a container
    may or may not have. Where it is unavailable the audit-hook deny (Python)
    and runtime permission flags (JavaScript, T2.2) still apply — but they are
    in-process defenses, so the operator gets a warning rather than silent
    downgrade.

    The probe spawns the shim rather than `fork()`ing this process: a fork here
    runs every `pthread_atfork` handler the worker has registered, and gRPC's
    aborts the child — which would have reported this host as *unable* to
    isolate, downgrading the sandbox on the strength of an unrelated crash.
    """
    return _shim_probe(PROBE_NETNS)


@functools.cache
def loopback_in_netns_available() -> bool:
    """Whether `lo` can actually be brought up inside the namespace SEC-D1
    creates — probed, like `netns_isolation_available`, through the shim and
    for the same reason: never a `fork()` of the worker.

    A separate probe because it is a separate capability (`CAP_NET_ADMIN`, see
    the shim's `bring_up_loopback`). False wherever there is no netns at all:
    on that fallback path the tool shares the host's `lo`, which is already up.
    """
    return netns_isolation_available() and _shim_probe(PROBE_LOOPBACK)


@functools.cache
def pidns_isolation_available() -> bool:
    """Whether each run can be PID 1 of its own PID namespace, with a `/proc`
    that shows only that namespace. Probed through the shim like the others:
    it needs `CAP_SYS_ADMIN` and a mount policy that lets a `proc` mount
    through, and only trying it says whether this host has both."""
    return _shim_probe(PROBE_PIDNS)


def _shim_probe(flag: str) -> bool:
    """Run the shim in probe mode once; True when it exits 0. Linux only."""
    if sys.platform != "linux":
        return False
    try:
        launcher = _shim_launcher()
    except SandboxSetupError:  # pragma: no cover - a broken install fails at spawn
        return False
    try:
        probe = subprocess.run(
            [*launcher, flag],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=_PROBE_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):  # pragma: no cover - no interpreter
        return False
    return probe.returncode == 0


@functools.cache
def _sandbox_uid() -> tuple[int, int] | None:
    """The legacy single uid (`TAMTREE_SANDBOX_UID`), shared by every run.

    Kept for deployments that set it; `TAMTREE_SANDBOX_UID_POOL` supersedes it,
    because one uid for all runs means any run can read another's files while
    both are alive. Warns (once) rather than failing when it cannot apply, so
    macOS dev and non-root containers keep working."""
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


class _UidPool:
    """Uids leased one per run, so concurrent runs never share one (E1).

    The gid is the uid. A lease is held until `run_sandboxed` has torn the run
    down; with a PID namespace that means every process of the run is dead.
    Thread-safe rather than loop-bound, because a worker may run more than one
    event loop.
    """

    def __init__(self, first: int, last: int) -> None:
        self.first = first
        self.last = last
        self._free = list(range(last, first - 1, -1))
        self._lock = threading.Lock()

    @property
    def size(self) -> int:
        return self.last - self.first + 1

    def lease(self) -> int:
        with self._lock:
            if not self._free:
                raise SandboxSetupError(
                    f"all {self.size} sandbox user ids are in use; "
                    "too many code runs at once on this host"
                )
            return self._free.pop()

    def release(self, uid: int) -> None:
        with self._lock:
            self._free.append(uid)


@functools.cache
def _uid_pool() -> _UidPool | None:
    """`TAMTREE_SANDBOX_UID_POOL=FIRST-LAST`: the uid range runs lease from.

    Unlike the legacy single uid, a pool that is set but cannot be used is
    fatal: a deployment that asked for per-run users and silently got none has
    lost the boundary it configured. It is only meaningful where this process
    is root, which is the code executor, never the app."""
    raw = os.environ.get("TAMTREE_SANDBOX_UID_POOL")
    if not raw:
        return None
    first_s, sep, last_s = raw.partition("-")
    try:
        if not sep:
            raise ValueError
        first, last = int(first_s), int(last_s)
    except ValueError:
        raise SandboxSetupError(
            f"TAMTREE_SANDBOX_UID_POOL must be FIRST-LAST, e.g. 20000-20255 (got {raw!r})"
        ) from None
    if first <= 0 or last < first:
        raise SandboxSetupError(
            f"TAMTREE_SANDBOX_UID_POOL must be a non-root, non-empty range (got {raw!r})"
        )
    if os.geteuid() != 0:
        raise SandboxSetupError(
            "TAMTREE_SANDBOX_UID_POOL is set but this process is not root, "
            "so it cannot run code as another user"
        )
    if not pidns_isolation_available():
        # Reuse is only safe because PID 1 dying kills the rest of the run.
        # Without the namespace a daemonized process outlives its lease and
        # can read the files of whichever run leases its uid next.
        raise SandboxSetupError(
            "TAMTREE_SANDBOX_UID_POOL needs a PID namespace per run, which this host "
            "cannot create (it needs CAP_SYS_ADMIN and a policy that allows mounting /proc)"
        )
    return _UidPool(first, last)


def sandbox_uid_pool_size() -> int:
    """How many runs this process can hold at once under per-run uids; 0 when
    no pool is configured. The code executor sizes its concurrency by it."""
    pool = _uid_pool()
    return pool.size if pool is not None else 0


def _chown_tree(root: str, uid: int, gid: int) -> None:
    """Hand the workdir and what was staged in it to the run's leased uid."""
    os.chown(root, uid, gid)
    for folder, dirs, names in os.walk(root):
        for name in (*dirs, *names):
            os.chown(os.path.join(folder, name), uid, gid, follow_symlinks=False)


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
    if _uid_pool() is None:
        _sandbox_uid()


def _shim_launcher() -> list[str]:
    """The interpreter + shim prefix every sandboxed command is spawned behind.

    Fails closed. There is no path where a missing shim means "run the code
    without the controls" — SEC-D1 leaves this module no such judgment.
    """
    if not sys.executable or not os.path.isfile(_SHIM_PATH):
        raise SandboxSetupError(
            "the SEC-D1 sandbox shim is unavailable "
            f"(interpreter={sys.executable!r}, shim={_SHIM_PATH!r}); "
            "refusing to run code without the sandbox"
        )
    return [sys.executable, *_SHIM_FLAGS, _SHIM_PATH]


def _shim_spec(
    *,
    memory_mb: int | None,
    timeout_s: int,
    network_off: bool,
    fsize_bytes: int,
    status_fd: int,
    credentials: tuple[int, int] | None,
) -> str:
    """The SEC-D1 controls, decided here and encoded for the shim.

    Everything that can log, probe, or fail loudly is resolved in this process;
    the shim only applies already-decided values. Rlimits travel as names so
    the child resolves them against its own `resource` module — a platform that
    lacks one skips it rather than failing on an unknown number.

    `fsize_bytes` is the `RLIMIT_FSIZE` ceiling — the 64 MB SEC-D1 default for
    ordinary code, raised only on the opt-in `materialize_binaries` path (P14
    T7) where a code step writes media files to the workdir.
    """
    rlimits = [
        ("RLIMIT_CPU", timeout_s, timeout_s),
        ("RLIMIT_NPROC", _RLIMIT_NPROC, _RLIMIT_NPROC),
        ("RLIMIT_FSIZE", fsize_bytes, fsize_bytes),
        ("RLIMIT_NOFILE", _RLIMIT_NOFILE, _RLIMIT_NOFILE),
    ]
    if memory_mb is not None:
        rlimits.append(("RLIMIT_AS", memory_mb * 1024 * 1024, memory_mb * 1024 * 1024))
    return json.dumps(
        {
            "status_fd": status_fd,
            "netns": network_off and netns_isolation_available(),
            "pidns": pidns_isolation_available(),
            "rlimits": rlimits,
            "credentials": credentials,
        }
    )


def _raise_setup_failure(status_fd: int) -> None:
    """Re-raise, in the parent, whatever the shim reported before exec.

    Empty means the shim got as far as `exec` — the pipe is close-on-exec, so
    silence is the success signal. A missing or unrunnable command surfaces as
    the same `FileNotFoundError` / `PermissionError` `create_subprocess_exec`
    used to raise, because from a caller's side nothing about it has changed.
    """
    try:
        raw = os.read(status_fd, 4096)
    except (BlockingIOError, OSError):  # pragma: no cover - nothing was written
        return
    if not raw:
        return
    kind, _, detail = raw.decode(errors="replace").partition("\t")
    if kind == STATUS_NOT_FOUND:
        raise FileNotFoundError(errno.ENOENT, "No such file or directory", detail)
    if kind == STATUS_DENIED:
        raise PermissionError(errno.EACCES, "Permission denied", detail)
    raise SandboxSetupError(detail)


async def _kill_group(process: asyncio.subprocess.Process) -> None:
    """SIGTERM the process group, then SIGKILL it after the grace period."""
    try:
        pgid = os.getpgid(process.pid)
    except (ProcessLookupError, PermissionError):
        return
    if pgid == os.getpgrp():
        # Unreachable while `start_new_session=True` holds — the kernel gives
        # the child its own session at exec, before any of our code runs. Kept
        # because the failure it guards is the worker signalling *itself*: if
        # that ever became reachable again, a timing-out code step would take
        # the worker down with it rather than the other way round.
        logger.error("sandboxed process shares this process group; killing it alone")
        with contextlib.suppress(ProcessLookupError, PermissionError):
            process.kill()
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

    Raises `PayloadTooLarge` if either direction exceeds `MAX_PAYLOAD_BYTES`,
    and `SandboxSetupError` if a SEC-D1 control could not be applied — which is
    never reported as a failed run, because the code never started.
    """
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise PayloadTooLarge("stdin")
    _warn_missing_controls(network_off=network_off)

    # Fresh per-invocation CWD: a writable scratch area for user code that no
    # other run — or tenant (TI-2) — can see, removed however we exit.
    # Resolved, not as returned: on macOS `mkdtemp` hands back a path under the
    # `/var` symlink, and a runtime that checks permissions against the real
    # path (Deno) would refuse to touch its own scratch directory.
    pool = _uid_pool()
    leased = pool.lease() if pool is not None else None
    credentials = (leased, leased) if leased is not None else _sandbox_uid()
    try:
        workdir = os.path.realpath(tempfile.mkdtemp(prefix="tamtree-code-"))
        os.chmod(workdir, 0o700)
    except BaseException:
        if leased is not None and pool is not None:
            pool.release(leased)
        raise
    process: asyncio.subprocess.Process | None = None
    # The shim's channel for "the controls could not be applied": read
    # non-blocking, closed in the child by `exec` itself, and never inherited by
    # user code. Closed here as soon as the child owns the other end.
    status_read, status_write = os.pipe()
    child_end: int | None = status_write
    os.set_blocking(status_read, False)
    os.set_inheritable(status_write, True)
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
        if leased is not None:
            # 0700 and owned by the run: readable by this run and by root (the
            # executor, for `collect` and teardown), and by no other run.
            _chown_tree(workdir, leased, leased)
        command = argv(workdir) if callable(argv) else argv
        launcher = _shim_launcher()
        spec = _shim_spec(
            memory_mb=memory_mb if limit_address_space else None,
            timeout_s=timeout_s,
            network_off=network_off,
            fsize_bytes=fsize_limit_bytes,
            status_fd=status_write,
            credentials=credentials,
        )
        try:
            # No `preexec_fn`: that is what lets CPython `vfork()` here, so no
            # `pthread_atfork` handler runs in the child and gRPC's cannot abort
            # it (measured — see `_sandbox_shim`). `start_new_session` gives the
            # child its own session in the kernel, so `_kill_group` has a group
            # of its own to kill from the first instant.
            process = await asyncio.create_subprocess_exec(
                *launcher,
                spec,
                *command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
                pass_fds=(status_write,),
                env=sandbox_env(extra_env),
                cwd=workdir,
            )
        finally:
            os.close(status_write)
            child_end = None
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
        _raise_setup_failure(status_read)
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
        if child_end is not None:
            os.close(child_end)
        os.close(status_read)
        shutil.rmtree(workdir, ignore_errors=True)
        if leased is not None and pool is not None:
            pool.release(leased)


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
