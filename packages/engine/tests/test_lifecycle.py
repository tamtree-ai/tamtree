"""P1.6 acceptance (engine side): the §6.2 state machine rejects illegal
jumps; the activities write run/step lifecycle and emit §17.4 events
through the RuntimeContext seams (worker = single status writer)."""

from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TERMINAL_STATUSES,
    EngineSettings,
    FinalizeRunInput,
    IllegalRunTransition,
    InMemoryObjectStore,
    NodeStepInput,
    PipelineActivities,
    RunInput,
    RuntimeContext,
    StepRecord,
    TriggeredRun,
    UsageTotals,
    validate_transition,
)
from tamtree_engine.lifecycle import RunLifecycleStatus
from tamtree_sdk import ExecutionContext, FlowDefinition, Item, NodeManifest, PluginRegistry
from tamtree_sdk.errors import RunError
from tamtree_sdk.events import RunEvent, TokenEvent
from tamtree_sdk.groups import GROUP_NODES
from temporalio.exceptions import ApplicationError, ApplicationErrorCategory
from temporalio.testing import ActivityEnvironment

from .poll_store_stubs import PollStoreStubs


class TestStateMachine:
    def test_happy_path_chain(self) -> None:
        assert validate_transition("queued", "running")
        assert validate_transition("running", "awaiting_human")
        assert validate_transition("awaiting_human", "running")
        assert validate_transition("running", "succeeded")

    @pytest.mark.parametrize(
        ("current", "new"),
        [
            ("queued", "succeeded"),
            ("queued", "failed"),
            ("queued", "awaiting_human"),
            ("awaiting_human", "succeeded"),
            ("awaiting_human", "failed"),
            ("succeeded", "running"),
            ("failed", "running"),
            ("cancelled", "running"),
            ("succeeded", "failed"),
        ],
    )
    def test_illegal_jumps_raise(
        self, current: RunLifecycleStatus, new: RunLifecycleStatus
    ) -> None:
        with pytest.raises(IllegalRunTransition):
            validate_transition(current, new)

    def test_same_status_is_idempotent_noop(self) -> None:
        assert validate_transition("running", "running") is False
        assert validate_transition("succeeded", "succeeded") is False

    def test_cancellable_from_every_non_terminal_status(self) -> None:
        for status in ("queued", "running", "awaiting_human"):
            assert validate_transition(status, "cancelled")

    def test_terminal_statuses(self) -> None:
        assert {"succeeded", "failed", "cancelled"} == TERMINAL_STATUSES


class FakeRunStore(PollStoreStubs):
    """Enforces the same state machine a real store must (§6.2)."""

    def __init__(self) -> None:
        self.status: RunLifecycleStatus = "queued"
        self.transitions: list[str] = []
        self.steps: list[StepRecord] = []
        #: What landed in `runs.error` on the last accepted transition — the
        #: poll-path half of the T3.1 "one truth, two surfaces" assertion.
        self.error: dict[str, str] | None = None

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
            self.error = error

    async def record_step(self, record: StepRecord) -> None:
        self.steps.append(record)

    async def budget_exceeded(self, workspace_id: str) -> bool:
        return False  # no budget configured in these tests

    async def usage_totals(self, workspace_id: str, run_id: str) -> UsageTotals:
        return UsageTotals()

    async def clear_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str
    ) -> None:
        return None  # lifecycle tests never route conversations

    async def create_triggered_run(
        self,
        workspace_id: str,
        flow_id: str,
        trigger_type: str,
        *,
        idempotency_key: str,
        trigger_id: str | None = None,
    ) -> TriggeredRun | None:
        return None  # lifecycle tests never fire schedules

    async def create_error_run(
        self, workspace_id: str, flow_id: str, *, failed_run_id: str, idempotency_key: str
    ) -> TriggeredRun | None:
        return None  # lifecycle tests never dispatch error workflows


