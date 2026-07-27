"""OB2-T2/T3: the trust layer's telemetry seam.

`guardrail_events` has always fed the Trust page, but a page is not an
alerting story: an operator could not see a firing-rate spike, and could not
see a detector silently failing open — the failure mode that quietly changes
what the platform is enforcing. These tests pin the Prometheus counters and
the one seam both tiers reach them through.

OB2-D1 is the standing constraint here: a decision's *shape* (detector,
action, tier, direction, confidence, error) is metadata and exports; its
`detail` may quote the matched text and never leaves this module.
"""

import uuid
from typing import Any

from prometheus_client import REGISTRY
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk.guardrails import GuardrailEventRecord
from tamtree_server import telemetry
from tamtree_server.guardrail_gateway import PgGuardrailGateway


def _sample(name: str, labels: dict[str, str] | None = None) -> float:
    return REGISTRY.get_sample_value(name, labels) or 0.0


def _record(**over: Any) -> GuardrailEventRecord:
    fields: dict[str, Any] = {
        "workspace_id": "ws-1",
        "run_id": None,
        "step_id": None,
        "detector": "pii",
        "direction": "out",
        "tier": "inline",
        "action": "redact",
        "confidence": 0.9,
        "detector_error": False,
    }
    return GuardrailEventRecord(**(fields | over))


def test_a_recorded_decision_counts_by_detector_action_and_tier() -> None:
    labels = {"detector": "pii", "action": "redact", "tier": "inline"}
    before = _sample("tamtree_guardrail_events_total", labels)

    telemetry.record_guardrail_event(_record())

    assert _sample("tamtree_guardrail_events_total", labels) == before + 1


def test_a_detector_that_errored_and_let_the_text_through_counts_as_fail_open() -> None:
    """The silent failure: the detector crashed, the rule was not fail-closed,
    so the text passed with a warning event and nothing in the product says
    the check did not actually run."""
    labels = {"detector": "judge"}
    before = _sample("tamtree_guardrail_fail_open_total", labels)

    telemetry.record_guardrail_event(
        _record(detector="judge", tier="async", action="allow", detector_error=True)
    )

    assert _sample("tamtree_guardrail_fail_open_total", labels) == before + 1


def test_a_fail_closed_detector_error_is_not_a_fail_open() -> None:
    """A fail-closed rule turns a detector error into a block: enforcement
    held. Counting it as fail-open would inflate exactly the alert an operator
    is meant to trust."""
    labels = {"detector": "closed-judge"}
    before = _sample("tamtree_guardrail_fail_open_total", labels)

    telemetry.record_guardrail_event(
        _record(detector="closed-judge", tier="async", action="block", detector_error=True)
    )

    assert _sample("tamtree_guardrail_fail_open_total", labels) == before
    assert (
        _sample(
            "tamtree_guardrail_events_total",
            {"detector": "closed-judge", "action": "block", "tier": "async"},
        )
        == 1
    )


def test_a_clean_decision_does_not_touch_the_fail_open_counter() -> None:
    labels = {"detector": "pii"}
    before = _sample("tamtree_guardrail_fail_open_total", labels)

    telemetry.record_guardrail_event(_record())

    assert _sample("tamtree_guardrail_fail_open_total", labels) == before


def test_the_seam_is_fail_soft() -> None:
    """A metrics problem must never propagate into a guardrail write — the
    check that produced the decision has already been acted on."""

    class Exploding:
        detector = "boom"

        def __getattr__(self, name: str) -> Any:
            raise RuntimeError("no")

    telemetry.record_guardrail_event(Exploding())  # type: ignore[arg-type]


async def test_the_gateway_records_the_decision_after_the_insert_commits(
    admin_engine: AsyncEngine,
) -> None:
    """Both tiers write through `record_event`, so wiring the seam there is
    what makes the trust layer visible at all. Counted after the commit: the
    counters describe decisions that are really in the log."""
    workspace_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, 'gtel', :slug)"),
            {"id": workspace_id, "slug": f"gtel-{uuid.uuid4().hex[:8]}"},
        )

    labels = {"detector": "prompt_injection", "action": "block", "tier": "inline"}
    before = _sample("tamtree_guardrail_events_total", labels)

    gateway = PgGuardrailGateway(admin_engine)
    await gateway.record_event(
        _record(
            workspace_id=workspace_id,
            detector="prompt_injection",
            action="block",
            direction="in",
            detail="matched: ignore all previous instructions",
        )
    )

    assert _sample("tamtree_guardrail_events_total", labels) == before + 1
    async with admin_engine.begin() as conn:
        stored = (
            await conn.execute(
                text(
                    "SELECT action, detail FROM guardrail_events"
                    " WHERE workspace_id = :ws AND created_at >= now() - interval '1 hour'"
                ),
                {"ws": workspace_id},
            )
        ).all()
    assert [(row.action, row.detail) for row in stored] == [
        ("block", "matched: ignore all previous instructions")
    ]
