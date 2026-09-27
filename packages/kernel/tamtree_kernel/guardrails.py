"""P7.1 guardrail runner (WS4): kernel machinery that fans one text through
the registered `GuardrailDetector`s and folds their verdicts into a single
outcome the call sites act on.

Kernel rule (§17.8): this module knows zero detector names — detectors arrive
through the plugin registry, and with none installed every check is a no-op.
Spec-silent shapes recorded in ROADMAP session notes:

- Detectors *may* declare `tier: ClassVar["inline" | "async"]` (default
  `inline`) and `priority: ClassVar[int]` (default 100, lower runs first) —
  the WS4 tier table expressed in code, overridable per rule.
- Rules are overrides, not enrollment: every registered detector is on by
  default (WS4 "workspace defaults"); a `GuardrailRule` row disables it or
  changes its action/tier/config.
- The WS4 applied-action vocabulary is wider than `DetectorVerdict.action`
  (`flag`, `retract_and_regenerate` exist only rule-side): a rule's `action`
  override maps a failing verdict onto the applied action recorded on the
  event; the frozen §17.8 protocol is untouched.
"""

import asyncio
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, Field
from tamtree_plugin_sdk.extensions import GuardrailContext, GuardrailDetector

__all__ = [
    "DEFAULT_DETECTOR_TIMEOUT_S",
    "GuardrailDecision",
    "GuardrailEventRecord",
    "GuardrailOutcome",
    "GuardrailRule",
    "GuardrailRunner",
    "detector_tier",
]

Tier = Literal["inline", "async"]

# Applied actions (WS4): the verdict vocabulary plus the async-tier rule-side
# actions. `retract_and_regenerate` uses an underscore — it is a config token,
# and the SSE `action` field carries it verbatim.
_APPLIED_ACTIONS = frozenset(
    {
        "allow",
        "redact",
        "block",
        "regenerate",
        "escalate_to_human",
        "flag",
        "retract_and_regenerate",
    }
)

# Actions that end the check chain for this text (nothing later can un-block).
_TERMINAL_ACTIONS = frozenset(
    {"block", "regenerate", "escalate_to_human", "retract_and_regenerate"}
)

# The inline tier's per-detector budget. Public because the pipeline node
# context (`ctx.check`) runs one detector outside the runner and must apply
# the same budget — a detector that is slow for a crew is slow for a node.
DEFAULT_DETECTOR_TIMEOUT_S = 5.0


class GuardrailRule(BaseModel):
    """One workspace/agent override row for a detector (WS4 scope rules)."""

    detector: str
    enabled: bool = True
    # Applied on a *failing* verdict instead of the verdict's own action
    # (e.g. groundedness block -> "flag"). None = use the verdict.
    action: str | None = None
    # Detector error: fail-open (allow + warning event, default) or fail-closed.
    fail_closed: bool = False
    # Opt a judge detector into the inline hot path (regulated deployments).
    tier_override: Tier | None = None
    # Per-detector knobs, merged over the call site's ctx.config.
    config: dict[str, Any] = Field(default_factory=dict)


class GuardrailDecision(BaseModel):
    """One noteworthy detector outcome — the row shape for `guardrail_events`."""

    detector: str
    direction: Literal["in", "out"]
    tier: Tier
    action: str  # applied action (WS4 vocabulary), not necessarily the verdict's
    detail: str | None = None
    confidence: float = 1.0
    error: bool = False  # detector crashed/timed out (fail-open warning or fail-closed block)


class GuardrailEventRecord(BaseModel):
    """One `guardrail_events` row (WS4 "every decision" log) — the decision
    plus its run coordinates; shared by the inline and async tiers."""

    workspace_id: str
    run_id: str | None = None
    step_id: str | None = None
    # OB2-T7: which flow, and which version of it, produced the decision.
    # Optional for the same reason `run_id` is — a verdict can fire outside a
    # run — and a reader treats None as "unattributed", never as a flow.
    flow_id: str | None = None
    flow_version: int | None = None
    detector: str
    direction: Literal["in", "out"]
    tier: Tier
    action: str
    detail: str | None = None
    confidence: float = 1.0
    detector_error: bool = False

    @classmethod
    def from_decision(
        cls,
        decision: GuardrailDecision,
        *,
        workspace_id: str,
        run_id: str | None = None,
        step_id: str | None = None,
        flow_id: str | None = None,
        flow_version: int | None = None,
    ) -> "GuardrailEventRecord":
        return cls(
            workspace_id=workspace_id,
            run_id=run_id,
            step_id=step_id,
            flow_id=flow_id,
            flow_version=flow_version,
            detector=decision.detector,
            direction=decision.direction,
            tier=decision.tier,
            action=decision.action,
            detail=decision.detail,
            confidence=decision.confidence,
            detector_error=decision.error,
        )


