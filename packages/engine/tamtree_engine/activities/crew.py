"""§6.5 crew activities: `load_crew` and `run_crew_segment`.

The segment itself runs on the deepagents harness behind the
`SegmentRunner` seam (§20.2 rule 3 keeps deepagents/langchain inside
`packages/ai`); this module owns everything Temporal-shaped — payload
validation, the per-workspace heavy-activity cap (MS4), heartbeating, and
the delegation-trace `run_steps` writes.
"""

from datetime import UTC, datetime
from typing import Any

from tamtree_kernel import FlowDefinition
from tamtree_kernel.errors import TamtreeRunError
from tamtree_kernel.events import AwaitingHumanEvent
from tamtree_plugin_sdk import Item
from temporalio import activity
from temporalio.exceptions import ApplicationError

from tamtree_engine.activities.boundary import (
    run_error_boundary,
    worker_misconfigured,
)
from tamtree_engine.models import (
    CollectPipelineCallInput,
    CrewRunInput,
    CrewSegmentInput,
    CrewSpec,
    ExtractUserMemoryInput,
    FinalizeConversationInput,
    ParkCrewForHumanInput,
    PipelineCallPlan,
    PipelineCallResult,
    PreparePipelineCallInput,
    PrivacyEraseInput,
    ResumeCrewFromHumanInput,
    SegmentResult,
    StepRecord,
)
from tamtree_engine.runtime import RuntimeContext
from tamtree_engine.stores import (
    SegmentRunner,
    draft_definition_key,
    nested_trigger_input_key,
    step_output_key,
)

__all__ = ["CrewActivities", "WorkspaceHeavyLimiter"]

# Manifest kind that marks the crew's Agent root node (WS5 cluster pattern).
_AI_ROOT_KIND = "ai_root"


