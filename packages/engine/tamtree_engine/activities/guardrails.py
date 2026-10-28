"""P7.1 WS4 wiring: the inline step guard around `run_agent_step` and the
async post-response tier (`run_async_guardrails`, §6.5).

Inline pass shape: each item's `json` payload is checked as one serialized
document per direction. The built-in redaction patterns cannot introduce or
match JSON syntax characters, so a redacted document parses back losslessly;
if a custom detector ever breaks that invariant the guard keeps the original
payload and records a detector-error warning instead of corrupting the item
(fail-open, same policy as a crashing detector). Detectors resolve through
`RuntimeContext.registry` only (§6.5) — this module knows no detector names.
"""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from tamtree_kernel.events import GuardrailEvent
from tamtree_kernel.guardrails import (
    GuardrailDecision,
    GuardrailEventRecord,
    GuardrailOutcome,
    GuardrailRunner,
)
from tamtree_plugin_sdk import Item
from tamtree_plugin_sdk.extensions import GuardrailContext
from temporalio import activity
from temporalio.exceptions import ApplicationError

# Temporal resolves activity type hints at runtime (Pydantic converter), so
# the payload models must be real imports, not type-only.
from tamtree_engine.activities.boundary import run_error_boundary
from tamtree_engine.models import (
    AsyncGuardrailInput,
    GuardrailDriftResult,
    GuardrailDriftTarget,
    GuardrailDriftTargets,
    RunInput,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from tamtree_engine.runtime import RuntimeContext
    from tamtree_engine.stores import GuardrailGateway

__all__ = ["GuardrailActivities", "StepGuard", "build_step_guard"]

GUARDRAIL_BLOCKED = "guardrail_blocked"

# Async judge calls take seconds; the runner default (5 s) is an inline budget.
_ASYNC_TIMEOUT_S = 60.0


def _collect_chunk_ids(doc: Any, into: list[str]) -> None:
    """Recursively collect the P6.2 per-step capture: every string under a
    `chunk_ids` array key anywhere in a step-output document."""
    if isinstance(doc, dict):
        for key, value in doc.items():
            if key == "chunk_ids" and isinstance(value, list):
                into.extend(str(v) for v in value if isinstance(v, str | int))
            else:
                _collect_chunk_ids(value, into)
    elif isinstance(doc, list):
        for value in doc:
            _collect_chunk_ids(value, into)


def _collect_chunk_texts(doc: Any, into: dict[str, str]) -> None:
    """Every `{id, text}` pair anywhere in a step-output document.

    knowledge-plugins A4 (ADR D1): the groundedness judge reads the chunk text
    the step was shown, from the step's own output — every retrieval path writes
    its chunks (`id`, `text`) beside its `chunk_ids`. It used to look the ids up
    in `kb_chunks`, which no longer exists: chunk text lives only in the
    customer's store, and this text is already in the run's record, so judging
    from it stores nothing new.
    """
    if isinstance(doc, dict):
        chunk_id, chunk_text = doc.get("id"), doc.get("text")
        if isinstance(chunk_id, str | int) and isinstance(chunk_text, str):
            into.setdefault(str(chunk_id), chunk_text)
        for value in doc.values():
            _collect_chunk_texts(value, into)
    elif isinstance(doc, list):
        for value in doc:
            _collect_chunk_texts(value, into)


def _document_texts(doc: Any) -> list[str]:
    """The text content of a step-output document: its string leaves, longest
    first (the answer fields), joined into one check pass per document."""
    leaves: list[str] = []

    def _walk(value: Any) -> None:
        if isinstance(value, str):
            if value:
                leaves.append(value)
        elif isinstance(value, dict):
            for child in value.values():
                _walk(child)
        elif isinstance(value, list):
            for child in value:
                _walk(child)

    _walk(doc)
    return leaves


class StepGuard:
    """One `run_agent_step`'s inline guardrail pass (WS4 inline tier):
    check-in before the node executes, check-out (with the
    regenerate-once-then-block loop) after. Every decision is persisted to
    `guardrail_events` and published as a `GuardrailEvent` SSE."""

    def __init__(
        self,
        *,
        runner: GuardrailRunner,
        gateway: "GuardrailGateway",
        publish: "Callable[[Any], Awaitable[None]]",
        run: "RunInput",
        step_id: str,
        judge: Any | None = None,
    ) -> None:
        self._runner = runner
        self._gateway = gateway
        self._publish = publish
        self._run = run
        self._step_id = step_id
        self._judge = judge

    def _ctx(self, direction: str) -> GuardrailContext:
        return GuardrailContext(
            workspace_id=self._run.workspace_id,
            direction=direction,  # type: ignore[arg-type]
            run_id=self._run.run_id,
            step_id=self._step_id,
            judge=self._judge,
        )

    async def _record(self, decision: GuardrailDecision) -> None:
        await self._gateway.record_event(
            GuardrailEventRecord.from_decision(
                decision,
                workspace_id=self._run.workspace_id,
                run_id=self._run.run_id,
                step_id=self._step_id,
                # OB2-T7: the inline tier runs inside the step, so the run's
                # own coordinates are the decision's attribution.
                flow_id=self._run.flow_id,
                flow_version=self._run.flow_version,
            )
        )
        await self._publish(
            GuardrailEvent(
                run_id=self._run.run_id,
                seq=0,
                ts=datetime.now(UTC),
                rule=decision.detector,
                action=decision.action,
                detail=decision.detail,
            )
        )

    async def _record_all(self, outcome: GuardrailOutcome) -> None:
        for decision in outcome.decisions:
            await self._record(decision)

    def _raise_terminal(self, decision: GuardrailDecision, direction: str) -> None:
        raise ApplicationError(
            f"{direction} blocked by the {decision.detector!r} guardrail"
            f" ({decision.action}): {decision.detail or 'no detail'}",
            type=GUARDRAIL_BLOCKED,
            non_retryable=True,
        )

    async def _check_item(self, item: Item, direction: str) -> Item:
        payload = item.json_
        if not payload:
            return item
        text = json.dumps(payload, ensure_ascii=False)
        outcome = await self._runner.check(text, tier="inline", ctx=self._ctx(direction))
        await self._record_all(outcome)
        blocking = outcome.blocking_decision
        if blocking is not None:
            self._raise_terminal(blocking, direction)
        if outcome.text != text:
            try:
                redacted = json.loads(outcome.text)
            except json.JSONDecodeError:
                # A custom detector's redaction broke the document; keep the
                # original rather than corrupt the item (see module docstring).
                await self._record(
                    GuardrailDecision(
                        detector="redaction",
                        direction=direction,  # type: ignore[arg-type]
                        tier="inline",
                        action="allow",
                        detail="redacted document failed to re-parse; original kept",
                        confidence=0.0,
                        error=True,
                    )
                )
                return item
            if isinstance(redacted, dict):
                return item.model_copy(update={"json_": redacted})
        return item

    async def check_inputs(self, inputs: dict[str, list[Item]]) -> dict[str, list[Item]]:
        """WS4 in-pass over the step's input items (the untrusted upstream
        data). Redactions rewrite the items the node will see; a block or
        escalation fails the step with `guardrail_blocked` after the decision
        is recorded (in a single-shot pipeline step there is no parked-turn
        seam, so inline escalation halts like block — the crew path parks)."""
        checked: dict[str, list[Item]] = {}
        for port, items in inputs.items():
            checked[port] = [await self._check_item(item, "in") for item in items]
        return checked

    async def check_outputs(
        self,
        outputs: dict[str, list[Item]],
        *,
        regenerate: "Callable[[], Awaitable[dict[str, list[Item]]]]",
    ) -> dict[str, list[Item]]:
        """WS4 out-pass with the regenerate loop: a `regenerate` decision
        re-runs the node exactly once and re-checks; a second failing pass
        blocks (WS4 `schema` row: regenerate max 1, then block)."""
        for attempt in (0, 1):
            regenerate_wanted = False
            checked: dict[str, list[Item]] = {}
            for port, items in outputs.items():
                checked_items: list[Item] = []
                for item in items:
                    payload = item.json_
                    if not payload:
                        checked_items.append(item)
                        continue
                    text = json.dumps(payload, ensure_ascii=False)
                    outcome = await self._runner.check(text, tier="inline", ctx=self._ctx("out"))
                    await self._record_all(outcome)
                    blocking = outcome.blocking_decision
                    if blocking is not None and blocking.action == "regenerate":
                        if attempt == 1:
                            await self._record(blocking.model_copy(update={"action": "block"}))
                            self._raise_terminal(
                                blocking.model_copy(update={"action": "block"}), "out"
                            )
                        regenerate_wanted = True
                        break
                    if blocking is not None:
                        self._raise_terminal(blocking, "out")
                    if outcome.text != text:
                        try:
                            redacted = json.loads(outcome.text)
                        except json.JSONDecodeError:
                            checked_items.append(item)
                            continue
                        if isinstance(redacted, dict):
                            item = item.model_copy(update={"json_": redacted})
                    checked_items.append(item)
                if regenerate_wanted:
                    break
                checked[port] = checked_items
            if not regenerate_wanted:
                return checked
            outputs = await regenerate()
        raise AssertionError("unreachable: regenerate loop is bounded")


async def build_step_guard(
    ctx: "RuntimeContext",
    *,
    publish: "Callable[[Any], Awaitable[None]]",
    run: "RunInput",
    step_id: str,
) -> StepGuard | None:
    """The guard for one agent step — None when no gateway is wired or no
    detectors are installed (kernel-smoke shape: zero extensions = no-op)."""
    if ctx.guardrails is None:
        return None
    detectors = ctx.registry.guardrails()
    if not detectors:
        return None
    rules = await ctx.guardrails.rules(run.workspace_id)
    judge = await ctx.guardrails.judge(run.workspace_id, run_id=run.run_id, step_id=step_id)
    return StepGuard(
        runner=GuardrailRunner(detectors, rules),
        gateway=ctx.guardrails,
        publish=publish,
        run=run,
        step_id=step_id,
        judge=judge,
    )


class GuardrailActivities:
    """§6.5 `run_async_guardrails`: the post-response LLM-judge tier. Runs
    after the answer already streamed, so a failing verdict never blocks the
    response — it lands in `guardrail_events` + the SSE stream (WS4 async
    actions `escalate_to_human`/`flag`; chat-surface retract-and-regenerate
    is the §14.1 slice). Best-effort by contract: the caller never fails a
    run on this activity."""

    def __init__(self, ctx: "RuntimeContext") -> None:
        self._ctx = ctx

    @activity.defn
    @run_error_boundary
    async def run_async_guardrails(self, inp: "AsyncGuardrailInput") -> None:
        gateway = self._ctx.guardrails
        if gateway is None:
            return
        detectors = self._ctx.registry.guardrails()
        if not detectors:
            return
        texts, chunks = await self._load_texts(inp)
        if not texts:
            return
        rules = await gateway.rules(inp.run.workspace_id)
        judge = await gateway.judge(inp.run.workspace_id, run_id=inp.run.run_id)
        config: dict[str, Any] = {}
        if chunks:
            config["chunks"] = chunks
        if inp.citations:
            # G3: the passages the answer cites, by their `[n]`.
            config["citations"] = list(inp.citations)
        policies = await gateway.policy_docs(inp.run.workspace_id)
        if policies:
            config["policies"] = policies
        runner = GuardrailRunner(detectors, rules, timeout_s=_ASYNC_TIMEOUT_S)
        guard_ctx = GuardrailContext(
            workspace_id=inp.run.workspace_id,
            direction="out",
            run_id=inp.run.run_id,
            step_id=inp.step_id,
            config=config,
            judge=judge,
        )
        activity.heartbeat()
        outcome = await runner.check("\n\n".join(texts), tier="async", ctx=guard_ctx)
        for decision in outcome.decisions:
            await gateway.record_event(
                GuardrailEventRecord.from_decision(
                    decision,
                    workspace_id=inp.run.workspace_id,
                    run_id=inp.run.run_id,
                    step_id=inp.step_id,
                    # OB2-T7: the async tier runs after the answer shipped, but
                    # it is handed the same `RunInput` — the attribution is the
                    # run's, not the moment's.
                    flow_id=inp.run.flow_id,
                    flow_version=inp.run.flow_version,
                )
            )
            if self._ctx.events is not None:
                # CW7 (§14.1): a `retract_and_regenerate` decision carries the
                # step whose already-streamed content the chat surface must
                # retract. (The async tier is record-only/best-effort, so it
                # does not itself re-run the model — the retraction removes the
                # flagged content; regeneration stays a future slice.)
                retracted = inp.step_id if decision.action == "retract_and_regenerate" else None
                await self._ctx.events.publish(
                    GuardrailEvent(
                        run_id=inp.run.run_id,
                        seq=0,
                        ts=datetime.now(UTC),
                        rule=decision.detector,
                        action=decision.action,
                        detail=decision.detail,
                        retracted_step_id=retracted,
                    ),
                    workspace_id=inp.run.workspace_id,
                )

    @activity.defn
    @run_error_boundary
    async def list_drift_targets(self) -> GuardrailDriftTargets:
        """OB2-T9: which workspaces this drift tick should visit, and with what
        thresholds. A worker booted without the guardrail seam (the CLI local
        runner, the kernel smoke) has nothing to compare and reports none."""
        gateway = self._ctx.guardrails
        if gateway is None:
            return GuardrailDriftTargets()
        return GuardrailDriftTargets(targets=await gateway.drift_targets())

    @activity.defn
    @run_error_boundary
    async def detect_guardrail_drift(self, target: GuardrailDriftTarget) -> GuardrailDriftResult:
        """One workspace's drift pass: compare each (detector, flow, version)'s
        firing rate per run against the window before it, and raise or resolve
        the alert. Per workspace rather than one sweep, so a tenant whose pass
        raises does not cost every other tenant its tick."""
        gateway = self._ctx.guardrails
        if gateway is None:
            return GuardrailDriftResult()
        return GuardrailDriftResult(alerts=await gateway.detect_drift(target))

    async def _load_texts(self, inp: "AsyncGuardrailInput") -> tuple[list[str], list[str]]:
        """The response text(s) to judge plus the text of every chunk the step
        retrieved: the crew path passes the final answer inline; the pipeline
        path passes the agent step's output ref, whose document carries the
        answer fields, the P6.2 `chunk_ids` capture, and the chunks themselves.

        The chunks are those the capture names, in capture order, each once. An
        id with no text beside it in the document is dropped: there is nothing
        left to look it up in (ADR D1)."""
        if inp.text is not None:
            return ([inp.text] if inp.text else []), []
        if inp.output_ref is None or self._ctx.object_store is None:
            return [], []
        doc = await self._ctx.object_store.get_json(inp.output_ref)
        if doc is None:
            return [], []
        chunk_ids: list[str] = list(inp.chunk_ids)
        _collect_chunk_ids(doc, chunk_ids)
        by_id: dict[str, str] = {}
        _collect_chunk_texts(doc, by_id)
        chunks = [by_id[chunk_id] for chunk_id in dict.fromkeys(chunk_ids) if chunk_id in by_id]
        return _document_texts(doc), chunks
