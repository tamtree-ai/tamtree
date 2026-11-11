"""E2 (code-execution-independent): the built-in code executor, over the wire.

A real gRPC server on a loopback port, dialled through the real
`GrpcWorkspaceRuntime`, running real code through `SubprocessToolRuntime`.
The point is the round trip: what the app's driver puts on the wire must come
back out of the executor as the same `input` the in-process driver gets, and
the result must come back as the same `ToolResult`.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from tamtree_exec.sandbox import netns_isolation_available
from tamtree_kernel.workspace_runtime import (
    GrpcWorkspaceRuntime,
    StaticEndpointResolver,
)
from tamtree_nodes.code import SubprocessToolRuntime
from tamtree_plugin_sdk import ToolLimits, ToolSpec
from tamtree_plugin_sdk.testing import ToolRuntimeContract

grpc = pytest.importorskip("grpc", reason="needs tamtree-kernel[runtime-client]")
rt = pytest.importorskip("tamtree_runtime_proto", reason="needs tamtree-kernel[runtime-client]")

from tamtree_server.code_executor import CodeExecutorService, _input_from_spec  # noqa: E402

pytestmark = pytest.mark.code_security

_CODE = ToolSpec(id="tool_code", kind="code", entrypoint="code")
_CODE_RUN = ToolSpec(id="code_run", kind="code", entrypoint="code_run")
_LIMITS = ToolLimits(network="off", timeout_s=15, memory_mb=256)


async def _serve() -> tuple[Any, str]:
    server = grpc.aio.server()
    port = server.add_insecure_port("127.0.0.1:0")
    rt.add_RuntimeServiceServicer_to_server(CodeExecutorService(concurrency=4), server)
    await server.start()
    return server, f"127.0.0.1:{port}"


@pytest.fixture
async def executor() -> AsyncIterator[GrpcWorkspaceRuntime]:
    server, address = await _serve()
    try:
        yield GrpcWorkspaceRuntime(StaticEndpointResolver(address))
    finally:
        await server.stop(None)


async def _both(tool: ToolSpec, tool_input: dict[str, Any], runtime: GrpcWorkspaceRuntime) -> Any:
    """Run the same call in-process and through the executor."""
    kwargs: dict[str, Any] = {"workspace_id": "ws", "idempotency_key": None, "limits": _LIMITS}
    local = await SubprocessToolRuntime().execute(tool, dict(tool_input), **kwargs)
    remote = await runtime.execute(tool, dict(tool_input), **kwargs)
    return local, remote


async def test_a_code_step_matches_the_in_process_driver(
    executor: GrpcWorkspaceRuntime,
) -> None:
    local, remote = await _both(
        _CODE,
        {
            "code": (
                "print('hello')\n"
                "items = [{'json': {'n': i['json']['n'] * 2, 'v': variables['k']}} for i in items]"
            ),
            "language": "python",
            "items": [{"json": {"n": 2}}, {"json": {"n": 5}}],
            "variables": {"k": 1},
        },
        executor,
    )
    assert remote.ok, remote.error
    assert remote.output == local.output
    # Integers stay integers across the wire (JSON, not a protobuf Struct).
    assert remote.output["items"][0]["json"] == {"n": 4, "v": 1}


async def test_code_run_files_data_and_result_cross_the_wire(
    executor: GrpcWorkspaceRuntime,
) -> None:
    """O2: `code_run`'s options are not contract fields; they ride `input_json`."""
    local, remote = await _both(
        _CODE_RUN,
        {
            "code": (
                "import csv, json\n"
                "rows = list(csv.DictReader(open('notes/orders.csv')))\n"
                "result = sum(int(r['qty']) for r in rows) + sum(data)\n"
                "open('out/total.txt', 'w').write(str(result))"
            ),
            "language": "python",
            "data": [10],
            "code_run": {"files": {"notes/orders.csv": "id,qty\n1,3\n2,4\n"}},
        },
        executor,
    )
    assert remote.ok, remote.error
    assert remote.output == local.output
    assert remote.output["result"] == 17
    assert remote.output["files_written"] == {"total.txt": "17"}


