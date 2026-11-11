"""E4 (code-execution-independent): one isolation rule for every code path.

With the rule on (the wiring turns it on everywhere but dev), a step that runs
with the network off fails where this host cannot give it an empty network
namespace, instead of running behind the in-process guards alone. The same
rule covers the Code node and `code_run`; a step that asked for network has no
namespace to require and still runs.
"""

from __future__ import annotations

from typing import Any

import pytest
import tamtree_nodes.code as code_module
from tamtree_kernel.workspace_runtime import (
    CODE_ISOLATION_UNAVAILABLE,
    is_runtime_configuration_refusal,
)
from tamtree_nodes import CodeNode
from tamtree_nodes.code import SubprocessToolRuntime
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import ToolLimits, ToolResult, ToolSpec
from tamtree_plugin_sdk.context import NodeConfigurationError

pytestmark = pytest.mark.code_security

_CODE = ToolSpec(id="tool_code", kind="code", entrypoint="code")


@pytest.fixture
def no_netns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(code_module, "netns_isolation_available", lambda: False)


def _strict() -> SubprocessToolRuntime:
    runtime = SubprocessToolRuntime()
    runtime.set_isolation_required(True)
    return runtime


async def _run(runtime: SubprocessToolRuntime, network: str = "off", **extra: Any) -> ToolResult:
    return await runtime.execute(
        _CODE,
        {"code": "items = [{'json': {'ok': True}}]", "language": "python", **extra},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(network=network, timeout_s=15),  # type: ignore[arg-type]
    )


async def test_a_network_off_step_fails_without_a_netns(no_netns: None) -> None:
    result = await _run(_strict())
    assert not result.ok
    assert result.error == CODE_ISOLATION_UNAVAILABLE
    # The operator's to fix, not a retry: surfaced verbatim by the node.
    assert is_runtime_configuration_refusal(result.error)


async def test_a_step_that_asked_for_network_still_runs(no_netns: None) -> None:
    result = await _run(_strict(), network="full")
    assert result.ok, result.error


async def test_code_run_follows_the_same_rule(no_netns: None) -> None:
    result = await _strict().execute(
        ToolSpec(id="code_run", kind="code", entrypoint="code_run"),
        {"code": "result = 1", "language": "python", "code_run": {"files": {}}},
        workspace_id="ws",
        idempotency_key=None,
        limits=ToolLimits(network="off", timeout_s=15),
    )
    assert result.error == "code_run needs network isolation, which this worker doesn't have"


async def test_without_the_rule_behaviour_is_unchanged(no_netns: None) -> None:
    # A bare construction (tests, dev tools) is not strict; the wiring decides.
    result = await _run(SubprocessToolRuntime())
    assert result.ok, result.error


async def test_the_code_node_reports_it_as_configuration_not_a_crash(no_netns: None) -> None:
    ctx = NodeTestContext(inputs={"main": []}, params={"language": "python", "code": "items = []"})
    with pytest.raises(NodeConfigurationError) as excinfo:
        await CodeNode(_strict()).execute(ctx)
    assert CODE_ISOLATION_UNAVAILABLE in str(excinfo.value)


async def test_an_executor_takes_every_code_call(no_netns: None) -> None:
    """E3: with an executor set, nothing runs here, rule or no rule."""
    seen: list[str] = []

    class Executor:
        async def execute(self, tool: ToolSpec, input: dict[str, Any], **_: Any) -> ToolResult:
            seen.append(input["code"])
            return ToolResult(ok=True, output={"items": [], "logs": []}, error=None, duration_ms=1)

    runtime = _strict()
    runtime.set_code_executor(Executor())
    result = await _run(runtime)
    assert result.ok
    assert seen == ["items = [{'json': {'ok': True}}]"]
