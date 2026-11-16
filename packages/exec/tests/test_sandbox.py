"""T2.1 acceptance: the SEC-D1 controls in `tamtree_exec.sandbox`.

Mechanism tests — that each control is applied and that its failure mode is a
clean node error. The hostile-payload escape attempts (fork bomb, worker-path
reads, socket probes) are the ST-x security suite, seeded in T2.5.

Linux-only behaviour is skipped on macOS dev but still runs on CI, per SEC-D1's
"logged warning where the platform doesn't support it".

These live beside the module rather than beside the Code node since the
external-runtime move (D16), and moved with it into `tamtree_exec` (D17): the
App Runtime agent — another repo — installs that wheel to get the same
controls, and it is the only package that ships them.
The three node-level assertions about the *message* a Code node reports stayed
with the node, in `packages/nodes/tests/test_code_sandbox_errors.py`.
"""

import asyncio
import contextlib
import glob
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from tamtree_exec import sandbox
from tamtree_exec.sandbox import (
    MAX_PAYLOAD_BYTES,
    PayloadTooLarge,
    SandboxResult,
    SandboxSetupError,
    UnsafeWorkdirPath,
    loopback_in_netns_available,
    netns_isolation_available,
    pidns_isolation_available,
    run_sandboxed,
    safe_workdir_path,
    sandbox_env,
)

linux_only = pytest.mark.skipif(sys.platform != "linux", reason="SEC-D1 control is Linux-only")


async def _python(script: str, *, timeout_s: int = 10, memory_mb: int = 512) -> SandboxResult:
    return await run_sandboxed(
        [sys.executable, "-I", "-c", script],
        b"",
        memory_mb=memory_mb,
        timeout_s=timeout_s,
        network_off=True,
    )


# --- environment (MC-2) ---------------------------------------------------


def test_sandbox_env_is_path_plus_the_passthrough_allowlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TAMTREE_DATABASE_URL", "postgres://secret")
    monkeypatch.setenv("TAMTREE_SANDBOX_PASSTHROUGH", "fine")
    env = sandbox_env()
    assert set(env) == {"PATH", "TAMTREE_SANDBOX_PASSTHROUGH"}


async def test_worker_environment_is_not_visible_to_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_MASTER_KEY", "super-secret")
    run = await _python("import os,sys; sys.stdout.write(os.environ.get('TAMTREE_MASTER_KEY',''))")
    assert run.stdout == b""


# --- per-invocation temp CWD (TI-2) ---------------------------------------


async def test_code_runs_in_a_private_temp_dir_that_is_removed_after() -> None:
    run = await _python("import os,sys; sys.stdout.write(os.getcwd())")
    workdir = run.stdout.decode()
    assert os.path.basename(workdir).startswith("tamtree-code-")
    assert not os.path.exists(workdir)


async def test_each_invocation_gets_its_own_temp_dir() -> None:
    script = "import os,sys; sys.stdout.write(os.getcwd())"
    first, second = await asyncio.gather(_python(script), _python(script))
    assert first.stdout != second.stdout


async def test_temp_dir_is_removed_even_when_the_code_is_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A private temp root, because the claim is about *this* run's workdir. The
    # shared one also holds sandbox dirs from whatever else is running, so under
    # `-n` a sibling worker's live run reads here as a leak.
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    run = await _python("import time; time.sleep(60)", timeout_s=1)
    assert run.timed_out
    assert not glob.glob(os.path.join(tempfile.gettempdir(), "tamtree-code-*"))


@linux_only
async def test_temp_dir_is_private_to_the_run() -> None:
    run = await _python("import os,sys; sys.stdout.write(oct(os.stat(os.getcwd()).st_mode)[-3:])")
    assert run.stdout == b"700"


# --- process group kill (MC-4) --------------------------------------------


async def test_timeout_kills_a_plain_child() -> None:
    started = asyncio.get_running_loop().time()
    run = await _python("import time; time.sleep(120)", timeout_s=1)
    assert run.timed_out
    # timeout + the 2 s SIGTERM grace, with headroom — not 120 s.
    assert asyncio.get_running_loop().time() - started < 10


