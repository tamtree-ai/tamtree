"""P9.2 Execute Sub-workflow — a pipeline step that runs another pipeline.

Time-skipping workflow tests over the real `PipelineWorkflow` child wiring:
the referenced flow runs as a child sharing the parent's run row (prefixed
steps, P4.10 rules), its trigger receives the parent's staged items after the
`input_schema` contract check, and its last output becomes the step's output.
Contract violations fail the node through the ordinary on_error matrix
without ever starting the child.
"""

from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    PipelineWorkflow,
    RunInput,
    RuntimeContext,
    StepRecord,
    UsageTotals,
    step_output_key,
)
from tamtree_engine.lifecycle import RunLifecycleStatus, validate_transition
from tamtree_engine.stores import nested_trigger_input_key
from tamtree_engine.temporal import create_worker
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_nodes.utility import ManualTriggerNode, SubworkflowNode, SubworkflowTriggerNode
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.client import Client, WorkflowFailureError
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

from .poll_store_stubs import PollStoreStubs

STEP_COST = Decimal("0.010500")  # 1000 in + 500 out at the priced fake rate


# -- doubles ----------------------------------------------------------------


class RecordingRunStore(PollStoreStubs):
    """RunStore double: records steps/transitions, trips `budget_exceeded`
    at `limit` (None = unlimited)."""

    def __init__(self, limit: Decimal | None = None) -> None:
        self.limit = limit
        self.status: RunLifecycleStatus = "queued"
        self.transitions: list[RunLifecycleStatus] = []
        self.steps: list[StepRecord] = []

    def _spent(self) -> Decimal:
        return sum(
            (
                record.cost_usd
                for record in self.steps
                # T8: `cost_usd` is nullable. SQL `SUM` skips NULLs and so does
                # this — an unpriced step contributes nothing to a budget here
                # exactly as it does in Postgres, so the double keeps telling
                # the truth about the gate rather than a friendlier version.
                if record.status != "running" and record.cost_usd is not None
            ),
            Decimal(0),
        )

    async def transition_run(
        self,
        workspace_id: str,
        run_id: str,
        status: RunLifecycleStatus,
        *,
        error: dict[str, str] | None = None,
        output_ref: str | None = None,
    ) -> None:
        if validate_transition(self.status, status):
            self.status = status
            self.transitions.append(status)

    async def record_step(self, record: StepRecord) -> None:
        self.steps.append(record)

    async def budget_exceeded(self, workspace_id: str) -> bool:
        return self.limit is not None and self._spent() >= self.limit

    async def usage_totals(self, workspace_id: str, run_id: str) -> UsageTotals:
        return UsageTotals(total_cost_usd=self._spent(), tokens_in=0, tokens_out=0)

    async def clear_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str
    ) -> None:
        return None

    async def advance_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str, temporal: object
    ) -> str | None:
        # Nothing ever waits in this fake's queue: an advance clears the pointer.
        await self.clear_conversation(workspace_id, conversation_id, workflow_id=workflow_id)
        return None

    async def claim_queued_reply(
        self, workspace_id: str, conversation_id: str, *, run_id: str
    ) -> None:
        return None

    async def take_message(
        self, workspace_id: str, conversation_id: str, message_id: str, *, run_id: str
    ) -> None:
        return None

    async def deliver_message(
        self, workspace_id: str, conversation_id: str, message_id: str, *, run_id: str
    ) -> bool:
        return True

    async def create_triggered_run(
        self,
        workspace_id: str,
        flow_id: str,
        trigger_type: str,
        *,
        idempotency_key: str,
        trigger_id: str | None = None,
    ) -> None:
        return None

    async def create_error_run(
        self, workspace_id: str, flow_id: str, *, failed_run_id: str, idempotency_key: str
    ) -> None:
        return None