class FakeEventPublisher:
    """Stamps the per-run monotonic seq like the Redis implementation."""

    def __init__(self) -> None:
        self.events: list[Any] = []
        self.closed: list[str] = []
        self._seq = 0

    async def publish(self, event: RunEvent, *, workspace_id: str = "ws") -> str:
        self._seq += 1
        self.events.append(event.model_copy(update={"seq": self._seq}))
        return f"0-{self._seq}"

    async def publish_token(self, event: TokenEvent) -> None:  # pragma: no cover
        raise AssertionError("no token deltas at P1.6")

    async def close_run(self, run_id: str) -> None:
        self.closed.append(run_id)


def _manifest(**overrides: Any) -> NodeManifest:
    base: dict[str, Any] = {
        "display_name": "Test",
        "description": "test node",
        "category": "test",
        "kind": "action",
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [],
    }
    return NodeManifest.model_validate(base | overrides)


class EmitNode:
    manifest: ClassVar[NodeManifest] = _manifest(name="test.emit", kind="trigger", inputs=[])

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item.model_validate({"json": {"ok": True}})]}


class BoomNode:
    manifest: ClassVar[NodeManifest] = _manifest(name="test.boom")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        raise RuntimeError("boom")


class FanOutNode:
    """Three items out of one trigger — the shape the loop ramp is about."""

    manifest: ClassVar[NodeManifest] = _manifest(name="test.fanout", kind="trigger", inputs=[])

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item.model_validate({"json": {"n": n}}) for n in range(3)]}


class StaticFlowProvider:
    def __init__(self, definition: FlowDefinition) -> None:
        self._definition = definition

    async def load(self, workspace_id: str, flow_id: str, flow_version: int) -> FlowDefinition:
        return self._definition

    async def resolve_published(self, workspace_id: str, flow_id: str) -> Any | None:
        return None  # no nesting in these tests


FLOW = FlowDefinition.model_validate(
    {
        "flow_type": "pipeline",
        "nodes": [
            {"id": "emit", "type": "test.emit", "position": (0.0, 0.0)},
            {"id": "boom", "type": "test.boom", "position": (0.0, 0.0)},
        ],
        "connections": [{"from_node": "emit", "to_node": "boom"}],
        "nodes_in_order": ["emit", "boom"],
    }
)

#: The same two-step shape, but the trigger fans out — so `boom` fails holding
#: three items rather than one (the loop-ramp hint below).
FANOUT_FLOW = FlowDefinition.model_validate(
    {
        "flow_type": "pipeline",
        "nodes": [
            {"id": "fanout", "type": "test.fanout", "position": (0.0, 0.0)},
            {"id": "boom", "type": "test.boom", "position": (0.0, 0.0)},
        ],
        "connections": [{"from_node": "fanout", "to_node": "boom"}],
        "nodes_in_order": ["fanout", "boom"],
    }
)

RUN = RunInput(run_id="run-1", flow_id="flow-1", flow_version=1, workspace_id="ws-1")


def _wired_activities(
    definition: FlowDefinition = FLOW,
) -> tuple[PipelineActivities, FakeRunStore, FakeEventPublisher]:
    registry = PluginRegistry()
    for impl in (EmitNode(), BoomNode(), FanOutNode()):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    runs = FakeRunStore()
    events = FakeEventPublisher()
    ctx = RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        flows=StaticFlowProvider(definition),
        runs=runs,
        events=events,
    )
    return PipelineActivities(ctx), runs, events


async def test_activities_write_lifecycle_and_emit_events() -> None:
    activities, runs, events = _wired_activities()
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)
    assert runs.transitions == ["running"]
    await env.run(activities.load_execution_plan, RUN)  # retry -> idempotent no-op
    assert runs.transitions == ["running"]

    await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="emit"))
    output = await env.run(activities.finalize_run, FinalizeRunInput(run=RUN, status="succeeded"))
    assert output.status == "succeeded"
    assert runs.transitions == ["running", "succeeded"]
    assert runs.status == "succeeded"

    assert [(record.node_id, record.status) for record in runs.steps] == [
        ("emit", "running"),
        ("emit", "succeeded"),
    ]
    succeeded = runs.steps[-1]
    assert succeeded.output_ref == "ws/ws-1/runs/run-1/steps/emit/output.json"
    assert succeeded.step_index == 0
    assert succeeded.duration_ms is not None

    assert [event.event for event in events.events] == [
        "step_start",
        "step_complete",
        "run_complete",
    ]
    assert [event.seq for event in events.events] == [1, 2, 3]  # monotonic per run
    assert events.closed == ["run-1"]  # post-terminal TTL started


