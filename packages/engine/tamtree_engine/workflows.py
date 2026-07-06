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
    from tamtree_engine.activities.pipeline import PipelineActivities
    from tamtree_engine.models import (
        FinalizeRunInput,
        NodeStepInput,
        PersistErrorOutputInput,
        PlanNode,
        RunInput,
        RunOutput,
        ScheduleFireInput,
        StepResult,
    )

__all__ = ["PipelineWorkflow", "ScheduleFireWorkflow"]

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
        return await workflow.execute_activity_method(
            PipelineActivities.finalize_run,
            FinalizeRunInput(run=inp, status="succeeded"),
            start_to_close_timeout=_HOUSEKEEPING_TIMEOUT,
            retry_policy=_HOUSEKEEPING_RETRY,
        )
