"""P4.10 nesting — crew-as-node (b) and pipeline-as-tool (c).

Time-skipping workflow tests over the real `PipelineWorkflow`/`CrewWorkflow`
child-workflow wiring: a pipeline step that *is* a crew, and a crew turn that
calls a pipeline as a tool. Both children share the parent's run row, so their
steps land on the parent ledger under a namespacing prefix, and a nested
budget trip cancels the whole run at the boundary. The deepagents harness is
faked behind the `SegmentRunner` seam (its real behavior lives in
`packages/ai`)."""

import contextlib
from collections.abc import AsyncIterator, Callable
from decimal import Decimal
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_CREW,
    TQ_DEFAULT,
    CrewRunInput,
    CrewWorkflow,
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
from tamtree_engine.temporal import create_worker
from tamtree_nodes.utility import CrewNode
from tamtree_sdk import (
    AuditEntry,
    ExecutionContext,
    FlowDefinition,
    Item,
    NodeManifest,
    PluginRegistry,
)
from tamtree_sdk.groups import GROUP_NODES
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

STEP_COST = Decimal("0.010500")  # 1000 in + 500 out at the priced fake rate


# -- doubles ----------------------------------------------------------------


class BudgetedRunStore:
    """RunStore double: records steps, sums terminal cost, trips
    `budget_exceeded` at `limit` (None = unlimited)."""

    def __init__(self, limit: Decimal | None = None) -> None:
        self.limit = limit
        self.status: RunLifecycleStatus = "queued"
        self.transitions: list[RunLifecycleStatus] = []
        self.steps: list[StepRecord] = []
        self.cleared: list[tuple[str, str]] = []

    def _spent(self) -> Decimal:
        return sum(
            (record.cost_usd for record in self.steps if record.status != "running"),
            Decimal(0),
        )

    async def transition_run(
        self,
        workspace_id: str,
        run_id: str,
        status: RunLifecycleStatus,
        *,
        error: dict[str, str] | None = None,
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
        self.cleared.append((conversation_id, workflow_id))

    async def create_triggered_run(
        self, workspace_id: str, flow_id: str, trigger_type: str, *, idempotency_key: str
    ) -> None:
        return None

    async def create_polled_run(
        self,
        workspace_id: str,
        flow_id: str,
        trigger_id: str,
        *,
        specs: Any,
        cursor: Any,
        seen_keys: Any,
        sample: Any,
    ) -> None:
        return None

    async def load_poll_trigger(self, workspace_id: str, trigger_id: str) -> None:
        return None

    async def poll_fire_runs(self, workspace_id: str, *, idempotency_prefix: str) -> list[Any]:
        return []

    async def record_poll_state(
        self,
        workspace_id: str,
        trigger_id: str,
        *,
        status: str,
        cursor: Any = None,
        seen_keys: Any = None,
        sample: Any = None,
        error: Any = None,
    ) -> None:
        return None

    async def create_error_run(
        self, workspace_id: str, flow_id: str, *, failed_run_id: str, idempotency_key: str
    ) -> None:
        return None


class PricedResolver:
    """Prices the fake model so a pipeline node's reported tokens cost real
    money on the ledger."""

    async def resolve_profile(
        self, workspace_id: str, name: str | None = None
    ) -> dict[str, Any] | None:
        return None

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


class RecordingAuditSink:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    async def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


def _manifest(name: str, kind: str = "action") -> NodeManifest:
    return NodeManifest.model_validate(
        {
            "name": name,
            "display_name": name,
            "description": "test node",
            "category": "test",
            "kind": kind,
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )


class AgentRootNode:
    manifest: ClassVar[NodeManifest] = _manifest("test.agent_root", kind="ai_root")

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        raise NotImplementedError("crew roots run through the harness")


class EmitUsageNode:
    """A pipeline action node: reports priced usage and emits one item — the
    child a pipeline-as-tool call runs."""

    manifest: ClassVar[NodeManifest] = _manifest("test.emit_usage")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ctx.report_usage(tokens_in=1000, tokens_out=500, provider="fake", model="fake-model")
        return {"main": [Item.model_validate({"json": {"result": "child-done"}})]}


class ProbeNode:
    """Captures the items it receives so a test can prove a crew-as-node's
    answer reached a downstream step."""

    received: ClassVar[dict[str, list[Item]]] = {}
    manifest: ClassVar[NodeManifest] = _manifest("test.probe")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ProbeNode.received[ctx.node_id] = ctx.input_items()
        return {"main": ctx.input_items()}


class ScriptedCrewRunner:
    """SegmentRunner double: plays back per-segment result dicts and records
    every `CrewSegmentInput` it saw."""

    def __init__(self, script: list[dict[str, Any]]) -> None:
        self.script = list(script)
        self.calls: list[dict[str, Any]] = []

    async def run_segment(
        self, segment: dict[str, Any], *, heartbeat: Callable[[], None]
    ) -> dict[str, Any]:
        heartbeat()
        self.calls.append(segment)
        return dict(self.script.pop(0))


def _crew_flow() -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "crew",
            "nodes": [{"id": "lead", "type": "test.agent_root", "position": (0.0, 0.0)}],
            "connections": [],
            "nodes_in_order": ["lead"],
        }
    )


