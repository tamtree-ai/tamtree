"""§6.3 `PipelineWorkflow` — the normative pseudocode, implemented exactly.

Workflow code is deterministic: it walks the stored order, branches only on
`StepResult` fields, sleeps durable timers for Wait nodes, and delegates
every side effect to the §6.5 activities. Crew-as-node runs as a child
workflow from P4.9; until then it fails the run explicitly.
"""

import contextlib
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError, WorkflowAlreadyStartedError

with workflow.unsafe.imports_passed_through():
    from tamtree_engine.activities.crew import CrewActivities
    from tamtree_engine.activities.pipeline import PipelineActivities
    from tamtree_engine.models import (
        CrewRunInput,
        CrewSegmentInput,
        FinalizeConversationInput,
        FinalizeRunInput,
        HumanMessage,
        NodeStepInput,
        PersistErrorOutputInput,
        PlanNode,
        RunInput,
        RunOutput,
        ScheduleFireInput,
        SegmentResult,
        StepResult,
    )

__all__ = ["CrewWorkflow", "PipelineWorkflow", "ScheduleFireWorkflow"]

_CONTINUE_AS_NEW_TURNS = 40  # §6.4: Continue-As-New threshold (fixed)

_HOUSEKEEPING_TIMEOUT = timedelta(seconds=30)
_HOUSEKEEPING_RETRY = RetryPolicy(maximum_attempts=5)


def _retry_policy_for(node: PlanNode) -> RetryPolicy:
    """§6.6: `retry_on_fail` maps to the activity RetryPolicy — up to
    `max_retries` (≤ 5) retries, exponential backoff base 2 s."""
    if not node.retry_on_fail:
        return RetryPolicy(maximum_attempts=1)
    return RetryPolicy(
        initial_interval=timedelta(seconds=2),
        backoff_coefficient=2.0,
        maximum_attempts=node.max_retries + 1,
    )


def _error_code(error: ActivityError) -> str:
    """Surface the §6.7 EXPR_ERROR code; other causes keep their type name."""
    cause = error.cause
    if isinstance(cause, ApplicationError) and cause.type:
        return "EXPR_ERROR" if cause.type == "ExpressionError" else cause.type
    return "NODE_ERROR"


def _error_message(error: ActivityError) -> str:
    cause = error.cause
    return str(cause.message) if isinstance(cause, ApplicationError) else str(cause or error)


@workflow.defn
class ScheduleFireWorkflow:
    """One Temporal-Schedule fire (P3.3): create the run row (§6.2 "created
    by the schedule"), then start the `PipelineWorkflow` child on the flow's
    queue and complete — ABANDON keeps the child running, so the Schedule's
    skip overlap policy meters *fires*, never long pipelines."""

    @workflow.run
    async def run(self, inp: ScheduleFireInput) -> str | None:
        start = await workflow.execute_activity_method(
            PipelineActivities.create_scheduled_run,
            inp,
            start_to_close_timeout=_HOUSEKEEPING_TIMEOUT,
            retry_policy=_HOUSEKEEPING_RETRY,
        )
        if start is None:  # deactivated/unpublished between fire and run
            return None
        # A replayed fire may find its run already started — idempotent.
        with contextlib.suppress(WorkflowAlreadyStartedError):
            await workflow.start_child_workflow(
                PipelineWorkflow.run,
                RunInput(
                    run_id=start.run_id,
                    flow_id=inp.flow_id,
                    flow_version=start.flow_version,
                    workspace_id=inp.workspace_id,
                ),
                id=f"run-{start.run_id}",
                task_queue=start.task_queue,
                parent_close_policy=workflow.ParentClosePolicy.ABANDON,
            )
        return start.run_id


@workflow.defn
class PipelineWorkflow:
    @workflow.run
    async def run(self, inp: RunInput) -> RunOutput:
        plan = await workflow.execute_activity_method(
            PipelineActivities.load_execution_plan,
            inp,
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )
        # Pinned upstream outputs arrive pre-completed (P3.4): their docs are
        # already persisted, so downstream nodes read them like any other.
        results: dict[str, StepResult] = {result.step_id: result for result in plan.precompleted}
        for node in plan.nodes:  # explicit, stored order — deterministic (§6.3)
            if not plan.should_run(node.id, results):
                continue  # branch pruning from If/Switch port routing
            if node.role == "wait":
                if node.wait_seconds > 0:
                    await workflow.sleep(node.wait_seconds)  # durable timer (§6.6)
                # Wait passes items through; downstream input loading resolves
                # its edges transitively (activities), so it "emits" on main.
                results[node.id] = StepResult(
                    step_id=node.id, status="succeeded", emitted_ports=["main"]
                )
                continue
            if node.role == "crew":  # crew-as-node child workflow lands P4.9
                raise ApplicationError(
                    "crew-as-node is not implemented until P4.9", non_retryable=True
                )
            step_activity = (
                PipelineActivities.run_agent_step
                if node.role == "agent"
                else PipelineActivities.run_node
            )
            try:
                results[node.id] = await workflow.execute_activity_method(
                    step_activity,
                    NodeStepInput(run=inp, node_id=node.id),
                    start_to_close_timeout=timedelta(seconds=node.timeout_s or 120),
                    heartbeat_timeout=timedelta(seconds=30),
                    retry_policy=_retry_policy_for(node),
                )
            except ActivityError as error:
                if node.on_error == "stop":
                    await workflow.execute_activity_method(
                        PipelineActivities.finalize_run,
                        FinalizeRunInput(
                            run=inp,
                            status="failed",
                            failed_node_id=node.id,
                            error=_error_message(error),
                        ),
                        start_to_close_timeout=_HOUSEKEEPING_TIMEOUT,
                        retry_policy=_HOUSEKEEPING_RETRY,
                    )
                    raise
                # continue -> error item on "main"; error_output -> "error" port
                results[node.id] = await workflow.execute_activity_method(
                    PipelineActivities.persist_error_output,
                    PersistErrorOutputInput(
                        run=inp,
                        node_id=node.id,
                        port="main" if node.on_error == "continue" else "error",
                        code=_error_code(error),
                        message=_error_message(error),
                    ),
                    start_to_close_timeout=_HOUSEKEEPING_TIMEOUT,
                    retry_policy=_HOUSEKEEPING_RETRY,
                )
            if results[node.id].budget_exceeded:
                # P4.9 kill-switch: the step's ledger write tipped the
                # workspace budget — cancel at this step boundary instead of
                # dispatching any further activity.
                return await workflow.execute_activity_method(
                    PipelineActivities.finalize_run,
                    FinalizeRunInput(run=inp, status="cancelled", error="budget_exceeded"),
                    start_to_close_timeout=_HOUSEKEEPING_TIMEOUT,
                    retry_policy=_HOUSEKEEPING_RETRY,
                )
        return await workflow.execute_activity_method(
            PipelineActivities.finalize_run,
            FinalizeRunInput(run=inp, status="succeeded"),
            start_to_close_timeout=_HOUSEKEEPING_TIMEOUT,
            retry_policy=_HOUSEKEEPING_RETRY,
        )


