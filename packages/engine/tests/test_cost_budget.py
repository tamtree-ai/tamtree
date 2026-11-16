"""P4.9 cost capture + budget kill-switch (engine side).

Activity level: `report_usage` records price against the resolver's price
book and land on the step write; `finalize_run` emits the rolled-up total.
Workflow level (time-skipping): a tripped budget cancels the pipeline at the
next step boundary and a crew at the segment boundary — no further step or
segment activity is dispatched.
"""

from collections.abc import AsyncIterator, Awaitable, Callable
from decimal import Decimal
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    CrewRunInput,
    CrewWorkflow,
    EngineSettings,
    FinalizeRunInput,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    NodeStepInput,
    PipelineActivities,
    PipelineWorkflow,
    RunInput,
    RuntimeContext,
    StepRecord,
    TriggeredRun,
    UsageTotals,
)
from tamtree_engine.lifecycle import RunLifecycleStatus, validate_transition
from tamtree_engine.temporal import create_worker
from tamtree_kernel import AuditEntry, FlowDefinition, PluginRegistry
from tamtree_kernel.events import RunEvent, TokenEvent
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import ActivityEnvironment, WorkflowEnvironment

from .poll_store_stubs import PollStoreStubs

# -- fakes ---------------------------------------------------------------


class BudgetedRunStore(PollStoreStubs):
    """RunStore double: sums recorded step cost and trips `budget_exceeded`
    at `limit` (None = no budget), like the Postgres ledger check."""

    def __init__(self, limit: Decimal | None = None) -> None:
        self.limit = limit
        self.status: RunLifecycleStatus = "queued"
        self.transitions: list[RunLifecycleStatus] = []
        self.steps: list[StepRecord] = []

    def _spent(self) -> Decimal:
        # Terminal step writes only — mirrors the ledger's one row per step.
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
        terminal = [record for record in self.steps if record.status != "running"]
        return UsageTotals(
            tokens_in=sum(record.tokens_in for record in terminal),
            tokens_out=sum(record.tokens_out for record in terminal),
            total_cost_usd=self._spent(),
        )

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
    ) -> TriggeredRun | None:
        return None

    async def create_error_run(
        self, workspace_id: str, flow_id: str, *, failed_run_id: str, idempotency_key: str
    ) -> TriggeredRun | None:
        return None


class PricedResolver:
    """$0.003/1k in, $0.015/1k out — 1000 in + 500 out = $0.0105 per step."""

    async def resolve_profile(
        self, workspace_id: str, name: str | None = None
    ) -> dict[str, Any] | None:
        return None  # nodes here never resolve a profile

    async def resolve_builtin(self, workspace_id: str, builtin: str) -> dict[str, Any] | None:
        return await self.resolve_profile(workspace_id, None)

    async def resolve_route(
        self,
        workspace_id: str,
        *,
        tier: str | None = None,
        profile_name: str | None = None,
    ) -> list[dict[str, Any]]:
        return []  # nodes here never resolve a profile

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


class CollectingPublisher:
    def __init__(self) -> None:
        self.events: list[Any] = []
        self._seq = 0

    async def publish(self, event: RunEvent, *, workspace_id: str = "ws") -> str:
        self._seq += 1
        self.events.append(event.model_copy(update={"seq": self._seq}))
        return f"0-{self._seq}"

    async def publish_token(self, event: TokenEvent) -> None:
        return None

    async def close_run(self, run_id: str) -> None:
        return None


def _manifest(name: str) -> NodeManifest:
    return NodeManifest.model_validate(
        {
            "name": name,
            "display_name": "Test",
            "description": "test node",
            "category": "test",
            "kind": "trigger",
            "inputs": [],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )


class UsageNode:
    """Reports 1000 in / 500 out tokens against the priced fake model."""

    manifest: ClassVar[NodeManifest] = _manifest("test.usage")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ctx.report_usage(tokens_in=1000, tokens_out=500, provider="fake", model="fake-model")
        return {"main": [Item.model_validate({"json": {"ok": True}})]}


PIPELINE = FlowDefinition.model_validate(
    {
        "flow_type": "pipeline",
        "nodes": [
            {"id": "a", "type": "test.usage", "position": (0.0, 0.0)},
            {"id": "b", "type": "test.usage", "position": (0.0, 0.0)},
        ],
        "connections": [],
        "nodes_in_order": ["a", "b"],
    }
)

RUN = RunInput(run_id="run-cost-1", flow_id="flow-1", flow_version=1, workspace_id="ws-1")

STEP_COST = Decimal("0.010500")


def _wired(
    limit: Decimal | None = None,
) -> tuple[PipelineActivities, RuntimeContext, BudgetedRunStore, CollectingPublisher]:
    registry = PluginRegistry()
    node = UsageNode()
    registry.register(GROUP_NODES, node.manifest.name, node, plugin="test-plugin")
    runs = BudgetedRunStore(limit)
    events = CollectingPublisher()
    ctx = RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        flows=InMemoryFlowProvider({("flow-1", 1): PIPELINE}),
        runs=runs,
        events=events,
        models=PricedResolver(),
    )
    return PipelineActivities(ctx), ctx, runs, events


# -- activity level -------------------------------------------------------


async def test_reported_usage_is_priced_onto_the_step_write() -> None:
    activities, _, runs, events = _wired()
    env = ActivityEnvironment()

    result = await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="a"))
    assert result.tokens == 1500
    assert result.cost_usd == pytest.approx(float(STEP_COST))
    assert result.budget_exceeded is False

    succeeded = runs.steps[-1]
    assert (succeeded.tokens_in, succeeded.tokens_out) == (1000, 500)
    assert succeeded.cost_usd == STEP_COST
    assert (succeeded.provider, succeeded.model) == ("fake", "fake-model")

    complete = [event for event in events.events if event.event == "step_complete"][-1]
    assert (complete.tokens_in, complete.tokens_out) == (1000, 500)
    assert complete.cost_usd == pytest.approx(float(STEP_COST))