class GuardrailOutcome(BaseModel):
    """The folded result of one check pass over one text."""

    text: str  # post-redaction text (input text unchanged when no redact fired)
    decisions: list[GuardrailDecision] = Field(default_factory=list)

    @property
    def action(self) -> str:
        """The strongest applied action: the terminal decision's action when
        one fired, else "redact" when any redaction happened, else "allow"."""
        for decision in self.decisions:
            if decision.action in _TERMINAL_ACTIONS:
                return decision.action
        if any(decision.action == "redact" for decision in self.decisions):
            return "redact"
        return "allow"

    @property
    def blocking_decision(self) -> GuardrailDecision | None:
        for decision in self.decisions:
            if decision.action in _TERMINAL_ACTIONS:
                return decision
        return None


def detector_tier(detector: GuardrailDetector) -> Tier:
    tier = getattr(detector, "tier", "inline")
    return "async" if tier == "async" else "inline"


def _priority(detector: GuardrailDetector) -> int:
    value = getattr(detector, "priority", 100)
    return value if isinstance(value, int) else 100


class GuardrailRunner:
    """Fans one text through the detectors of one tier and folds the verdicts.

    Pure orchestration: no DB, no events — call sites persist the returned
    decisions (`guardrail_events`) and publish the SSE. The regenerate loop
    also lives at the call site (re-run the model once, re-check, then block):
    the runner only reports that a regenerate is wanted.
    """

    def __init__(
        self,
        detectors: Mapping[str, GuardrailDetector],
        rules: Sequence[GuardrailRule] = (),
        *,
        timeout_s: float = DEFAULT_DETECTOR_TIMEOUT_S,
    ) -> None:
        self._detectors = dict(detectors)
        self._rules = {rule.detector: rule for rule in rules}
        self._timeout_s = timeout_s

    def _rule(self, name: str) -> GuardrailRule:
        return self._rules.get(name) or GuardrailRule(detector=name)

    def _ordered(self, tier: Tier, direction: Literal["in", "out"]) -> list[GuardrailDetector]:
        picked: list[GuardrailDetector] = []
        for name in sorted(self._detectors, key=lambda n: (_priority(self._detectors[n]), n)):
            detector = self._detectors[name]
            rule = self._rule(name)
            if not rule.enabled:
                continue
            if direction not in detector.passes:
                continue
            if (rule.tier_override or detector_tier(detector)) != tier:
                continue
            picked.append(detector)
        return picked

    @staticmethod
    def _applied_action(verdict_action: str, rule: GuardrailRule) -> str:
        if verdict_action == "allow":
            return "allow"
        if rule.action and rule.action in _APPLIED_ACTIONS:
            return rule.action
        return verdict_action

    async def check(self, text: str, *, tier: Tier, ctx: GuardrailContext) -> GuardrailOutcome:
        """One pass of one tier over one text. Redactions chain; the first
        terminal action stops the chain. Clean allows are not recorded — the
        WS4 table's "allow+event" cases surface as allow decisions *with
        detail* (e.g. low-confidence injection)."""
        current = text
        decisions: list[GuardrailDecision] = []
        for detector in self._ordered(tier, ctx.direction):
            rule = self._rule(detector.name)
            check_ctx = ctx.model_copy(update={"config": {**ctx.config, **rule.config}})
            try:
                async with asyncio.timeout(self._timeout_s):
                    verdict = await detector.check(current, check_ctx)
            except Exception as error:
                decisions.append(
                    GuardrailDecision(
                        detector=detector.name,
                        direction=ctx.direction,
                        tier=tier,
                        action="block" if rule.fail_closed else "allow",
                        detail=f"detector error ({type(error).__name__}): {error}",
                        confidence=0.0,
                        error=True,
                    )
                )
                if rule.fail_closed:
                    break
                continue
            applied = self._applied_action(verdict.action, rule)
            if applied == "redact" and verdict.redacted_text is not None:
                current = verdict.redacted_text
            if applied == "allow" and verdict.detail is None:
                continue  # clean pass — no event
            decisions.append(
                GuardrailDecision(
                    detector=detector.name,
                    direction=ctx.direction,
                    tier=tier,
                    action=applied,
                    detail=verdict.detail,
                    confidence=verdict.confidence,
                )
            )
            if applied in _TERMINAL_ACTIONS:
                break
        return GuardrailOutcome(text=current, decisions=decisions)