def _usage_step(run: dict[str, Any], seq: int, cost: Decimal = STEP_COST) -> dict[str, Any]:
    return {
        "run_id": run["run_id"],
        "workspace_id": run["workspace_id"],
        "node_id": f"crew-usage:{seq}",
        "node_type": "crew.usage",
        "step_index": seq,
        "status": "succeeded",
        "tokens_in": 1000,
        "tokens_out": 500,
        "cost_usd": str(cost),
        "provider": "fake",
        "model": "fake-model",
    }


def _registry() -> PluginRegistry:
    registry = PluginRegistry()
    for impl in (AgentRootNode(), CrewNode(), EmitUsageNode(), ProbeNode()):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    return registry


def _ctx(
    flows: dict[tuple[str, int], FlowDefinition],
    runs: BudgetedRunStore,
    crew: Any,
    store: InMemoryObjectStore,
) -> RuntimeContext:
    return RuntimeContext(
        registry=_registry(),
        settings=EngineSettings(),
        object_store=store,
        flows=InMemoryFlowProvider(flows),
        runs=runs,
        crew=crew,
        models=PricedResolver(),
    )


@contextlib.asynccontextmanager
async def _both_workers(client: Client, ctx: RuntimeContext) -> AsyncIterator[None]:
    """A worker on each queue nesting touches: pipelines on tq-default, crews
    on tq-crew (§6.11)."""
    async with create_worker(client, ctx, TQ_DEFAULT), create_worker(client, ctx, TQ_CREW):
        yield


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


# -- P4.10b crew-as-node ----------------------------------------------------


def _pipeline_with_crew(*, probe: bool = False) -> FlowDefinition:
    nodes: list[dict[str, Any]] = [
        {
            "id": "c",
            "type": "tamtree.crew",
            "position": (0.0, 0.0),
            "params": {"crew_flow_id": "flow-crew"},
        }
    ]
    connections: list[dict[str, Any]] = []
    order = ["c"]
    if probe:
        nodes.append({"id": "p", "type": "test.probe", "position": (1.0, 0.0)})
        connections.append(
            {"from_node": "c", "from_port": "main", "to_node": "p", "to_port": "main"}
        )
        order.append("p")
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": nodes,
            "connections": connections,
            "nodes_in_order": order,
        }
    )


async def test_crew_as_node_rolls_up_cost_and_feeds_downstream(client: Client) -> None:
    ProbeNode.received.clear()
    runs = BudgetedRunStore()
    store = InMemoryObjectStore()
    runner = ScriptedCrewRunner(
        [
            {
                "kind": "final_answer",
                "turns_used": 2,
                "answer": "the region is eu-west",
                "steps": [_usage_step({"run_id": "run-cn", "workspace_id": "ws-1"}, 0)],
            }
        ]
    )
    ctx = _ctx(
        {("flow-pipe", 1): _pipeline_with_crew(probe=True), ("flow-crew", 1): _crew_flow()},
        runs,
        runner,
        store,
    )
    run = RunInput(run_id="run-cn", flow_id="flow-pipe", flow_version=1, workspace_id="ws-1")
    async with _both_workers(client, ctx):
        output = await client.execute_workflow(
            PipelineWorkflow.run, run, id="wf-run-cn", task_queue=TQ_DEFAULT
        )
    assert output.status == "succeeded"
    # The nested crew shared the parent run row: its usage step landed on the
    # parent ledger under the crew node's prefix.
    usage = next(record for record in runs.steps if record.node_id == "c.crew-usage:0")
    assert usage.cost_usd == STEP_COST
    # Cost rolled up into the run total.
    totals = await runs.usage_totals("ws-1", "run-cn")
    assert totals.total_cost_usd == STEP_COST
    # The crew's answer became the crew node's output and reached the probe.
    doc = await store.get_json(step_output_key("ws-1", "run-cn", "c"))
    assert doc == {"main": [{"json": {"answer": "the region is eu-west"}, "binary": None}]}
    assert [item.json_["answer"] for item in ProbeNode.received["p"]] == ["the region is eu-west"]
    # The child crew ran with a shared run id, a namespacing prefix, and a
    # synthetic thread — never a real conversation.
    seg = runner.calls[0]
    assert seg["run"]["run_id"] == "run-cn"
    assert seg["run"]["step_prefix"] == "c."
    assert seg["thread_id"] == "run-cn:c."