async def test_finalize_run_emits_the_rolled_up_total() -> None:
    activities, _, _, events = _wired()
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)  # queued -> running
    await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="a"))
    await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="b"))
    await env.run(activities.finalize_run, FinalizeRunInput(run=RUN, status="succeeded"))

    complete = [event for event in events.events if event.event == "run_complete"][-1]
    assert complete.total_cost_usd == pytest.approx(float(STEP_COST * 2))


async def test_step_over_budget_sets_the_kill_switch_flag() -> None:
    activities, _, _, _ = _wired(limit=Decimal("0.01"))  # < one step's cost
    env = ActivityEnvironment()

    result = await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="a"))
    assert result.budget_exceeded is True


# -- workflow level (time-skipping) ----------------------------------------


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


async def test_pipeline_cancels_at_the_next_step_boundary(client: Client) -> None:
    _, ctx, runs, _ = _wired(limit=Decimal("0.01"))  # first step trips it
    audit = RecordingAuditSink()
    ctx.registry.register_hook("audit_sink", audit)
    async with create_worker(client, ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run,
            RUN,
            id=f"wf-{RUN.run_id}",
            task_queue=TQ_DEFAULT,
        )
    assert output.status == "cancelled"
    assert output.error == "budget_exceeded"
    # Node "b" never ran: only node "a" has step writes.
    assert {record.node_id for record in runs.steps} == {"a"}
    assert runs.transitions[-1] == "cancelled"
    # SEC-H1: the kill-switch trip landed in the audit trail.
    trips = [entry for entry in audit.entries if entry.action == "budget.kill_switch"]
    assert len(trips) == 1
    assert (trips[0].workspace_id, trips[0].resource_id) == (RUN.workspace_id, RUN.run_id)


async def test_pipeline_under_budget_runs_to_completion(client: Client) -> None:
    _, ctx, runs, _ = _wired(limit=Decimal("1.00"))
    run = RUN.model_copy(update={"run_id": "run-cost-2"})
    async with create_worker(client, ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run,
            run,
            id=f"wf-{run.run_id}",
            task_queue=TQ_DEFAULT,
        )
    assert output.status == "succeeded"
    assert {record.node_id for record in runs.steps} == {"a", "b"}


# -- crew segment boundary --------------------------------------------------


class AgentRootNode:
    manifest: ClassVar[NodeManifest] = NodeManifest.model_validate(
        {
            "name": "test.agent_root",
            "display_name": "Agent",
            "description": "crew root",
            "category": "AI",
            "kind": "ai_root",
            "inputs": [],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        raise NotImplementedError("crew roots run through the harness")


CREW_FLOW = FlowDefinition.model_validate(
    {
        "flow_type": "crew",
        "nodes": [{"id": "lead", "type": "test.agent_root", "position": (0.0, 0.0)}],
        "connections": [],
        "nodes_in_order": ["lead"],
    }
)


class UsageSegmentRunner:
    """SegmentRunner double: each segment records a priced usage step (as the
    harness does) and asks for another segment (turn_budget)."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def run_segment(
        self,
        segment: dict[str, Any],
        *,
        heartbeat: Callable[..., None],
        reserve: Callable[[float], Awaitable[bool]] | None = None,
    ) -> dict[str, Any]:
        heartbeat()
        self.calls.append(segment)
        seq = segment["segment_seq"]
        run = segment["run"]
        return {
            "kind": "turn_budget",
            "turns_used": 5,
            "steps": [
                {
                    "run_id": run["run_id"],
                    "workspace_id": run["workspace_id"],
                    "node_id": f"crew-usage:{seq}",
                    "node_type": "crew.usage",
                    "step_index": seq,
                    "status": "succeeded",
                    "tokens_in": 1000,
                    "tokens_out": 500,
                    "cost_usd": str(STEP_COST),
                    "provider": "fake",
                    "model": "fake-model",
                }
            ],
        }

    async def extract_memory(self, payload: dict[str, Any]) -> None:
        return None

    async def erase_threads(self, workspace_id: str, conversation_ids: list[str]) -> None:
        return None


CREW_RUN = CrewRunInput(
    run_id="run-crew-cost",
    flow_id="flow-crew",
    flow_version=1,
    workspace_id="ws-1",
    conversation_id="conv-cost",
)


async def test_crew_cancels_at_the_segment_boundary(client: Client) -> None:
    registry = PluginRegistry()
    root = AgentRootNode()
    registry.register(GROUP_NODES, root.manifest.name, root, plugin="test-plugin")
    runs = BudgetedRunStore(limit=Decimal("0.01"))  # first segment trips it
    runner = UsageSegmentRunner()
    ctx = RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        flows=InMemoryFlowProvider({("flow-crew", 1): CREW_FLOW}),
        runs=runs,
        crew=runner,
    )
    async with create_worker(client, ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            CrewWorkflow.run,
            CREW_RUN,
            id=f"wf-{CREW_RUN.run_id}",
            task_queue=TQ_DEFAULT,
        )
    assert output.status == "cancelled"
    assert output.error == "budget_exceeded"
    assert len(runner.calls) == 1  # no second segment after the trip
    assert runner.calls[0]["segment_seq"] == 0
    assert runs.transitions[-1] == "cancelled"
    # The segment's usage step landed before the cancel.
    assert [record.node_id for record in runs.steps] == ["crew-usage:0"]
