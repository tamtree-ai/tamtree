"""§6.5 crew activities: `load_crew` and `run_crew_segment`.

The segment itself runs on the deepagents harness behind the
`SegmentRunner` seam (§20.2 rule 3 keeps deepagents/langchain inside
`packages/ai`); this module owns everything Temporal-shaped — payload
validation, the per-workspace heavy-activity cap (MS4), heartbeating, and
the delegation-trace `run_steps` writes.
"""

from tamtree_sdk import FlowDefinition
from temporalio import activity
from temporalio.exceptions import ApplicationError

from tamtree_engine.models import (
    CrewRunInput,
    CrewSegmentInput,
    CrewSpec,
    FinalizeConversationInput,
    SegmentResult,
    StepRecord,
)
from tamtree_engine.runtime import RuntimeContext
from tamtree_engine.stores import SegmentRunner, draft_definition_key

__all__ = ["CrewActivities", "WorkspaceHeavyLimiter"]

# Manifest kind that marks the crew's Agent root node (WS5 cluster pattern).
_AI_ROOT_KIND = "ai_root"


class WorkspaceHeavyLimiter:
    """MS4 per-workspace fairness: at most `cap` concurrent heavy
    activities per workspace on this worker. Over-cap fails fast with a
    retryable `WorkspaceBusyError` so the attempt lands back on the queue
    instead of holding a worker slot."""

    def __init__(self, cap: int) -> None:
        self._cap = cap
        self._active: dict[str, int] = {}

    def acquire(self, workspace_id: str) -> None:
        if self._active.get(workspace_id, 0) >= self._cap:
            raise ApplicationError(
                f"workspace {workspace_id} is at its heavy-activity cap ({self._cap})",
                type="WorkspaceBusyError",
            )
        self._active[workspace_id] = self._active.get(workspace_id, 0) + 1

    def release(self, workspace_id: str) -> None:
        remaining = self._active.get(workspace_id, 0) - 1
        if remaining <= 0:
            self._active.pop(workspace_id, None)
        else:
            self._active[workspace_id] = remaining


class CrewActivities:
    """Class-based activities receiving the boot-time RuntimeContext (§6.5)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx
        self._limiter = WorkspaceHeavyLimiter(ctx.settings.ws_max_concurrent_heavy)

    def _runner(self) -> SegmentRunner:
        if self._ctx.crew is None:
            raise ApplicationError(
                "worker booted without a crew segment runner", non_retryable=True
            )
        return self._ctx.crew

    async def _definition(self, run: CrewRunInput) -> FlowDefinition:
        """Same snapshot rule as the pipeline (§6.2): draft runs read the
        definition snapshotted at run creation, published runs the pinned
        version."""
        if run.flow_version == 0:
            if self._ctx.object_store is None:
                raise ApplicationError("worker booted without an object store", non_retryable=True)
            data = await self._ctx.object_store.get_json(
                draft_definition_key(run.workspace_id, run.run_id)
            )
            if data is None:
                raise ApplicationError(
                    f"draft run {run.run_id} has no definition snapshot", non_retryable=True
                )
            return FlowDefinition.model_validate(data)
        if self._ctx.flows is None:
            raise ApplicationError("worker booted without a flow provider", non_retryable=True)
        return await self._ctx.flows.load(run.workspace_id, run.flow_id, run.flow_version)

    @activity.defn
    async def load_crew(self, run: CrewRunInput) -> CrewSpec:
        """§6.5: loop-control knobs from the crew flow's Agent root node
        params; everything harness-shaped is re-read activity-side inside
        `run_crew_segment` (refs-not-payloads)."""
        definition: FlowDefinition = await self._definition(run)
        manifests = {name: impl.manifest for name, impl in self._ctx.registry.nodes().items()}
        root = next(
            (
                node
                for node in definition.nodes
                if (manifest := manifests.get(node.type)) is not None
                and manifest.kind == _AI_ROOT_KIND
            ),
            None,
        )
        if root is None:
            raise ApplicationError(
                f"crew flow {run.flow_id} has no Agent root node", non_retryable=True
            )
        knobs = {
            key: root.params[key]
            for key in (
                "max_iterations",
                "segment_max_turns",
                "human_input_timeout_s",
                "timeout_default",
            )
            if root.params.get(key) not in (None, "")
        }
        if self._ctx.runs is not None:  # queued -> running; a retry is a no-op
            await self._ctx.runs.transition_run(run.workspace_id, run.run_id, "running")
        return CrewSpec.model_validate(knobs)

    @activity.defn
    async def run_crew_segment(self, inp: CrewSegmentInput) -> SegmentResult:
        """§6.4: one harness segment — up to `turn_budget` turns, returning
        on final answer, interrupt, or budget. Retry-safe: the harness
        resumes from the last `TenantCheckpointer` checkpoint (§6.4.1)."""
        workspace_id = inp.run.workspace_id
        self._limiter.acquire(workspace_id)
        try:
            result = await self._runner().run_segment(
                inp.model_dump(mode="json"), heartbeat=activity.heartbeat
            )
        finally:
            self._limiter.release(workspace_id)
        for raw in result.pop("steps", []) or []:
            if self._ctx.runs is not None:
                await self._ctx.runs.record_step(StepRecord.model_validate(raw))
        segment = SegmentResult.model_validate(result)
        if self._ctx.runs is not None and await self._ctx.runs.budget_exceeded(workspace_id):
            # P4.9 kill-switch: the segment's usage step just ledgered — the
            # workflow cancels at this boundary instead of looping on.
            segment = segment.model_copy(update={"budget_exceeded": True})
        return segment

    @activity.defn
    async def finalize_conversation(self, inp: FinalizeConversationInput) -> None:
        """§6.9: clear `conversations.current_workflow_id` at workflow end.
        Compare-and-swap on the workflow id (the store enforces it) so a
        successor workflow's pointer is never clobbered; idempotent under
        at-least-once retries."""
        if self._ctx.runs is None:
            raise ApplicationError("worker booted without a run store", non_retryable=True)
        await self._ctx.runs.clear_conversation(
            inp.workspace_id, inp.conversation_id, workflow_id=inp.workflow_id
        )
