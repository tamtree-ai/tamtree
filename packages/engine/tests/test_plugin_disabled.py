"""P5.7 mid-flight plugin disablement (§17.8).

A community/plugin node may be disabled for a workspace after a run has
already started. The worker checks plugin enablement at the step boundary,
so an in-flight run stops executing a node whose plugin was turned off — and
the step fails with a plain-language error rather than running the node.
"""

from typing import ClassVar

import pytest
from tamtree_engine import (
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    NodeStepInput,
    PipelineActivities,
    RunInput,
    RuntimeContext,
)
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.exceptions import ApplicationError
from temporalio.testing import ActivityEnvironment

# -- fakes ---------------------------------------------------------------


class CommunityNode:
    manifest: ClassVar[NodeManifest] = NodeManifest.model_validate(
        {
            "name": "community.hello",
            "display_name": "Hello",
            "description": "community plugin node",
            "category": "test",
            "kind": "action",
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item.model_validate({"json": {"ok": True}})]}


class FakeGate:
    def __init__(self, disabled: set[str]) -> None:
        self._disabled = frozenset(disabled)
        self.calls = 0

    async def disabled_plugins(self, workspace_id: str) -> frozenset[str]:
        self.calls += 1
        return self._disabled


PIPELINE = FlowDefinition.model_validate(
    {
        "flow_type": "pipeline",
        "nodes": [{"id": "a", "type": "community.hello", "position": (0.0, 0.0)}],
        "connections": [],
        "nodes_in_order": ["a"],
    }
)

RUN = RunInput(run_id="run-plugin-1", flow_id="flow-1", flow_version=1, workspace_id="ws-1")


def _wired(gate: FakeGate | None) -> PipelineActivities:
    registry = PluginRegistry()
    node = CommunityNode()
    registry.register(GROUP_NODES, node.manifest.name, node, plugin="community-plugin")
    ctx = RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        flows=InMemoryFlowProvider({("flow-1", 1): PIPELINE}),
        plugins=gate,
    )
    return PipelineActivities(ctx)


async def test_disabled_plugin_node_fails_the_step() -> None:
    gate = FakeGate({"community-plugin"})
    activities = _wired(gate)
    env = ActivityEnvironment()

    with pytest.raises(ApplicationError, match="turned off"):
        await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="a"))
    assert gate.calls == 1


async def test_enabled_plugin_node_runs() -> None:
    gate = FakeGate({"some-other-plugin"})
    activities = _wired(gate)
    env = ActivityEnvironment()

    result = await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="a"))
    assert result.status == "succeeded"


async def test_no_gate_wired_skips_the_check() -> None:
    activities = _wired(None)
    env = ActivityEnvironment()

    result = await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="a"))
    assert result.status == "succeeded"
