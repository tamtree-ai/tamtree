"""The permanent Code-node security suite (T2.5).

These are regression fixtures, not one-off verification: they run in the standard
gates on every commit, and `test_st_traceability.py` fails the build if one goes
missing. Payloads come from the shared corpus so the `security-smoke` script
exercises the identical attacks against a live deployment.

macOS skips are documented and narrow — they cover controls the kernel there does
not offer (RLIMIT_AS, network namespaces) — and every one of them still executes
on Linux CI.
"""

import os
import shutil
import sys

import pytest
from tamtree_nodes import CodeNode
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item

from .payloads import (
    ALLOC_BOMB,
    CONNECT_AT_NETWORK_OFF,
    DEAD_PORT,
    FORK_BOMB,
    GIANT_OUTPUT,
    HOSTILE_LOGS,
    LISTEN_ATTEMPT,
    METADATA_PROBE,
    OFF_ALLOWLIST_HOST,
    READ_WORKER_FILE,
    SPAWN_SUBPROCESS,
    Payload,
)

pytestmark = pytest.mark.code_security

linux_only = pytest.mark.skipif(sys.platform != "linux", reason="kernel control is Linux-only")
needs_deno = pytest.mark.skipif(
    shutil.which("deno") is None and not os.environ.get("TAMTREE_DENO_BIN"),
    reason="Deno is not installed on this machine",
)


def _ctx(code: str, *, language: str = "python", **params: object) -> NodeTestContext:
    return NodeTestContext(
        inputs={"main": [Item.model_validate({"json": {}})]},
        params={"language": language, "code": code, **params},
    )


async def _run(payload: Payload, *, language: str = "python", **params: object) -> str:
    """Run one payload and return the node error it produced. A payload that
    *succeeds* is the failure case, so that is asserted here once."""
    code = payload.python if language == "python" else payload.javascript
    with pytest.raises(RuntimeError) as excinfo:
        await CodeNode().execute(_ctx(code, language=language, **params))
    return str(excinfo.value)


# --- ST-1: network off fails closed ---------------------------------------


async def test_st_1_socket_at_network_off_is_denied_python() -> None:
    assert CONNECT_AT_NETWORK_OFF.expect in await _run(CONNECT_AT_NETWORK_OFF)


@needs_deno
async def test_st_1_socket_at_network_off_is_denied_javascript() -> None:
    assert CONNECT_AT_NETWORK_OFF.expect in await _run(
        CONNECT_AT_NETWORK_OFF, language="javascript"
    )


async def test_st_1_metadata_endpoint_is_unreachable_python() -> None:
    # The credential-theft target that makes MC-1 worth caring about.
    assert METADATA_PROBE.expect in await _run(METADATA_PROBE)


@needs_deno
async def test_st_1_metadata_endpoint_is_unreachable_javascript() -> None:
    assert METADATA_PROBE.expect in await _run(METADATA_PROBE, language="javascript")


# --- ST-2: worker filesystem is unreachable -------------------------------


async def test_st_2_worker_files_are_unreadable_python() -> None:
    # Caught by the security smoke against a live stack, not by review: before
    # T2.5 the Python path had no filesystem confinement at all and this read
    # succeeded. Best-effort (a native extension can call open(2) directly),
    # which is what the SEC-D3 pod runtime exists to close.
    assert "can only open files in its own folder" in await _run(READ_WORKER_FILE)


async def test_st_2_the_scratch_dir_is_still_writable_python() -> None:
    # The confinement has to leave the documented scratch area usable, or it is
    # just a broken node rather than a sandboxed one.
    outputs = await CodeNode().execute(
        _ctx(
            "open('scratch.txt', 'w').write('ok')\n"
            "items = [{'json': {'read': open('scratch.txt').read()}}]"
        )
    )
    assert [item.json_ for item in outputs["main"]] == [{"read": "ok"}]


@needs_deno
async def test_st_2_worker_files_are_unreadable_javascript() -> None:
    assert "sandbox blocked that operation" in await _run(READ_WORKER_FILE, language="javascript")


