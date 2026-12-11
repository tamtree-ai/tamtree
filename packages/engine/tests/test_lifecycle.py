"""Acceptance (engine side): the state machine rejects illegal
jumps; the activities write run/step lifecycle and emit events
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
from tamtree_engine.models import ResumeFromApprovalInput
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_kernel.errors import RunError
from tamtree_kernel.events import RunEvent, TokenEvent
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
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

    def test_a_parked_run_can_fail_without_resuming_first(self) -> None:
        """Resuming can break before the run is back to `running`; the failure
        must still be recordable, or the row stays parked forever."""
        assert validate_transition("awaiting_human", "failed")

    def test_cancellable_from_every_non_terminal_status(self) -> None:
        for status in ("queued", "running", "awaiting_human"):
            assert validate_transition(status, "cancelled")

    def test_terminal_statuses(self) -> None:
        assert {"succeeded", "failed", "cancelled"} == TERMINAL_STATUSES


class FakeRunStore(PollStoreStubs):
    """Enforces the same state machine a real store must."""

    def __init__(self) -> None:
        self.status: RunLifecycleStatus = "queued"
        self.transitions: list[str] = []
        self.steps: list[StepRecord] = []
        #: What landed in `runs.error` on the last accepted transition — the
        #: poll-path half of the "one truth, two surfaces" assertion.
        self.error: dict[str, str] | None = None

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
        raise AssertionError("no token deltas")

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


class TalkativeNode:
    """A node that reports captured output, the way Code and App do (F)."""

    manifest: ClassVar[NodeManifest] = _manifest(name="test.talkative", kind="trigger", inputs=[])

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ctx.report_logs(["fetched 3 rows", "done"])
        ctx.report_findings([{"level": "warning", "message": "slow"}])
        return {"main": [Item.model_validate({"json": {"ok": True}})]}


class TalkativeBoomNode:
    """Prints, then raises — the case a success-only drain cannot record."""

    manifest: ClassVar[NodeManifest] = _manifest(name="test.talkative_boom")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ctx.report_logs(["got here"])
        ctx.report_findings(
            [{"level": "info", "message": "i"}, {"level": "error", "message": "bad input"}]
        )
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

#: (F): a step that prints and succeeds, then one that prints and raises.
TALKATIVE_FLOW = FlowDefinition.model_validate(
    {
        "flow_type": "pipeline",
        "nodes": [
            {"id": "chatty", "type": "test.talkative", "position": (0.0, 0.0)},
            {"id": "loud-boom", "type": "test.talkative_boom", "position": (0.0, 0.0)},
        ],
        "connections": [{"from_node": "chatty", "to_node": "loud-boom"}],
        "nodes_in_order": ["chatty", "loud-boom"],
    }
)

RUN = RunInput(run_id="run-1", flow_id="flow-1", flow_version=1, workspace_id="ws-1")


def _wired_activities(
    definition: FlowDefinition = FLOW,
) -> tuple[PipelineActivities, FakeRunStore, FakeEventPublisher]:
    registry = PluginRegistry()
    for impl in (EmitNode(), BoomNode(), FanOutNode(), TalkativeNode(), TalkativeBoomNode()):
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


async def test_a_resume_that_breaks_before_running_still_fails_the_run() -> None:
    """A draft run parked on an approval gate whose definition snapshot is gone
    (the object store was wiped while it waited): `resume_from_approval` fails
    before it puts the run back to `running`, and `finalize_run` must still be
    able to record `failed` rather than leave the row `awaiting_human` with no
    workflow behind it."""
    activities, runs, events = _wired_activities()
    env = ActivityEnvironment()
    draft = RUN.model_copy(update={"flow_version": 0})
    runs.status = "awaiting_human"

    with pytest.raises(ApplicationError, match="no definition snapshot"):
        await env.run(
            activities.resume_from_approval,
            ResumeFromApprovalInput(run=draft, node_id="gate", decision="reject", timed_out=True),
        )
    assert runs.transitions == []  # still parked: it never got back to `running`

    await env.run(
        activities.finalize_run,
        FinalizeRunInput(
            run=draft, status="failed", error=RunError.sanitized("platform.unexpected")
        ),
    )
    assert runs.transitions == ["failed"]
    assert events.events[-1].event == "run_failed"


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
        # How much went down with the step, for the run detail's hint.
        "input_items": "1",
    }

    assert events.events[-1].event == "run_failed"
    assert events.events[-1].message == "boom"
    step_completes = [event for event in events.events if event.event == "step_complete"]
    assert [event.status for event in step_completes] == ["succeeded", "failed"]
    assert events.closed == ["run-1"]


async def test_a_steps_captured_output_reaches_its_row() -> None:
    """(F): `report_logs` → `run_steps.logs`.

    Before this, a node's capture went to `ctx.logger` and no further, so the
    only reader was an operator with access to the worker's log — never the
    tenant who wrote the code that printed it.
    """
    activities, runs, _ = _wired_activities(TALKATIVE_FLOW)
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)
    await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="chatty"))

    chatty = [record for record in runs.steps if record.node_id == "chatty"]
    assert chatty[-1].logs == ["fetched 3 rows", "done"]
    # 2.8.0: findings ride the same drain, on success too.
    assert chatty[-1].findings == [{"level": "warning", "message": "slow"}]
    assert chatty[0].findings is None
    # And the opening `running` upsert says nothing, so it cannot blank the
    # terminal write on a store that ordered them differently.
    assert chatty[0].logs is None


async def test_a_failed_step_keeps_what_it_printed_first() -> None:
    """The half a success-only drain cannot record. "What did it print before it
    broke" is the question a failed step is asked."""
    activities, runs, _ = _wired_activities(TALKATIVE_FLOW)
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)
    await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="chatty"))
    with pytest.raises(ApplicationError):
        await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="loud-boom"))

    failed = [record for record in runs.steps if record.status == "failed"][-1]
    assert failed.node_id == "loud-boom"
    assert failed.logs == ["got here"]
    # Capped on the way: errors first.
    assert failed.findings == [
        {"level": "error", "message": "bad input"},
        {"level": "info", "message": "i"},
    ]