async def test_failing_node_records_failed_step_and_run() -> None:
    activities, runs, events = _wired_activities()
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)
    await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="emit"))
    # A node raising is a handled domain event, so `run_node` re-raises it as a
    # BENIGN ApplicationError (`c5ebbee`) — Temporal logs it at DEBUG instead of
    # flooding the worker log. The wrap preserves what the rest of the system
    # reads: `type` is the original exception's name and `message` its text.
    with pytest.raises(ApplicationError) as raised:
        await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="boom"))
    assert raised.value.type == "RuntimeError"
    assert raised.value.message == "boom"
    assert raised.value.category is ApplicationErrorCategory.BENIGN
    await env.run(
        activities.finalize_run,
        FinalizeRunInput(
            run=RUN,
            status="failed",
            failed_node_id="boom",
            error=RunError.of("workflow.invalid_definition", "boom"),
        ),
    )

    assert runs.transitions == ["running", "failed"]
    boom_steps = [record for record in runs.steps if record.node_id == "boom"]
    assert [record.status for record in boom_steps] == ["running", "failed"]
    assert boom_steps[-1].error == {
        "code": "RuntimeError",
        "message": "boom",
        # T3.2: how much went down with the step, for the run detail's hint.
        "input_items": "1",
    }

    assert events.events[-1].event == "run_failed"
    assert events.events[-1].message == "boom"
    step_completes = [event for event in events.events if event.event == "step_complete"]
    assert [event.status for event in step_completes] == ["succeeded", "failed"]
    assert events.closed == ["run-1"]


async def test_failed_step_records_how_many_items_went_down_with_it() -> None:
    """The loop ramp's evidence. A step runs once per input item and fails as a
    whole, so a failure three items in loses all three — the run detail turns
    this number into the nudge toward a Loop, and it exists nowhere else (the
    run row records *which* node failed, never how much it was carrying)."""
    activities, runs, _ = _wired_activities(FANOUT_FLOW)
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)
    await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="fanout"))
    with pytest.raises(ApplicationError):
        await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="boom"))

    failed = [record for record in runs.steps if record.status == "failed"][-1]
    assert failed.error is not None
    assert failed.error["input_items"] == "3"


async def test_run_failed_event_carries_the_same_record_as_the_run_row() -> None:
    """T3.1: a client on the stream and a client polling the run must reach the
    same conclusion about whose fault it was — so the event carries the whole
    classified record, not a paraphrase of it."""
    activities, runs, events = _wired_activities()
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)  # queued -> running
    error = RunError.sanitized("platform.schema_drift", node_id="lookup", attempt=1)
    await env.run(
        activities.finalize_run,
        FinalizeRunInput(run=RUN, status="failed", failed_node_id="lookup", error=error),
    )

    failed = events.events[-1]
    assert failed.event == "run_failed"
    assert failed.error_code == "platform.schema_drift"
    assert failed.category == "platform"
    assert failed.ref == error.ref
    assert failed.node_id == "lookup"
    # ...and the run row it was written beside says the same thing.
    assert runs.error is not None
    assert runs.error["code"] == failed.error_code
    assert runs.error["ref"] == failed.ref
    assert runs.error["category"] == failed.category


async def test_run_failed_event_leaks_no_internals_for_a_platform_fault() -> None:
    """G4: the SSE payload is tenant-reachable, so the sanitized sentence is the
    only thing that may ride it — never the SQL that actually broke."""
    activities, _runs, events = _wired_activities()
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)  # queued -> running
    await env.run(
        activities.finalize_run,
        FinalizeRunInput(
            run=RUN,
            status="failed",
            error=RunError.sanitized("platform.schema_drift"),
        ),
    )

    wire = events.events[-1].model_dump_json()
    assert "allow_autonomous" not in wire
    assert "UndefinedColumn" not in wire
    assert "Traceback" not in wire
    assert "not caused by your workflow configuration" in events.events[-1].message.lower()