class PricedResolver:
    async def resolve_profile(
        self, workspace_id: str, name: str | None = None
    ) -> dict[str, Any] | None:
        return None

    async def resolve_builtin(self, workspace_id: str, builtin: str) -> dict[str, Any] | None:
        return await self.resolve_profile(workspace_id, None)

    async def resolve_route(
        self,
        workspace_id: str,
        *,
        tier: str | None = None,
        profile_name: str | None = None,
    ) -> list[dict[str, Any]]:
        return []

    async def test_connection(self, workspace_id: str, profile_id: str) -> dict[str, Any]:
        return {"ok": True, "message": "connected", "latency_ms": 0}

    async def resolve_pricing(self, provider: str, model: str) -> dict[str, Any] | None:
        if (provider, model) != ("fake", "fake-model"):
            return None
        return {"input_per_1k": Decimal("0.003"), "output_per_1k": Decimal("0.015")}


def _manifest(name: str) -> NodeManifest:
    return NodeManifest.model_validate(
        {
            "name": name,
            "display_name": name,
            "description": "test node",
            "category": "test",
            "kind": "action",
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )


class SourceNode:
    """Parent-side source: emits the item the sub-workflow step forwards."""

    manifest: ClassVar[NodeManifest] = _manifest("test.source")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item.model_validate({"json": {"n": 1}})]}


class DoubleNode:
    """Child-side worker: doubles each incoming `n` (and can price usage)."""

    manifest: ClassVar[NodeManifest] = _manifest("test.double")
    priced: ClassVar[bool] = False

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        if DoubleNode.priced:
            ctx.report_usage(tokens_in=1000, tokens_out=500, provider="fake", model="fake-model")
        return {
            "main": [
                Item.model_validate({"json": {"n": item.json_["n"] * 2}})
                for item in ctx.input_items()
            ]
        }


class ProbeNode:
    received: ClassVar[dict[str, list[Item]]] = {}
    manifest: ClassVar[NodeManifest] = _manifest("test.probe")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ProbeNode.received[ctx.node_id] = ctx.input_items()
        return {"main": ctx.input_items()}


def _parent_flow(*, on_error: str = "stop") -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "src", "type": "test.source", "position": (0.0, 0.0)},
                {
                    "id": "s",
                    "type": "tamtree.subworkflow",
                    "position": (1.0, 0.0),
                    "params": {"flow_id": "flow-child"},
                    "settings": {"on_error": on_error},
                },
                {"id": "p", "type": "test.probe", "position": (2.0, 0.0)},
            ],
            "connections": [
                {"from_node": "src", "from_port": "main", "to_node": "s", "to_port": "main"},
                {"from_node": "s", "from_port": "main", "to_node": "p", "to_port": "main"},
            ],
            "nodes_in_order": ["src", "s", "p"],
        }
    )


def _child_flow(*, schema: Any = None, with_trigger: bool = True) -> FlowDefinition:
    nodes: list[dict[str, Any]] = [{"id": "d", "type": "test.double", "position": (1.0, 0.0)}]
    connections: list[dict[str, Any]] = []
    order = ["d"]
    if with_trigger:
        nodes.insert(
            0,
            {
                "id": "t",
                "type": "tamtree.subworkflow_trigger",
                "position": (0.0, 0.0),
                "params": {"input_schema": schema} if schema is not None else {},
            },
        )
        connections.append(
            {"from_node": "t", "from_port": "main", "to_node": "d", "to_port": "main"}
        )
        order = ["t", "d"]
    else:
        nodes.insert(0, {"id": "t", "type": "tamtree.manual_trigger", "position": (0.0, 0.0)})
        order = ["t", "d"]
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": nodes,
            "connections": connections,
            "nodes_in_order": order,
        }
    )


def _registry() -> PluginRegistry:
    registry = PluginRegistry()
    impls = (
        SourceNode(),
        DoubleNode(),
        ProbeNode(),
        SubworkflowNode(),
        SubworkflowTriggerNode(),
        ManualTriggerNode(),
    )
    for impl in impls:
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    return registry


def _ctx(
    flows: dict[tuple[str, int], FlowDefinition],
    runs: RecordingRunStore,
    store: InMemoryObjectStore,
) -> RuntimeContext:
    return RuntimeContext(
        registry=_registry(),
        settings=EngineSettings(),
        object_store=store,
        flows=InMemoryFlowProvider(flows),
        runs=runs,
        models=PricedResolver(),
    )