async def test_crew_as_node_budget_cancel_stops_the_pipeline(client: Client) -> None:
    runs = BudgetedRunStore(limit=Decimal("0.01"))  # the crew's first segment trips it
    store = InMemoryObjectStore()
    audit = RecordingAuditSink()
    runner = ScriptedCrewRunner(
        [
            {
                "kind": "turn_budget",
                "turns_used": 5,
                "steps": [_usage_step({"run_id": "run-cnb", "workspace_id": "ws-1"}, 0)],
            }
        ]
    )
    ctx = _ctx(
        {("flow-pipe", 1): _pipeline_with_crew(probe=True), ("flow-crew", 1): _crew_flow()},
        runs,
        runner,
        store,
    )
    ctx.registry.register_hook("audit_sink", audit)
    run = RunInput(run_id="run-cnb", flow_id="flow-pipe", flow_version=1, workspace_id="ws-1")
    async with _both_workers(client, ctx):
        output = await client.execute_workflow(
            PipelineWorkflow.run, run, id="wf-run-cnb", task_queue=TQ_DEFAULT
        )
    assert output.status == "cancelled"
    assert output.error == "budget_exceeded"
    # The downstream probe never ran — no output doc for "p".
    assert await store.get_json(step_output_key("ws-1", "run-cnb", "p")) is None
    assert runs.transitions[-1] == "cancelled"
    # SEC-H1: exactly one kill-switch audit entry, from the top-level run.
    trips = [entry for entry in audit.entries if entry.action == "budget.kill_switch"]
    assert len(trips) == 1
    assert trips[0].resource_id == "run-cnb"


# -- P4.10c pipeline-as-tool ------------------------------------------------


def _tool_pipeline() -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [{"id": "n", "type": "test.emit_usage", "position": (0.0, 0.0)}],
            "connections": [],
            "nodes_in_order": ["n"],
        }
    )


async def test_pipeline_as_tool_round_trip_and_rollup(client: Client) -> None:
    runs = BudgetedRunStore()
    store = InMemoryObjectStore()
    runner = ScriptedCrewRunner(
        [
            {
                "kind": "pipeline_call",
                "turns_used": 1,
                "pipeline_call": {"flow_id": "flow-tool", "input": {"x": 1}},
            },
            {"kind": "final_answer", "turns_used": 1, "answer": "used the pipeline"},
        ]
    )
    ctx = _ctx(
        {("flow-crew", 1): _crew_flow(), ("flow-tool", 1): _tool_pipeline()},
        runs,
        runner,
        store,
    )
    run = CrewRunInput(
        run_id="run-pt",
        flow_id="flow-crew",
        flow_version=1,
        workspace_id="ws-1",
        conversation_id="conv-pt",
    )
    async with _both_workers(client, ctx):
        output = await client.execute_workflow(
            CrewWorkflow.run, run, id="wf-run-pt", task_queue=TQ_CREW
        )
    assert output.status == "succeeded"
    # The child pipeline ran under the shared run with a per-call prefix
    # (ordinal = the crew's turn count at the call = 1).
    child_step = next(
        record
        for record in runs.steps
        if record.node_id == "pipe1.n" and record.status == "succeeded"
    )
    assert child_step.cost_usd == STEP_COST
    # Its cost rolled up onto the parent crew's ledger.
    assert (await runs.usage_totals("ws-1", "run-pt")).total_cost_usd == STEP_COST
    # The segment resumed with the child's "main" output.
    resume = runner.calls[1]["resume_value"]
    assert resume == {"output": [{"json": {"result": "child-done"}, "binary": None}]}


async def test_pipeline_as_tool_budget_cancel_propagates(client: Client) -> None:
    runs = BudgetedRunStore(limit=Decimal("0.01"))  # the child pipeline node trips it
    store = InMemoryObjectStore()
    audit = RecordingAuditSink()
    runner = ScriptedCrewRunner(
        [
            {
                "kind": "pipeline_call",
                "turns_used": 1,
                "pipeline_call": {"flow_id": "flow-tool", "input": None},
            },
            {"kind": "final_answer", "turns_used": 1, "answer": "unreachable"},
        ]
    )
    ctx = _ctx(
        {("flow-crew", 1): _crew_flow(), ("flow-tool", 1): _tool_pipeline()},
        runs,
        runner,
        store,
    )
    ctx.registry.register_hook("audit_sink", audit)
    run = CrewRunInput(
        run_id="run-ptb",
        flow_id="flow-crew",
        flow_version=1,
        workspace_id="ws-1",
        conversation_id="conv-ptb",
    )
    async with _both_workers(client, ctx):
        output = await client.execute_workflow(
            CrewWorkflow.run, run, id="wf-run-ptb", task_queue=TQ_CREW
        )
    assert output.status == "cancelled"
    assert output.error == "budget_exceeded"
    # The crew never reached the second (final-answer) segment.
    assert len(runner.calls) == 1
    assert runs.transitions[-1] == "cancelled"
    trips = [entry for entry in audit.entries if entry.action == "budget.kill_switch"]
    assert len(trips) == 1