@linux_only
async def test_timeout_kills_the_whole_process_group(tmp_path: Path) -> None:
    # The child forks a grandchild that outlives it; a bare `process.kill()`
    # would leave the grandchild running. Linux-only because RLIMIT_NPROC=64 is
    # measured against the *real UID*, so on a dev machine sharing the developer's
    # UID the fork is refused before it can prove anything (see the T2.1 note in
    # the subproject handover).
    # Found by a unique token on its command line, not by pid: under a PID
    # namespace (E1) the pid the grandchild sees is not the one this process
    # would have to signal.
    token = f"tamtree-grandchild-{os.getpid()}-{id(tmp_path)}"
    script = (
        "import os,sys,time\n"
        "if os.fork() == 0:\n"
        "    os.execv(sys.executable,"
        f" [sys.executable, '-c', 'import time; time.sleep(120)', {token!r}])\n"
        "else:\n"
        "    time.sleep(120)\n"
    )
    run = await _python(script, timeout_s=2)
    assert run.timed_out
    await asyncio.sleep(0.5)
    assert not _processes_with(token)


def _processes_with(token: str) -> list[str]:
    found = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as handle:
                if token.encode() in handle.read():
                    found.append(pid)
        except OSError:
            continue
    return found


# --- rlimits (MC-4) --------------------------------------------------------


@linux_only
async def test_memory_limit_stops_an_allocation_bomb() -> None:
    run = await _python("x = bytearray(400 * 1024 * 1024)", memory_mb=64)
    assert run.returncode != 0
    assert b"MemoryError" in run.stderr


@linux_only
async def test_process_limit_stops_a_fork_bomb() -> None:
    script = "import os\nwhile True:\n    os.fork()\n"
    run = await _python(script, timeout_s=5)
    # Either the NPROC limit refuses the fork or the wall clock kills the tree;
    # both are clean outcomes — what matters is that it ends.
    assert run.timed_out or run.returncode != 0


@linux_only
async def test_file_size_limit_stops_a_disk_bomb() -> None:
    script = "open('big', 'wb').write(b'x' * (128 * 1024 * 1024))"
    run = await _python(script)
    assert run.returncode != 0


async def test_rlimits_are_visible_inside_the_sandbox() -> None:
    script = (
        "import json,resource,sys\n"
        "sys.stdout.write(json.dumps({\n"
        "  'nproc': resource.getrlimit(resource.RLIMIT_NPROC)[0],\n"
        "  'fsize': resource.getrlimit(resource.RLIMIT_FSIZE)[0],\n"
        "  'nofile': resource.getrlimit(resource.RLIMIT_NOFILE)[0],\n"
        "  'cpu': resource.getrlimit(resource.RLIMIT_CPU)[0],\n"
        "}))"
    )
    run = await _python(script, timeout_s=7)
    limits = json.loads(run.stdout)
    assert limits == {"nproc": 64, "fsize": 64 * 1024 * 1024, "nofile": 256, "cpu": 7}


# --- payload caps ----------------------------------------------------------


async def test_oversized_stdin_is_refused_before_spawning() -> None:
    with pytest.raises(PayloadTooLarge) as excinfo:
        await run_sandboxed(
            [sys.executable, "-c", "pass"],
            b"x" * (MAX_PAYLOAD_BYTES + 1),
            memory_mb=512,
            timeout_s=5,
            network_off=True,
        )
    assert excinfo.value.channel == "stdin"


async def test_oversized_stdout_is_an_error_not_a_truncation() -> None:
    script = "import sys\nfor _ in range(12):\n    sys.stdout.write('x' * 1024 * 1024)\n"
    with pytest.raises(PayloadTooLarge) as excinfo:
        await _python(script)
    assert excinfo.value.channel == "stdout"


# --- network isolation -----------------------------------------------------


@linux_only
def test_netns_isolation_is_probed_not_assumed() -> None:
    # The answer depends on the container's capabilities; the contract is that
    # it is a real probe returning a bool, never an assumption.
    assert isinstance(netns_isolation_available(), bool)