async def test_code_run_import_allowlist_applies_through_the_executor(
    executor: GrpcWorkspaceRuntime,
) -> None:
    _, remote = await _both(
        _CODE_RUN,
        {"code": "import socket", "language": "python", "code_run": {"files": {}}},
        executor,
    )
    assert not remote.ok


async def test_require_netns_reaches_the_executor(executor: GrpcWorkspaceRuntime) -> None:
    _, remote = await _both(
        _CODE_RUN,
        {
            "code": "result = 1",
            "language": "python",
            "code_run": {"files": {}},
            "require_netns": True,
        },
        executor,
    )
    if netns_isolation_available():
        assert remote.ok, remote.error
    else:
        assert remote.error == "code_run needs network isolation, which this worker doesn't have"


async def test_a_failure_carries_its_logs_and_line(executor: GrpcWorkspaceRuntime) -> None:
    local, remote = await _both(
        _CODE,
        {"code": "print('before')\nraise ValueError('boom')", "language": "python"},
        executor,
    )
    assert not remote.ok
    assert remote.error == local.error
    assert remote.output == local.output
    assert remote.output["logs"] == ["before"]


async def test_packages_are_refused_not_run_without_them(
    executor: GrpcWorkspaceRuntime,
) -> None:
    """E3 carries package sets. Until then the step fails; it never runs
    without the packages it declared."""
    _, remote = await _both(
        _CODE,
        {"code": "items = []", "language": "python", "package_set_hash": "sha256:abc"},
        executor,
    )
    assert not remote.ok
    assert "package support isn't configured" in (remote.error or "")


async def test_an_app_step_is_refused() -> None:
    server, address = await _serve()
    try:
        runtime = GrpcWorkspaceRuntime(StaticEndpointResolver(address))
        result = await runtime.execute(
            ToolSpec(id="app", kind="app", entrypoint="app"),
            {"app_id": "a1", "app_version": "1"},
            workspace_id="ws",
            idempotency_key=None,
            limits=_LIMITS,
        )
    finally:
        await server.stop(None)
    assert not result.ok
    assert result.error == "the code executor runs code steps, not Apps"


async def test_health_speaks_the_contract_major() -> None:
    server, address = await _serve()
    channel = grpc.aio.insecure_channel(address)
    try:
        health = await rt.RuntimeServiceStub(channel).Health(rt.HealthRequest())
    finally:
        await channel.close()
        await server.stop(None)
    assert health.status == rt.ServingStatus.SERVING_STATUS_SERVING
    assert health.contract_version == rt.CONTRACT_VERSION
    assert health.isolation.runtime_class == "tamtree-sandbox"


def test_input_is_rebuilt_from_inline_code_and_payload() -> None:
    spec = rt.ExecutionSpec(
        inline=rt.InlineCode(
            language=rt.Language.LANGUAGE_NODE, source="return 1", package_set_hash="sha256:x"
        ),
        input_json=b'{"items": [], "code_run": {"files": {}}}',
    )
    assert _input_from_spec(rt, spec) == {
        "items": [],
        "code_run": {"files": {}},
        "code": "return 1",
        "language": "javascript",
        "package_set_hash": "sha256:x",
    }


class TestCodeExecutorContract(ToolRuntimeContract):
    """The §17.6 conformance suite both drivers pass, run against the executor."""

    address: str

    @pytest.fixture(autouse=True)
    async def _executor(self) -> AsyncIterator[None]:
        server, self.address = await _serve()
        try:
            yield
        finally:
            await server.stop(None)

    def make_runtime(self) -> GrpcWorkspaceRuntime:
        return GrpcWorkspaceRuntime(StaticEndpointResolver(self.address))

    def make_tool(self, *, side_effecting: bool = False) -> ToolSpec:
        return ToolSpec(
            id="tool_code", kind="code", side_effecting=side_effecting, entrypoint="code"
        )