@workflow.defn
class CrewWorkflow:
    """§6.4 — the normative pseudocode, implemented exactly.

    The workflow only meters segments and parks on human input; every turn
    of the Think→Act→Observe loop runs inside `run_crew_segment` on the
    deepagents harness (checkpoint-resume makes the 3x retry safe, §6.4.1).
    Continue-As-New at 40 turns keeps history bounded regardless of
    `max_iterations`.
    """

    def __init__(self) -> None:
        self._inbox: list[HumanMessage] = []

    @workflow.signal
    def human_input(self, msg: HumanMessage) -> None:
        self._inbox.append(msg)

    async def _finalize(self, fin: FinalizeRunInput, conversation_id: str) -> RunOutput:
        output = await workflow.execute_activity_method(
            PipelineActivities.finalize_run,
            fin,
            start_to_close_timeout=_HOUSEKEEPING_TIMEOUT,
            retry_policy=_HOUSEKEEPING_RETRY,
        )
        # §6.9 finalize_conversation: clear the routing pointer so the next
        # message starts a fresh workflow instead of signaling a finished one
        # (the stale-pointer fallback covers the gap either way).
        await workflow.execute_activity_method(
            CrewActivities.finalize_conversation,
            FinalizeConversationInput(
                workspace_id=fin.run.workspace_id,
                conversation_id=conversation_id,
                workflow_id=workflow.info().workflow_id,
            ),
            start_to_close_timeout=_HOUSEKEEPING_TIMEOUT,
            retry_policy=_HOUSEKEEPING_RETRY,
        )
        return output

    @workflow.run
    async def run(self, inp: CrewRunInput) -> RunOutput:
        # finalize_run takes the plain §6.2 run coordinates.
        run = RunInput(
            run_id=inp.run_id,
            flow_id=inp.flow_id,
            flow_version=inp.flow_version,
            workspace_id=inp.workspace_id,
        )
        crew = await workflow.execute_activity_method(
            CrewActivities.load_crew,
            inp,
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )
        turns, resume = inp.start_turns, inp.resume_value  # set on Continue-As-New
        while turns < crew.max_iterations:
            try:
                seg: SegmentResult = await workflow.execute_activity_method(
                    CrewActivities.run_crew_segment,
                    CrewSegmentInput(
                        run=inp,
                        thread_id=inp.conversation_id,
                        resume_value=resume,
                        turn_budget=min(
                            crew.segment_max_turns,  # default 10
                            crew.max_iterations - turns,
                        ),
                        segment_seq=turns,  # deterministic usage-step key (P4.9)
                    ),
                    start_to_close_timeout=timedelta(minutes=30),
                    heartbeat_timeout=timedelta(seconds=90),
                    retry_policy=RetryPolicy(maximum_attempts=3),  # safe: checkpoint-resume (§5.1)
                )
            except ActivityError as error:
                await self._finalize(
                    FinalizeRunInput(run=run, status="failed", error=_error_message(error)),
                    inp.conversation_id,
                )
                raise
            turns += seg.turns_used
            resume = None
            if seg.budget_exceeded:
                # P4.9 kill-switch: cancel at the segment boundary — never
                # start another segment once the workspace budget is spent.
                return await self._finalize(
                    FinalizeRunInput(run=run, status="cancelled", error="budget_exceeded"),
                    inp.conversation_id,
                )
            if seg.kind == "final_answer":
                break
            if seg.kind == "awaiting_human":
                try:
                    # Parked: zero compute until the signal or the timeout.
                    await workflow.wait_condition(
                        lambda: bool(self._inbox),
                        timeout=timedelta(seconds=crew.human_input_timeout_s),
                    )
                    got = True
                except TimeoutError:
                    got = False
                if got:
                    resume = self._inbox.pop(0).resume_payload()
                elif seg.human_kind == "approval":
                    # §6.8 human_input_timeout policy: an approval gate is
                    # never auto-approved — timing out rejects the tool call.
                    resume = {"decision": "reject", "message": crew.timeout_default}
                else:
                    resume = crew.timeout_default
            # seg.kind == "turn_budget": loop continues with a fresh segment
            if turns >= _CONTINUE_AS_NEW_TURNS:
                workflow.continue_as_new(inp.next_segment(turns, resume))
        return await self._finalize(
            FinalizeRunInput(run=run, status="succeeded"), inp.conversation_id
        )