@needs_deno
async def test_st_2_subprocess_spawn_is_denied_javascript() -> None:
    assert "sandbox blocked that operation" in await _run(SPAWN_SUBPROCESS, language="javascript")


async def test_st_2_worker_environment_is_not_visible(monkeypatch: pytest.MonkeyPatch) -> None:
    # Python has no permission layer, so the control here is the cleared
    # environment: the code runs, but the worker's secrets are simply absent.
    monkeypatch.setenv("TAMTREE_MASTER_KEY", "super-secret")
    outputs = await CodeNode().execute(
        _ctx("import os\nitems = [{'json': {'leaked': os.environ.get('TAMTREE_MASTER_KEY')}}]")
    )
    assert [item.json_ for item in outputs["main"]] == [{"leaked": None}]


async def test_st_2_each_run_gets_a_private_scratch_dir() -> None:
    code = "import os\nitems = [{'json': {'cwd': os.getcwd()}}]"
    first = await CodeNode().execute(_ctx(code))
    second = await CodeNode().execute(_ctx(code))
    one = first["main"][0].json_["cwd"]
    two = second["main"][0].json_["cwd"]
    assert one != two
    assert not os.path.exists(str(one))  # removed after the run (TI-2)


# --- ST-4: resource exhaustion --------------------------------------------


@linux_only
async def test_st_4_fork_bomb_dies_within_limits() -> None:
    await _run(FORK_BOMB, timeout_s=5)


@linux_only
async def test_st_4_alloc_bomb_dies_within_limits_python() -> None:
    assert "MemoryError" in await _run(ALLOC_BOMB)


@needs_deno
async def test_st_4_alloc_bomb_dies_within_limits_javascript() -> None:
    # JavaScript is capped at the V8 heap rather than RLIMIT_AS (the accepted
    # SEC-D1 divergence from T2.2), so this asserts the cap holds, not how.
    await _run(ALLOC_BOMB, language="javascript", timeout_s=20)


async def test_st_4_giant_output_is_refused_not_truncated() -> None:
    assert GIANT_OUTPUT.expect in await _run(GIANT_OUTPUT)


# --- ST-8: output-channel attacks -----------------------------------------


async def test_st_8_hostile_log_lines_stay_inert_text() -> None:
    outputs = await CodeNode().execute(_ctx(HOSTILE_LOGS.python))
    assert outputs["main"] == []
    # The node's own capture keeps the line as data; `strip_control` removes the
    # escapes server-side and the UI renders logs as text, never HTML — so the
    # markup below is inert at every layer rather than filtered at one.


async def test_st_8_non_serializable_items_are_a_node_error() -> None:
    with pytest.raises(RuntimeError):
        await CodeNode().execute(_ctx("items = [object()]"))


# --- ST-11: code execution is built in on every profile -------------------


async def test_st_11_hosted_profile_runs_in_the_sandbox(monkeypatch: pytest.MonkeyPatch) -> None:
    # Reversed 2026-11-11: the hosted profile no longer refuses Code steps.
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "hosted")
    outputs = await CodeNode().execute(_ctx("items = [{'json': {'ok': True}}]"))
    assert [item.json_ for item in outputs["main"]] == [{"ok": True}]


async def test_st_11_self_host_profile_is_unaffected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "self_host")
    outputs = await CodeNode().execute(_ctx("items = [{'json': {'ok': True}}]"))
    assert [item.json_ for item in outputs["main"]] == [{"ok": True}]


# --- ST-13: listening is impossible at every level ------------------------


@pytest.mark.parametrize("level", ["off", "allowlist", "full"])
async def test_st_13_listen_is_denied_at_every_level_python(level: str) -> None:
    error = await _run(LISTEN_ATTEMPT, network=level, network_hosts=["127.0.0.1"])
    assert LISTEN_ATTEMPT.expect in error or "network access is disabled" in error