@pytest.fixture(scope="module")
async def env() -> AsyncIterator[WorkflowEnvironment]:
    environment = await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    )
    try:
        yield environment
    finally:
        await environment.shutdown()


@pytest.fixture
def client(env: WorkflowEnvironment) -> Client:
    return env.client


async def test_subworkflow_round_trip_shares_run_and_feeds_downstream(client: Client) -> None:
    ProbeNode.received.clear()
    DoubleNode.priced = False
    runs = RecordingRunStore()
    store = InMemoryObjectStore()
    schema = {"type": "object", "required": ["n"], "properties": {"n": {"type": "integer"}}}
    ctx = _ctx(
        {("flow-parent", 1): _parent_flow(), ("flow-child", 1): _child_flow(schema=schema)},
        runs,
        store,
    )
    run = RunInput(run_id="run-sw", flow_id="flow-parent", flow_version=1, workspace_id="ws-1")
    async with create_worker(client, ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run, run, id="wf-run-sw", task_queue=TQ_DEFAULT
        )
    assert output.status == "succeeded"
    # The parent's items were staged as the child's trigger doc under the
    # node's prefix, after passing the input contract.
    staged = await store.get_json(nested_trigger_input_key("ws-1", "run-sw", "s."))
    assert staged == {"main": [{"json": {"n": 1}, "binary": None}]}
    # The child shared the run row: its steps landed prefixed.
    assert any(record.node_id == "s.d" for record in runs.steps)
    # The child's last output became the step's output and reached the probe.
    doc = await store.get_json(step_output_key("ws-1", "run-sw", "s"))
    assert doc == {"main": [{"json": {"n": 2}, "binary": None}]}
    assert [item.json_ for item in ProbeNode.received["p"]] == [{"n": 2}]


async def test_input_contract_violation_stops_the_run(client: Client) -> None:
    ProbeNode.received.clear()
    runs = RecordingRunStore()
    store = InMemoryObjectStore()
    schema = {
        "type": "object",
        "required": ["missing"],
        "properties": {"missing": {"type": "string"}},
    }
    ctx = _ctx(
        {("flow-parent", 1): _parent_flow(), ("flow-child", 1): _child_flow(schema=schema)},
        runs,
        store,
    )
    run = RunInput(run_id="run-swv", flow_id="flow-parent", flow_version=1, workspace_id="ws-1")
    async with create_worker(client, ctx, TQ_DEFAULT):
        with pytest.raises(WorkflowFailureError) as excinfo:
            await client.execute_workflow(
                PipelineWorkflow.run, run, id="wf-run-swv", task_queue=TQ_DEFAULT
            )
    assert "expected input" in str(excinfo.value.cause)
    assert runs.transitions[-1] == "failed"
    # The child never started: nothing staged, no prefixed steps, no probe.
    assert await store.get_json(nested_trigger_input_key("ws-1", "run-swv", "s.")) is None
    assert not any(record.node_id.startswith("s.") for record in runs.steps)
    assert "p" not in ProbeNode.received


async def test_input_contract_violation_routes_on_error_continue(client: Client) -> None:
    ProbeNode.received.clear()
    runs = RecordingRunStore()
    store = InMemoryObjectStore()
    schema = {
        "type": "object",
        "required": ["missing"],
        "properties": {"missing": {"type": "string"}},
    }
    ctx = _ctx(
        {
            ("flow-parent", 1): _parent_flow(on_error="continue"),
            ("flow-child", 1): _child_flow(schema=schema),
        },
        runs,
        store,
    )
    run = RunInput(run_id="run-swc", flow_id="flow-parent", flow_version=1, workspace_id="ws-1")
    async with create_worker(client, ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run, run, id="wf-run-swc", task_queue=TQ_DEFAULT
        )
    assert output.status == "succeeded"  # §6.6 continue: error item on "main"
    (item,) = ProbeNode.received["p"]
    assert item.json_["error"]["code"] == "SUBFLOW_ERROR"
    assert "expected input" in item.json_["error"]["message"]


