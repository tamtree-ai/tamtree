"""H6 — a workspace's declarative node, dispatched like any other step (D-H5).

The property under test is an absence: there is no declarative branch in the
step machinery. A `Node`-family row resolves through the same lookup, plans
through the same `ExecutionPlan`, executes through the same `_execute_step`, and
persists through the same output key as an installed node — the only difference
is which side of the §20.2 rule-4 boundary interpreted the spec.

`DeclarativeNodeGate` is faked here rather than run against Postgres: the seam
*is* the unit, and the Postgres half is covered where the rows live
(`packages/server/tests/test_declarative_nodes.py`, against `tamtree_app`).
"""

from typing import Any, ClassVar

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
from tamtree_kernel.declarative_node_spec import DeclarativeNodeSpec
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.exceptions import ApplicationError
from temporalio.testing import ActivityEnvironment

SPEC: dict[str, Any] = {
    "kind": "custom.acme-tickets",
    "display_name": "Acme Tickets",
    "params": [{"name": "project", "label": "Project", "type": "string"}],
    "operation": {
        "url": "https://api.acme.example/projects/{param.project}/tickets",
        "response": {"record_path": "data"},
    },
}


class FakeNodeGate:
    """The seam, standing in for `PostgresDeclarativeNodeGate`.

    It applies the output spec exactly as the real one does, because that is the
    contract the engine relies on: `run_node_operation` returns objects, one per
    output item, and the engine wraps each in an `Item` and does nothing else.
    """

    def __init__(self, specs: dict[str, dict[str, Any]], records: list[Any] | None = None) -> None:
        self._specs = {name: DeclarativeNodeSpec.model_validate(raw) for name, raw in specs.items()}
        self._records = records if records is not None else [{"id": "t-1"}, {"id": "t-2"}]
        self.calls: list[dict[str, Any]] = []

    async def node_manifests(self, workspace_id: str) -> dict[str, dict[str, Any]]:
        return {
            name: spec.node_manifest().model_dump(mode="json") for name, spec in self._specs.items()
        }

    async def run_trigger_poll(
        self,
        workspace_id: str,
        node_type: str,
        *,
        params: dict[str, Any],
        credential: dict[str, str] | None,
        watermark: str | None,
        http: Any,
    ) -> tuple[list[Any], str | None]:
        raise NotImplementedError  # this fake serves action nodes only

    async def run_node_operation(
        self,
        workspace_id: str,
        node_type: str,
        *,
        params: dict[str, Any],
        credential: dict[str, str] | None,
        items: list[dict[str, Any]],
        http: Any,
    ) -> list[dict[str, Any]]:
        self.calls.append(
            {
                "workspace_id": workspace_id,
                "node_type": node_type,
                "params": params,
                "credential": credential,
                "items": items,
                "http": http,
            }
        )
        return [record for record in self._records]


class ShippedNode:
    """A code-tier node registered under the *same* name, for the precedence test."""

    manifest: ClassVar[NodeManifest] = NodeManifest.model_validate(
        {
            "name": "custom.acme-tickets",
            "display_name": "Acme Tickets (code)",
            "description": "the installed one",
            "category": "test",
            "kind": "action",
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item.model_validate({"json": {"from": "code"}})]}


PIPELINE = FlowDefinition.model_validate(
    {
        "flow_type": "pipeline",
        "nodes": [
            {
                "id": "a",
                "type": "custom.acme-tickets",
                "position": (0.0, 0.0),
                "params": {"project": "atlas"},
            }
        ],
        "connections": [],
        "nodes_in_order": ["a"],
    }
)

RUN = RunInput(run_id="run-declnode-1", flow_id="flow-1", flow_version=1, workspace_id="ws-1")


def _wired(gate: FakeNodeGate | None, *, install_code_node: bool = False) -> PipelineActivities:
    registry = PluginRegistry()
    if install_code_node:
        node = ShippedNode()
        registry.register(GROUP_NODES, node.manifest.name, node, plugin="acme-plugin")
    return PipelineActivities(
        RuntimeContext(
            registry=registry,
            settings=EngineSettings(),
            object_store=InMemoryObjectStore(),
            flows=InMemoryFlowProvider({("flow-1", 1): PIPELINE}),
            declarative_nodes=gate,
        )
    )


async def _run_step(activities: PipelineActivities) -> Any:
    return await ActivityEnvironment().run(activities.run_node, NodeStepInput(run=RUN, node_id="a"))


# -- dispatch -------------------------------------------------------------------


async def test_a_declarative_node_executes_as_a_step() -> None:
    gate = FakeNodeGate({"custom.acme-tickets": SPEC})
    result = await _run_step(_wired(gate))

    assert result.status == "succeeded"
    assert result.items_count == 2
    assert result.emitted_ports == ["main"]


async def test_the_step_passes_its_resolved_params_to_the_gate() -> None:
    gate = FakeNodeGate({"custom.acme-tickets": SPEC})
    await _run_step(_wired(gate))

    assert gate.calls[0]["params"] == {"project": "atlas"}
    assert gate.calls[0]["workspace_id"] == "ws-1"
    assert gate.calls[0]["node_type"] == "custom.acme-tickets"


async def test_the_step_hands_the_gate_its_own_egress_policed_client() -> None:
    """BC-F: no new trust surface — the declarative node reaches the network
    through the same client the code-tier node beside it would."""
    gate = FakeNodeGate({"custom.acme-tickets": SPEC})
    await _run_step(_wired(gate))

    client = gate.calls[0]["http"]
    assert hasattr(client, "request")  # a SafeHttpClient, built by the step context


async def test_the_plan_sees_a_declarative_node() -> None:
    """`load_execution_plan` validates the flow against the catalog, so a node
    missing from the overlay would fail the run before any step executed."""
    gate = FakeNodeGate({"custom.acme-tickets": SPEC})
    plan = await ActivityEnvironment().run(_wired(gate).load_execution_plan, RUN)

    assert [(node.id, node.type) for node in plan.nodes] == [("a", "custom.acme-tickets")]


# -- precedence (D-G5) ----------------------------------------------------------


async def test_code_wins_a_name_clash() -> None:
    """An installed plugin is a more privileged act than a row of tenant data;
    letting the row shadow it would be a privilege inversion."""
    gate = FakeNodeGate({"custom.acme-tickets": SPEC})
    result = await _run_step(_wired(gate, install_code_node=True))

    assert result.status == "succeeded"
    assert gate.calls == []  # the registry answered; the row never ran


# -- degradation ----------------------------------------------------------------


async def test_without_a_gate_the_node_is_simply_absent() -> None:
    """§20.1: the kernel boots with zero declarative rows and no gate at all.
    The overlay must degrade to registry-only rather than fail closed."""
    with pytest.raises(ApplicationError, match="no node implementation"):
        await _run_step(_wired(None))