async def test_a_node_that_never_reports_leaves_its_row_saying_never_captured() -> None:
    """`None`, not `[]`. A Set node has no stdout to have had, and a run view
    that showed it "no output" would be making a claim about a step that could
    not have printed."""
    activities, runs, _ = _wired_activities()
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)
    await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="emit"))

    assert all(record.logs is None for record in runs.steps)
    assert all(record.findings is None for record in runs.steps)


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
    """A client on the stream and a client polling the run must reach the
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


async def test_run_failed_event_names_the_parameter_the_record_blames() -> None:
    """The editor's banner offers to open the failing parameter, and it can only
    do that if the stream says which one — the same `field` the run row has."""
    activities, runs, events = _wired_activities()
    env = ActivityEnvironment()

    await env.run(activities.load_execution_plan, RUN)
    error = RunError.of(
        "workflow.invalid_expression", "bad expression", node_id="lookup", field="url"
    )
    await env.run(
        activities.finalize_run,
        FinalizeRunInput(run=RUN, status="failed", failed_node_id="lookup", error=error),
    )

    failed = events.events[-1]
    assert failed.event == "run_failed"
    assert failed.field == "url"
    assert runs.error is not None
    assert runs.error["field"] == failed.field


async def test_run_failed_event_leaks_no_internals_for_a_platform_fault() -> None:
    """The SSE payload is tenant-reachable, so the sanitized sentence is the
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


class TestStepShapeOnTheWire:
    """What a step record and its `step_complete` say about the run's
    shape — the identity a live tree closes rows by, and the item counts that
    make `items in → out` readable down a run without opening a step."""

    async def test_a_succeeded_step_records_what_it_received_and_emitted(self) -> None:
        activities, runs, events = _wired_activities(FANOUT_FLOW)
        env = ActivityEnvironment()
        await env.run(activities.load_execution_plan, RUN)
        await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="fanout"))

        running, done = runs.steps
        # The trigger receives nothing: a measured zero, because the inputs were
        # loaded and found empty — not the `None` of a count nobody took.
        assert (running.status, running.items_in) == ("running", 0)
        assert (done.items_in, done.items_out) == (0, 3)
        assert done.ports == {"main": 3}
        # The first item's fields, for the row's "what came out" line.
        assert running.output_preview is None
        assert done.output_preview == {"n": 0}

        complete = events.events[-1]
        assert complete.event == "step_complete"
        assert (complete.items_in, complete.items_out) == (0, 3)
        assert complete.ports == {"main": 3}

    async def test_a_failed_step_reports_the_items_that_went_down_with_it(self) -> None:
        """`3 → 0` on the failing row is the reading that locates the break, so
        a failure's output count is a measured zero rather than an unknown."""
        activities, runs, events = _wired_activities(FANOUT_FLOW)
        env = ActivityEnvironment()
        await env.run(activities.load_execution_plan, RUN)
        await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="fanout"))
        with pytest.raises(ApplicationError):
            await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="boom"))

        failed = runs.steps[-1]
        assert (failed.status, failed.items_in, failed.items_out) == ("failed", 3, 0)
        assert failed.ports == {}

        complete = events.events[-1]
        assert (complete.status, complete.items_in, complete.items_out) == ("failed", 3, 0)

    async def test_both_step_events_carry_the_qualified_path(self) -> None:
        """A nested child shares its parent's run and prefixes its rows, so
        `step_id` alone cannot say *which* `boom` this is. `step_path` matches
        the `run_steps.node_id` written beside it, and that is what a live tree
        opens and closes rows by."""
        activities, runs, events = _wired_activities()
        env = ActivityEnvironment()
        nested = RUN.model_copy(update={"step_prefix": "enrich."})
        await env.run(activities.load_execution_plan, nested)
        await env.run(activities.run_node, NodeStepInput(run=nested, node_id="emit"))

        start, complete = events.events
        assert (start.step_id, start.step_path) == ("emit", "enrich.emit")
        assert (complete.step_id, complete.step_path) == ("emit", "enrich.emit")
        assert complete.node_id == "emit"
        assert [record.node_id for record in runs.steps] == ["enrich.emit", "enrich.emit"]

    async def test_a_top_level_step_path_is_just_its_node_id(self) -> None:
        """Nesting is the only thing that makes the two differ, so the common
        case stays readable and a consumer falling back to `step_id` is right."""
        activities, _runs, events = _wired_activities()
        env = ActivityEnvironment()
        await env.run(activities.load_execution_plan, RUN)
        await env.run(activities.run_node, NodeStepInput(run=RUN, node_id="emit"))

        assert all(event.step_path == "emit" for event in events.events)