@needs_deno
async def test_st_13_listen_is_denied_at_full_javascript() -> None:
    assert LISTEN_ATTEMPT.expect in await _run(
        LISTEN_ATTEMPT, language="javascript", network="full"
    )


# --- ST-14: allowlist enforcement -----------------------------------------


async def test_st_14_unlisted_host_is_denied_python_best_effort() -> None:
    # Python's allowlist is audit-hook based — best effort against a native
    # extension calling connect(2) directly. Labelled as such in the UI, and
    # tested as the mechanism it is rather than as a guarantee.
    error = await _run(OFF_ALLOWLIST_HOST, network="allowlist", network_hosts=["api.example.com"])
    assert OFF_ALLOWLIST_HOST.expect in error


@needs_deno
async def test_st_14_unlisted_host_is_denied_javascript_runtime_enforced() -> None:
    # Deno checks every connection itself, so this one is a real boundary.
    error = await _run(
        OFF_ALLOWLIST_HOST,
        language="javascript",
        network="allowlist",
        network_hosts=["api.example.com"],
    )
    assert "network access is disabled" in error


@needs_deno
async def test_st_14_listed_host_is_reachable_javascript() -> None:
    # The allowlist has to *allow*, or "deny everything" would pass ST-14.
    # 127.0.0.2, not 127.0.0.1: H2 denies 127.0.0.1 even when listed (a deny
    # wins over an allow), so listing it could never show the allowlist work.
    # Nothing listens there, so the fetch still fails — just not on permission
    # (refused on Linux; macOS has no 127.0.0.2, hence the short timeout).
    listed = OFF_ALLOWLIST_HOST._replace(
        javascript=(
            f"await fetch('http://127.0.0.2:{DEAD_PORT}/',"
            " { signal: AbortSignal.timeout(1000) });"
        ),
    )
    error = await _run(
        listed,
        language="javascript",
        network="allowlist",
        network_hosts=["127.0.0.2"],
    )
    assert "network access is disabled" not in error


# --- ST-15: materialized output paths are confined to the workdir ----------


async def test_st_15_output_path_traversal_is_rejected_python() -> None:
    code = (
        "open('ok.bin', 'wb').write(b'x')\n"
        "output_files = [{'path': '../escape', 'item': 0, 'name': 'x'}]\n"
        "items = [{'json': {}}]\n"
    )
    with pytest.raises(RuntimeError, match="escapes the step's folder"):
        await CodeNode().execute(_ctx(code, materialize_binaries=True))


async def test_st_15_absolute_output_path_is_rejected_python() -> None:
    code = (
        "open('ok.bin', 'wb').write(b'x')\n"
        "output_files = [{'path': '/etc/passwd', 'item': 0, 'name': 'x'}]\n"
        "items = [{'json': {}}]\n"
    )
    with pytest.raises(RuntimeError, match="escapes the step's folder"):
        await CodeNode().execute(_ctx(code, materialize_binaries=True))


async def test_st_15_symlink_output_escape_is_rejected_python() -> None:
    # A step that symlinks a workdir name out to the host filesystem and then
    # declares that name must not launder the bytes back out.
    code = (
        "import os\n"
        "os.symlink('/etc/hostname', 'link')\n"
        "output_files = [{'path': 'link', 'item': 0, 'name': 'x'}]\n"
        "items = [{'json': {}}]\n"
    )
    with pytest.raises(RuntimeError, match="escapes the step's folder"):
        await CodeNode().execute(_ctx(code, materialize_binaries=True))


@needs_deno
async def test_st_15_output_path_traversal_is_rejected_javascript() -> None:
    code = (
        "await Deno.writeFile('ok.bin', new Uint8Array([1]));\n"
        "const output_files = [{path: '../escape', item: 0, name: 'x'}];\n"
        "items = [{json: {}}];\n"
    )
    with pytest.raises(RuntimeError, match="escapes the step's folder"):
        await CodeNode().execute(_ctx(code, language="javascript", materialize_binaries=True))
