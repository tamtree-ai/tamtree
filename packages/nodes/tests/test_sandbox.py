"""T2.1 acceptance: the SEC-D1 controls in `tamtree_nodes.sandbox`.

Mechanism tests — that each control is applied and that its failure mode is a
clean node error. The hostile-payload escape attempts (fork bomb, worker-path
reads, socket probes) are the ST-x security suite, seeded in T2.5.

Linux-only behaviour is skipped on macOS dev but still runs on CI, per SEC-D1's
"logged warning where the platform doesn't support it".
"""

import asyncio
import glob
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest
from tamtree_nodes import CodeNode, sandbox
from tamtree_nodes.sandbox import (
    MAX_PAYLOAD_BYTES,
    PayloadTooLarge,
    SandboxResult,
    UnsafeWorkdirPath,
    loopback_in_netns_available,
    netns_isolation_available,
    run_sandboxed,
    safe_workdir_path,
    sandbox_env,
)
from tamtree_nodes.testing import NodeTestContext
from tamtree_sdk import Item

linux_only = pytest.mark.skipif(sys.platform != "linux", reason="SEC-D1 control is Linux-only")


def _ctx(code: str, **params: object) -> NodeTestContext:
    return NodeTestContext(
        inputs={"main": []}, params={"language": "python", "code": code, **params}
    )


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
    pidfile = tmp_path / "grandchild.pid"
    script = (
        "import os,time\n"
        "if os.fork() == 0:\n"
        f"    open({str(pidfile)!r}, 'w').write(str(os.getpid()))\n"
        "    time.sleep(120)\n"
        "else:\n"
        "    time.sleep(120)\n"
    )
    run = await _python(script, timeout_s=2)
    assert run.timed_out
    grandchild = int(pidfile.read_text())
    await asyncio.sleep(0.5)
    with pytest.raises(ProcessLookupError):
        os.kill(grandchild, 0)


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


async def test_code_node_reports_oversized_output_in_plain_language() -> None:
    code = "items = [{'json': {'blob': 'x' * 1024 * 1024}} for _ in range(12)]"
    with pytest.raises(RuntimeError, match="more than 10 MB of output"):
        await CodeNode().execute(_ctx(code))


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


async def test_network_is_still_denied_where_namespaces_are_unavailable() -> None:
    # macOS dev has no netns; the audit hook must still fail the connection
    # closed, which is exactly the defense-in-depth SEC-D1 asks for.
    code = "import socket\nsocket.create_connection(('127.0.0.1', 9), timeout=1)"
    with pytest.raises(RuntimeError, match="network access is disabled"):
        await CodeNode().execute(_ctx(code))


async def test_items_still_round_trip_under_the_hardened_sandbox() -> None:
    ctx = NodeTestContext(
        inputs={"main": [Item.model_validate({"json": {"n": 3}})]},
        params={
            "language": "python",
            "code": "items = [{'json': {'n': item['json']['n'] + 1}} for item in items]",
        },
    )
    outputs = await CodeNode().execute(ctx)
    assert [item.json_ for item in outputs["main"]] == [{"n": 4}]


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