def _trigger_item(value: dict[str, Any] | str | None) -> dict[str, Any]:
    """Wrap a `run_pipeline` tool argument as the child pipeline's trigger
    Item (§6.5 trigger-input shape). A dict becomes the item payload; a
    string is carried under `text`; None is an empty payload."""
    if isinstance(value, dict):
        payload: dict[str, Any] = value
    elif isinstance(value, str):
        payload = {"text": value}
    else:
        payload = {}
    return Item.model_validate({"json": payload}).model_dump(mode="json", by_alias=True)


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
            raise worker_misconfigured("a crew segment runner")
        return self._ctx.crew

    async def _definition(self, run: CrewRunInput) -> FlowDefinition:
        """Same snapshot rule as the pipeline (§6.2): draft runs read the
        definition snapshotted at run creation, published runs the pinned
        version."""
        if run.flow_version == 0:
            if self._ctx.object_store is None:
                raise worker_misconfigured("an object store")
            data = await self._ctx.object_store.get_json(
                draft_definition_key(run.workspace_id, run.run_id)
            )
            if data is None:
                raise ApplicationError(
                    f"draft run {run.run_id} has no definition snapshot", non_retryable=True
                )
            return FlowDefinition.model_validate(data)
        if self._ctx.flows is None:
            raise worker_misconfigured("a flow provider")
        return await self._ctx.flows.load(run.workspace_id, run.flow_id, run.flow_version)

    @activity.defn
    @run_error_boundary(hint="flow_definition")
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
            # The tenant's flow, and only they can fix it — so it keeps its
            # domain detail all the way to the run banner (T1.1).
            raise TamtreeRunError.of(
                "workflow.missing_agent_root", f"crew flow {run.flow_id} has no Agent root node"
            )
        knobs: dict[str, Any] = {
            key: root.params[key]
            for key in (
                "max_iterations",
                "segment_max_turns",
                "human_input_timeout_s",
                "timeout_default",
                "max_cost_usd",
            )
            if root.params.get(key) not in (None, "")
        }
        if run.max_cost_usd is not None:  # CE13: a Crew step's own cap wins
            knobs["max_cost_usd"] = run.max_cost_usd
        if definition.settings.error_flow_id:  # P9.2 flow-level on-failure handler
            knobs["error_flow_id"] = definition.settings.error_flow_id
        # A nested crew-as-node (P4.10b) shares the parent run row, already
        # `running` — the parent owns its lifecycle, so skip the transition.
        if not run.nested and self._ctx.runs is not None:  # queued -> running; retry no-op
            await self._ctx.runs.transition_run(run.workspace_id, run.run_id, "running")
        return CrewSpec.model_validate(knobs)

    @activity.defn
    @run_error_boundary
    async def run_crew_segment(self, inp: CrewSegmentInput) -> SegmentResult:
        """§6.4: one harness segment — up to `turn_budget` turns, returning
        on final answer, interrupt, or budget. Retry-safe: the harness
        resumes from the last `TenantCheckpointer` checkpoint (§6.4.1)."""
        workspace_id = inp.run.workspace_id
        # OB-T2: resolve prompt capture here, in the activity — never in a
        # workflow body (§19), and never at boot, so a workspace that toggles
        # it on sees it from the next segment. Simulate runs (eval fan-out,
        # editor preview) are excluded: a suite can fan out to hundreds of them
        # and their prompts are reproducible from the case, so capturing them
        # would only bloat storage.
        capture = False
        if self._ctx.traces is not None and not inp.run.simulate:
            capture = await self._ctx.traces.capture_prompts_enabled(workspace_id)
        traced = inp.model_copy(update={"capture_prompts": capture})
        if inp.max_cost_usd is not None:
            # CE13: refuse to start a segment the run cannot afford, and tell
            # the harness what is left so it stops mid-segment at the cap.
            spent = await self._spent_usd(inp)
            if spent >= inp.max_cost_usd:
                return SegmentResult(kind="cost_cap", turns_used=0, cost_capped=True)
            traced = traced.model_copy(update={"cost_budget_usd": inp.max_cost_usd - spent})
        self._limiter.acquire(workspace_id)
        try:
            result = await self._runner().run_segment(
                traced.model_dump(mode="json"), heartbeat=activity.heartbeat
            )
        finally:
            self._limiter.release(workspace_id)
        for raw in result.pop("steps", []) or []:
            if self._ctx.runs is not None:
                record = StepRecord.model_validate(raw)
                if inp.run.step_prefix:
                    # Nested crew-as-node: namespace the delegation/usage steps
                    # so they land on the parent run's ledger without colliding
                    # with the parent's own step ids (P4.10b).
                    record = record.model_copy(
                        update={"node_id": inp.run.step_prefix + record.node_id}
                    )
                await self._ctx.runs.record_step(record)
        segment = SegmentResult.model_validate(result)
        if self._ctx.runs is not None and await self._ctx.runs.budget_exceeded(workspace_id):
            # P4.9 kill-switch: the segment's usage step just ledgered — the
            # workflow cancels at this boundary instead of looping on.
            segment = segment.model_copy(update={"budget_exceeded": True})
        if inp.max_cost_usd is not None and (
            segment.kind == "cost_cap" or await self._spent_usd(inp) >= inp.max_cost_usd
        ):
            # CE13: read back from the ledger rather than trusted from the
            # harness, so a pipeline-as-tool child's rows count as well.
            segment = segment.model_copy(update={"cost_capped": True})
        return segment

    async def _spent_usd(self, inp: CrewSegmentInput) -> float:
        if self._ctx.runs is None:
            raise worker_misconfigured("a run store")
        return await self._ctx.runs.spent_usd(
            inp.run.workspace_id, inp.run.run_id, step_prefix=inp.run.step_prefix
        )

    @activity.defn
    @run_error_boundary
    async def finalize_conversation(self, inp: FinalizeConversationInput) -> None:
        """§6.9: clear `conversations.current_workflow_id` at workflow end.
        Compare-and-swap on the workflow id (the store enforces it) so a
        successor workflow's pointer is never clobbered; idempotent under
        at-least-once retries."""
        if self._ctx.runs is None:
            raise worker_misconfigured("a run store")
        await self._ctx.runs.clear_conversation(
            inp.workspace_id, inp.conversation_id, workflow_id=inp.workflow_id
        )

    @activity.defn
    @run_error_boundary
    async def extract_user_memory(self, inp: ExtractUserMemoryInput) -> None:
        """P6.4: summarize durable facts about the end user from the finished
        conversation and write them as scope=user memories. Runs after the run
        is already terminal (fired from `_finish`), so it must not fail the
        run — the runner swallows every error internally."""
        await self._runner().extract_memory(inp.model_dump(mode="json"))

    @activity.defn
    @run_error_boundary
    async def erase_threads(self, inp: PrivacyEraseInput) -> None:
        """P6.8: delete the subject's thread-store checkpoints on the ai-worker."""
        await self._runner().erase_threads(inp.workspace_id, inp.conversation_ids)

    # -- P4.10b crew-as-node human wait -----------------------------------

    @staticmethod
    def _crew_node_id(run: CrewRunInput) -> str:
        """The crew node's id in the parent pipeline. The step prefix is
        dot-terminated and composed across nesting levels (`"a.send."`), so the
        last non-empty segment is this node."""
        return run.step_prefix.rstrip(".").rsplit(".", 1)[-1]

    @activity.defn
    @run_error_boundary
    async def park_crew_for_human(self, inp: ParkCrewForHumanInput) -> None:
        """P4.10b: make a crew-as-node's human wait visible and addressable.

        The pipeline's own approval gate has done this since Phase 4
        (`park_for_approval`); the crew branch only ever emitted the harness's
        payload-less event, which is why a parked crew node read as a run that
        was merely still "Running" with nothing in the tree to click.

        Two writes, matching that gate: the shared run row moves to
        `awaiting_human` so `POST /runs/{id}/human` passes its status check,
        and the event carries `workflow_id` — *this* crew execution, not the
        parent — so the reply is signalled to the workflow actually holding the
        interrupt. The node's step row is already open; `stage_crew_input`
        wrote it on the way in, where the parent's node ordering is known.

        Top-level crews (chat) are untouched: they have a conversation to reply
        on, and their run-row lifecycle is the conversation router's.
        """
        if not inp.run.nested:
            return
        if self._ctx.runs is not None:
            await self._ctx.runs.transition_run(
                inp.run.workspace_id, inp.run.run_id, "awaiting_human"
            )
        if self._ctx.events is not None:
            await self._ctx.events.publish(
                AwaitingHumanEvent(
                    run_id=inp.run.run_id,
                    seq=0,
                    ts=datetime.now(UTC),
                    kind=inp.kind,
                    prompt=inp.prompt,
                    payload={
                        "node_id": self._crew_node_id(inp.run),
                        "step_id": inp.run.step_prefix.rstrip("."),
                        "workflow_id": inp.workflow_id,
                        "pending_tool": inp.pending_tool,
                    },
                ),
                workspace_id=inp.run.workspace_id,
            )

    @activity.defn
    @run_error_boundary
    async def resume_crew_from_human(self, inp: ResumeCrewFromHumanInput) -> None:
        """P4.10b: the reply landed (or the wait timed out) — put the shared
        run row back to `running` so the rest of the pipeline reads as live
        again. Idempotent: the §6.2 validator no-ops a repeat."""
        if not inp.run.nested or self._ctx.runs is None:
            return
        await self._ctx.runs.transition_run(inp.run.workspace_id, inp.run.run_id, "running")

    # -- P4.10c pipeline-as-tool ------------------------------------------

    @activity.defn
    @run_error_boundary
    async def prepare_pipeline_call(self, inp: PreparePipelineCallInput) -> PipelineCallPlan:
        """Resolve + stage one `run_pipeline` tool call (§6.4). Pin the
        referenced pipeline flow to its published version and queue, compose
        the child's step prefix from the crew's turn ordinal (deterministic,
        strictly increasing → unique per call), and stage the tool arguments
        as the child's trigger input. An unpublished flow returns an `error`
        the crew hands back to the agent — never a failed run."""
        if self._ctx.flows is None:
            raise worker_misconfigured("a flow provider")
        published = await self._ctx.flows.resolve_published(inp.run.workspace_id, inp.flow_id)
        if published is None:
            return PipelineCallPlan(
                flow_id=inp.flow_id,
                error=f"no published pipeline flow {inp.flow_id!r} to call",
            )
        step_prefix = f"{inp.run.step_prefix}pipe{inp.ordinal}."
        if self._ctx.object_store is not None:
            await self._ctx.object_store.put_json(
                nested_trigger_input_key(inp.run.workspace_id, inp.run.run_id, step_prefix),
                {"main": [_trigger_item(inp.input)]},
            )
        return PipelineCallPlan(
            flow_id=inp.flow_id,
            flow_version=published.version,
            task_queue=published.task_queue,
            step_prefix=step_prefix,
        )

    @activity.defn
    @run_error_boundary
    async def collect_pipeline_call(self, inp: CollectPipelineCallInput) -> PipelineCallResult:
        """Read the child pipeline's result for the resuming segment: the
        "main" items of the last node (in stored order) that produced an
        output doc under the call's prefix — empty when nothing was emitted."""
        if self._ctx.object_store is None or self._ctx.flows is None:
            return PipelineCallResult()
        definition = await self._ctx.flows.load(
            inp.run.workspace_id, inp.call.flow_id, inp.call.flow_version
        )
        for node_id in reversed(definition.nodes_in_order):
            key = step_output_key(
                inp.run.workspace_id, inp.run.run_id, inp.call.step_prefix + node_id
            )
            doc = await self._ctx.object_store.get_json(key)
            if isinstance(doc, dict) and doc.get("main"):
                return PipelineCallResult(output_ref=key, output=list(doc["main"]))
        return PipelineCallResult()