def test_netns_isolation_is_unavailable_off_linux() -> None:
    if sys.platform != "linux":
        assert netns_isolation_available() is False


def test_loopback_is_never_reported_up_without_a_netns() -> None:
    """On the fallback path there is no namespace to bring `lo` up in, so the
    probe must not claim one — whatever the host."""
    if not netns_isolation_available():
        assert loopback_in_netns_available() is False


def test_a_netns_without_loopback_is_warned_about_by_capability(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """V3.5: with CAP_SYS_ADMIN but not CAP_NET_ADMIN the netns is created,
    `lo` stays down, and the EPERM is suppressed — so every loopback-using tool
    reported ENETUNREACH as its *own* failure. The operator has to be told which
    grant is missing. Faked probes, so this holds on every host, macOS included."""
    monkeypatch.setattr(sandbox, "netns_isolation_available", lambda: True)
    monkeypatch.setattr(sandbox, "loopback_in_netns_available", lambda: False)
    with caplog.at_level("WARNING", logger=sandbox.logger.name):
        sandbox._warn_missing_controls(network_off=True)
    assert "CAP_NET_ADMIN" in caplog.text
    assert "ENETUNREACH" in caplog.text


def test_a_fully_capable_host_gets_no_loopback_warning(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(sandbox, "netns_isolation_available", lambda: True)
    monkeypatch.setattr(sandbox, "loopback_in_netns_available", lambda: True)
    with caplog.at_level("WARNING", logger=sandbox.logger.name):
        sandbox._warn_missing_controls(network_off=True)
    assert "CAP_NET_ADMIN" not in caplog.text


def test_network_on_never_asks_about_loopback(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A step with network on gets no netns, so a loopback warning would be
    noise on every networked step."""
    monkeypatch.setattr(sandbox, "netns_isolation_available", lambda: True)
    monkeypatch.setattr(sandbox, "loopback_in_netns_available", lambda: False)
    with caplog.at_level("WARNING", logger=sandbox.logger.name):
        sandbox._warn_missing_controls(network_off=False)
    assert "CAP_NET_ADMIN" not in caplog.text


def test_the_loopback_probe_spawns_the_shim_and_never_forks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The merge guard. `loopback_in_netns_available` arrived from `main` as a
    `fork()` of the worker, the one thing the post-exec shim exists to avoid (a
    fork runs gRPC's atfork handlers, which abort the child and would report the
    host as unable to bring `lo` up). It must ask the shim, like the netns probe."""
    calls: list[list[str]] = []

    def run(argv: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        calls.append(list(argv))
        return subprocess.CompletedProcess(argv, 0)

    def no_fork() -> int:
        raise AssertionError("the probe forked the worker")

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sandbox, "netns_isolation_available", lambda: True)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(os, "fork", no_fork)
    sandbox.loopback_in_netns_available.cache_clear()
    try:
        assert sandbox.loopback_in_netns_available() is True
    finally:
        sandbox.loopback_in_netns_available.cache_clear()
    assert len(calls) == 1
    assert calls[0][-2].endswith("_sandbox_shim.py") and calls[0][-1] == "--probe-loopback"


# --- P14 T7 materialize seams (binary_files / collect / fsize / path safety) --


def test_safe_workdir_path_accepts_names_inside_the_workdir(tmp_path: Path) -> None:
    root = str(tmp_path)
    assert safe_workdir_path(root, "out.mp4") == os.path.join(root, "out.mp4")
    assert safe_workdir_path(root, "sub/out.mp4") == os.path.join(root, "sub/out.mp4")


def test_safe_workdir_path_rejects_traversal_absolute_and_symlink(tmp_path: Path) -> None:
    root = tmp_path / "wd"
    root.mkdir()
    for bad in ("../escape", "/etc/passwd", "a/../../escape", ""):
        with pytest.raises(UnsafeWorkdirPath):
            safe_workdir_path(str(root), bad)
    # A symlink pointing out of the workdir must not launder an escape.
    (root / "link").symlink_to(tmp_path / "outside")
    with pytest.raises(UnsafeWorkdirPath):
        safe_workdir_path(str(root), "link/x")


async def test_binary_files_are_written_into_the_workdir_and_readable() -> None:
    script = (
        "import os,sys\n"
        "with open('_in/0/blob','rb') as f: data=f.read()\n"
        "sys.stdout.write(str(len(data)))\n"
    )
    run = await run_sandboxed(
        [sys.executable, "-I", "-c", script],
        b"",
        memory_mb=512,
        timeout_s=10,
        network_off=True,
        binary_files={"_in/0/blob": b"abcde"},
    )
    assert run.returncode == 0, run.stderr
    assert run.stdout == b"5"


async def test_collect_reads_declared_outputs_before_teardown() -> None:
    script = "open('out.bin','wb').write(b'ffmpeg-bytes')\n"

    def collect(workdir: str, result: SandboxResult) -> dict[str, bytes]:
        with open(safe_workdir_path(workdir, "out.bin"), "rb") as f:
            return {"out.bin": f.read()}

    run = await run_sandboxed(
        [sys.executable, "-I", "-c", script],
        b"",
        memory_mb=512,
        timeout_s=10,
        network_off=True,
        collect=collect,
    )
    assert run.returncode == 0, run.stderr
    assert run.output_files == {"out.bin": b"ffmpeg-bytes"}


async def test_collect_does_not_run_when_the_step_crashed() -> None:
    calls = []

    def collect(workdir: str, result: SandboxResult) -> dict[str, bytes]:
        calls.append(workdir)
        return {}

    run = await run_sandboxed(
        [sys.executable, "-I", "-c", "raise SystemExit(1)"],
        b"",
        memory_mb=512,
        timeout_s=10,
        network_off=True,
        collect=collect,
    )
    assert run.returncode != 0
    assert calls == []
    assert run.output_files == {}


async def test_binary_file_name_traversal_is_rejected_before_spawn() -> None:
    with pytest.raises(UnsafeWorkdirPath):
        await run_sandboxed(
            [sys.executable, "-I", "-c", "pass"],
            b"",
            memory_mb=512,
            timeout_s=10,
            network_off=True,
            binary_files={"../escape": b"x"},
        )


async def test_fsize_override_lets_a_small_write_through() -> None:
    # The plumbing is accepted and an ordinary write under the ceiling passes.
    run = await run_sandboxed(
        [sys.executable, "-I", "-c", "open('out','wb').write(b'x'*2048)"],
        b"",
        memory_mb=512,
        timeout_s=10,
        network_off=True,
        fsize_limit_bytes=1024 * 1024,
    )
    assert run.returncode == 0, run.stderr


@linux_only
async def test_fsize_limit_kills_an_oversized_write() -> None:
    # RLIMIT_FSIZE at 1 KiB: a 64 KiB write trips SIGXFSZ and the step dies.
    run = await run_sandboxed(
        [sys.executable, "-I", "-c", "open('big','wb').write(b'x'*65536)"],
        b"",
        memory_mb=512,
        timeout_s=10,
        network_off=True,
        fsize_limit_bytes=1024,
    )
    assert run.returncode != 0


# --- the post-exec shim (external-runtime, batch 7) ------------------------


async def test_the_sandbox_spawns_through_the_shim_and_never_forks_the_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The shape of the spawn *is* the fix: a `preexec_fn` is the one argument
    # that forces CPython off `vfork()` onto a real `fork()`, where every
    # `pthread_atfork` handler the worker has registered runs in the child.
    seen: dict[str, object] = {}
    real = asyncio.create_subprocess_exec

    async def spy(*args: str, **kwargs: object) -> asyncio.subprocess.Process:
        seen["argv"] = args
        seen["kwargs"] = kwargs
        return await real(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spy)
    run = await _python("pass")
    assert run.returncode == 0, run.stderr

    kwargs = seen["kwargs"]
    assert isinstance(kwargs, dict)
    assert "preexec_fn" not in kwargs
    assert kwargs["start_new_session"] is True

    argv = seen["argv"]
    assert isinstance(argv, tuple)
    assert argv[0] == sys.executable
    assert argv[3].endswith("_sandbox_shim.py")
    # The controls travel as data, and the command follows them unchanged.
    spec = json.loads(argv[4])
    assert spec["rlimits"][0][0] == "RLIMIT_CPU"
    assert list(argv[5:]) == [sys.executable, "-I", "-c", "pass"]


@linux_only
async def test_no_atfork_handler_runs_when_a_step_is_spawned(tmp_path: Path) -> None:
    """The regression test for the ~4 % SIGSEGV: gRPC's `pthread_atfork` child
    handler aborted the forked sandbox child. Asserted without gRPC by
    registering a handler of our own that leaves a file behind if it ever runs.

    In a subprocess because an atfork handler is process-wide and would fire in
    every other test's spawns too. Linux-only: CPython only reaches for
    `vfork()` there, and the macOS dev path is not the one that holds channels.
    """
    marker = tmp_path / "handler-ran"
    helper = (
        "import asyncio, ctypes, os, sys\n"
        "from tamtree_exec.sandbox import run_sandboxed\n"
        "libc = ctypes.CDLL('libc.so.6', use_errno=True)\n"
        "CB = ctypes.CFUNCTYPE(None)\n"
        "def _on_fork_child():\n"
        f"    os.close(os.open({str(marker)!r}, os.O_CREAT | os.O_WRONLY))\n"
        "cb = CB(_on_fork_child)\n"
        # glibc keeps `pthread_atfork` itself in libc_nonshared.a; this is the
        # symbol it calls, and the one gRPC's handlers arrive through.
        "assert libc.__register_atfork(None, None, cb, None) == 0\n"
        "run = asyncio.run(run_sandboxed([sys.executable, '-I', '-c', 'pass'], b'',\n"
        "    memory_mb=512, timeout_s=10, network_off=True))\n"
        "sys.exit(run.returncode)\n"
    )
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-c", helper, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    _, stderr = await proc.communicate()
    assert proc.returncode == 0, stderr.decode()
    assert not marker.exists(), "the spawn forked the worker instead of vfork+exec"


@pytest.mark.skipif(
    hasattr(os, "geteuid") and os.geteuid() == 0, reason="as root, the uid drop succeeds"
)
async def test_a_control_that_cannot_be_applied_is_not_a_failed_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Dropping to a UID this (non-root) process cannot reach must stop the run
    # before the command exists, not run the code as the worker's own user.
    monkeypatch.setattr("tamtree_exec.sandbox._sandbox_uid", lambda: (65533, 65533))
    with pytest.raises(SandboxSetupError) as excinfo:
        await _python("import sys; sys.stdout.write('ran')")
    assert "65533" in str(excinfo.value)


async def test_a_missing_command_still_raises_filenotfounderror() -> None:
    # The shim execs on our behalf, so it has to report an exec failure as the
    # exception `create_subprocess_exec` used to raise rather than as an exit.
    with pytest.raises(FileNotFoundError):
        await run_sandboxed(
            ["/nonexistent/tamtree-no-such-binary"],
            b"",
            memory_mb=512,
            timeout_s=10,
            network_off=True,
        )


async def test_a_missing_shim_refuses_to_run_the_code(monkeypatch: pytest.MonkeyPatch) -> None:
    # Fail closed: there is no install so broken that the answer is "run it
    # unsandboxed".
    monkeypatch.setattr("tamtree_exec.sandbox._SHIM_PATH", "/nonexistent/_sandbox_shim.py")
    with pytest.raises(SandboxSetupError):
        await _python("pass")


@linux_only
async def test_loopback_is_up_inside_the_namespace() -> None:
    """A fresh netns arrives with `lo` down, which breaks every tool that serves
    its own content to its own child over 127.0.0.1 — a browser renderer above
    all (V0.3: `connect ENETUNREACH 127.0.0.1`). SEC-D1 brings it up, and this
    asserts the interface is actually usable rather than merely present."""
    if not netns_isolation_available():
        pytest.skip("this host cannot unshare(CLONE_NEWNET) — nothing to assert about a netns")
    if not loopback_in_netns_available():
        # Not a pass: the warning test below is what holds this case. A worker
        # with SYS_ADMIN but no NET_ADMIN gets an isolated netns with `lo` down.
        pytest.skip("this host can unshare but lacks CAP_NET_ADMIN — `lo` cannot come up")

    # Bind and connect inside one process: with `lo` down both fail; with it up
    # both succeed and reach nothing outside this namespace.
    probe = (
        "import socket, json\n"
        "server = socket.socket(); server.bind(('127.0.0.1', 0)); server.listen(1)\n"
        "client = socket.socket(); client.connect(server.getsockname())\n"
        "conn, _ = server.accept(); conn.sendall(b'ok')\n"
        "print(json.dumps({'reply': client.recv(2).decode()}))\n"
    )
    result = await run_sandboxed(
        [sys.executable, "-c", probe], b"", memory_mb=256, timeout_s=20, network_off=True
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert json.loads(result.stdout)["reply"] == "ok"


@linux_only
async def test_loopback_reaches_nothing_outside_the_namespace() -> None:
    """The other half of the claim: `lo` up is not a hole. The namespace still
    has no route off the host, so an outbound connection fails as before."""
    if not netns_isolation_available():
        pytest.skip("this host cannot unshare(CLONE_NEWNET) — nothing to assert about a netns")

    probe = (
        "import socket\n"
        "try:\n"
        "    socket.create_connection(('1.1.1.1', 53), timeout=3)\n"
        "    print('REACHED')\n"
        "except OSError:\n"
        "    print('denied')\n"
    )
    result = await run_sandboxed(
        [sys.executable, "-c", probe], b"", memory_mb=256, timeout_s=20, network_off=True
    )
    assert result.stdout.decode().strip() == "denied"


# --- per-run isolation between runs (code-execution-independent, E1) -------


@pytest.fixture
def uid_pool(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    """Configure `TAMTREE_SANDBOX_UID_POOL` and clear the cached pool around it."""

    def configure(value: str | None) -> None:
        if value is None:
            monkeypatch.delenv("TAMTREE_SANDBOX_UID_POOL", raising=False)
        else:
            monkeypatch.setenv("TAMTREE_SANDBOX_UID_POOL", value)
        sandbox._uid_pool.cache_clear()

    yield configure
    sandbox._uid_pool.cache_clear()


def test_no_pool_configured_means_no_per_run_uids(uid_pool) -> None:  # type: ignore[no-untyped-def]
    uid_pool(None)
    assert sandbox._uid_pool() is None
    assert sandbox.sandbox_uid_pool_size() == 0


@pytest.mark.parametrize("raw", ["20000", "a-b", "0-10", "200-100", "-5-10"])
def test_a_malformed_pool_is_refused_not_ignored(uid_pool, raw: str) -> None:  # type: ignore[no-untyped-def]
    uid_pool(raw)
    with pytest.raises(SandboxSetupError):
        sandbox._uid_pool()


def test_a_pool_needs_root(uid_pool, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(os, "geteuid", lambda: 999)
    uid_pool("20000-20003")
    with pytest.raises(SandboxSetupError, match="not root"):
        sandbox._uid_pool()


def test_a_pool_needs_a_pid_namespace(uid_pool, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    # Reuse is only safe when every process of a run dies with it.
    monkeypatch.setattr(os, "geteuid", lambda: 0)
    monkeypatch.setattr(sandbox, "pidns_isolation_available", lambda: False)
    uid_pool("20000-20003")
    with pytest.raises(SandboxSetupError, match="PID namespace"):
        sandbox._uid_pool()


def test_the_pool_leases_distinct_uids_and_refuses_when_empty() -> None:
    pool = sandbox._UidPool(20000, 20001)
    first, second = pool.lease(), pool.lease()
    assert {first, second} == {20000, 20001}
    with pytest.raises(SandboxSetupError, match="in use"):
        pool.lease()
    pool.release(first)
    assert pool.lease() == first


def test_the_pid_namespace_probe_is_linux_only() -> None:
    if sys.platform != "linux":
        assert pidns_isolation_available() is False


_needs_executor_rights = pytest.mark.skipif(
    sys.platform != "linux" or os.geteuid() != 0 or not pidns_isolation_available(),
    reason="per-run uids and PID namespaces need Linux, root and CAP_SYS_ADMIN (the executor)",
)

_REPORT = (
    "import json, os, sys;"
    "procs = sorted(int(p) for p in os.listdir('/proc') if p.isdigit());"
    "sys.stdout.write(json.dumps({'uid': os.getuid(), 'pid': os.getpid(),"
    " 'cwd': os.getcwd(), 'procs': procs}))"
)


@_needs_executor_rights
async def test_a_run_is_pid_1_and_sees_only_its_own_processes() -> None:
    run = await _python(_REPORT)
    assert run.returncode == 0, run.stderr
    report = json.loads(run.stdout)
    assert report["pid"] == 1
    assert report["procs"] == [1]


@_needs_executor_rights
async def test_two_concurrent_runs_cannot_see_each_other(uid_pool) -> None:  # type: ignore[no-untyped-def]
    """E1 acceptance: different users, no view of each other's folder or
    processes, while both are alive at the same time."""
    uid_pool("20000-20007")
    # The first run publishes its workdir and sleeps; the second tries to list
    # it and to find the first among its processes.
    marker = tempfile.mktemp(prefix="tamtree-e1-")
    first_script = (
        "import os, time;"
        f"open({marker!r}, 'w').write(os.getcwd());"
        # Shared on purpose: runs default to umask 077, which is the point.
        f"os.chmod({marker!r}, 0o644);"
        "open('secret', 'w').write('mine');"
        "time.sleep(4)"
    )
    second_script = (
        "import json, os, sys, time\n"
        f"while not os.path.exists({marker!r}): time.sleep(0.05)\n"
        f"other = open({marker!r}).read()\n"
        "try:\n"
        "    os.listdir(other); listed = True\n"
        "except PermissionError:\n"
        "    listed = False\n"
        "try:\n"
        "    open(os.path.join(other, 'secret')).read(); read = True\n"
        "except (PermissionError, FileNotFoundError):\n"
        "    read = False\n"
        "procs = [p for p in os.listdir('/proc') if p.isdigit()]\n"
        "sys.stdout.write(json.dumps({'uid': os.getuid(), 'listed': listed,"
        " 'read': read, 'procs': procs}))\n"
    )
    try:
        first, second = await asyncio.gather(
            _python(first_script), _python(second_script, timeout_s=10)
        )
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(marker)
    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    report = json.loads(second.stdout)
    assert 20000 <= report["uid"] <= 20007
    assert report["listed"] is False
    assert report["read"] is False
    assert report["procs"] == ["1"]


@_needs_executor_rights
async def test_a_killed_run_takes_its_background_processes_with_it(uid_pool) -> None:  # type: ignore[no-untyped-def]
    """A run that daemonizes a child must not leave it alive holding the uid."""
    uid_pool("20010-20010")
    script = (
        "import os, subprocess, sys, time;"
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'],"
        " start_new_session=True);"
        "time.sleep(60)"
    )
    run = await _python(script, timeout_s=2)
    assert run.timed_out
    assert not _processes_of_uid(20010)


def _processes_of_uid(uid: int) -> list[str]:
    found = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/status") as handle:
                for line in handle:
                    if line.startswith("Uid:") and int(line.split()[1]) == uid:
                        found.append(pid)
        except (OSError, ValueError):
            continue
    return found


@_needs_executor_rights
async def test_a_run_exit_status_survives_the_supervising_parent() -> None:
    """The shim parent passes the run's exit back unchanged: a code, or the
    negative signal a kernel-raised fault produces (so a crash still reads as
    a crash)."""
    exited = await _python("import sys; sys.exit(7)")
    assert exited.returncode == 7
    crashed = await _python("import ctypes; ctypes.string_at(0)")
    assert crashed.returncode == -signal.SIGSEGV