async def test_child_without_subworkflow_trigger_is_refused(client: Client) -> None:
    runs = RecordingRunStore()
    store = InMemoryObjectStore()
    ctx = _ctx(
        {
            ("flow-parent", 1): _parent_flow(),
            ("flow-child", 1): _child_flow(with_trigger=False),
        },
        runs,
        store,
    )
    run = RunInput(run_id="run-swt", flow_id="flow-parent", flow_version=1, workspace_id="ws-1")
    async with create_worker(client, ctx, TQ_DEFAULT):
        with pytest.raises(WorkflowFailureError) as excinfo:
            await client.execute_workflow(
                PipelineWorkflow.run, run, id="wf-run-swt", task_queue=TQ_DEFAULT
            )
    assert "no Sub-workflow Trigger" in str(excinfo.value.cause)


async def test_unpublished_child_fails_the_run_instead_of_stranding_it(client: Client) -> None:
    """Issues batch 2 #1: a child flow with no published version is refused at
    plan time — before any step runs — and the run *ends* `failed` with a
    sentence the author can act on. It used to stay `queued` forever: the
    refusal came before `queued -> running`, so `finalize_run` hit an illegal
    `queued -> failed`, and the workflow failed as a platform fault on top."""
    ProbeNode.received.clear()
    runs = RecordingRunStore()
    store = InMemoryObjectStore()
    ctx = _ctx({("flow-parent", 1): _parent_flow()}, runs, store)  # child never published
    run = RunInput(run_id="run-swu", flow_id="flow-parent", flow_version=1, workspace_id="ws-1")
    async with create_worker(client, ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run, run, id="wf-run-swu", task_queue=TQ_DEFAULT
        )
    assert output.status == "failed"  # a business outcome, not a failed workflow
    assert output.run_error is not None
    assert output.run_error.code == "resource.flow_unpublished"
    assert output.run_error.node_id == "s"
    assert "publish it" in (output.error or "")
    assert runs.transitions == ["running", "failed"]
    assert runs.steps == []  # nothing ran
    assert ProbeNode.received == {}


async def test_depth_guard_refuses_runaway_recursion(client: Client) -> None:
    ProbeNode.received.clear()
    runs = RecordingRunStore()
    store = InMemoryObjectStore()
    ctx = _ctx(
        {
            ("flow-parent", 1): _parent_flow(on_error="continue"),
            ("flow-child", 1): _child_flow(),
        },
        runs,
        store,
    )
    # A run already three levels deep: the guard fires before staging.
    run = RunInput(
        run_id="run-swd",
        flow_id="flow-parent",
        flow_version=1,
        workspace_id="ws-1",
        step_prefix="a.b.c.",
    )
    async with create_worker(client, ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run, run, id="wf-run-swd", task_queue=TQ_DEFAULT
        )
    assert output.status == "succeeded"  # nested + continue: parent decides
    doc = await store.get_json(step_output_key("ws-1", "run-swd", "a.b.c.s"))
    assert doc is not None
    (raw,) = doc["main"]
    assert "max nesting depth" in raw["json"]["error"]["message"]


async def test_subflow_budget_trip_cancels_the_parent(client: Client) -> None:
    ProbeNode.received.clear()
    DoubleNode.priced = True
    try:
        runs = RecordingRunStore(limit=Decimal("0.01"))  # the child's step trips it
        store = InMemoryObjectStore()
        ctx = _ctx(
            {("flow-parent", 1): _parent_flow(), ("flow-child", 1): _child_flow()},
            runs,
            store,
        )
        run = RunInput(run_id="run-swb", flow_id="flow-parent", flow_version=1, workspace_id="ws-1")
        async with create_worker(client, ctx, TQ_DEFAULT):
            output = await client.execute_workflow(
                PipelineWorkflow.run, run, id="wf-run-swb", task_queue=TQ_DEFAULT
            )
    finally:
        DoubleNode.priced = False
    assert output.status == "cancelled"
    assert output.error == "budget_exceeded"
    assert runs.transitions[-1] == "cancelled"
    assert "p" not in ProbeNode.received  # downstream never ran
