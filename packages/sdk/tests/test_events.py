from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError
from tamtree_sdk import run_event_adapter
from tamtree_sdk.events import (
    ActEvent,
    AwaitingHumanEvent,
    GuardrailEvent,
    HumanMessageEvent,
    ObserveEvent,
    RunCompleteEvent,
    RunFailedEvent,
    StepCompleteEvent,
    StepStartEvent,
    ThinkEvent,
    TokenEvent,
    UsageEvent,
)

TS = datetime(2026, 7, 5, 12, 0, 0, tzinfo=UTC)
BASE: dict[str, Any] = {"run_id": "run1", "seq": 1, "ts": TS}

ALL_EVENTS = [
    TokenEvent(**BASE, step_id="s1", delta="Hel"),
    StepStartEvent(
        **BASE, step_id="s1", node_id="n1", node_type="tamtree-nodes.set", iteration=None
    ),
    StepCompleteEvent(
        **BASE,
        step_id="s1",
        status="success",
        duration_ms=12,
        output_ref="ws/w1/runs/r1/s1",
        tokens_in=10,
        tokens_out=20,
        cost_usd=0.0004,
    ),
    ThinkEvent(**BASE, iteration=1, summary="planning"),
    ActEvent(**BASE, iteration=1, act_type="tool", target="knowledge.search"),
    ObserveEvent(**BASE, iteration=1, summary="found 3 chunks"),
    AwaitingHumanEvent(**BASE, kind="approval", prompt="Send this email?", payload={"to": "x"}),
    HumanMessageEvent(**BASE, content="yes, send it"),
    GuardrailEvent(**BASE, rule="pii", action="redact", detail="email redacted"),
    UsageEvent(**BASE, tokens_in=100, tokens_out=50, cost_usd=0.002),
    RunCompleteEvent(
        **BASE, status="success", output_ref=None, duration_ms=900, total_cost_usd=0.01
    ),
    RunFailedEvent(**BASE, error_code="node_error", message="boom"),
]


@pytest.mark.parametrize("event", ALL_EVENTS, ids=lambda e: e.event)
def test_json_roundtrip_through_discriminator(event: Any) -> None:
    wire = event.model_dump_json()
    restored = run_event_adapter.validate_json(wire)
    assert type(restored) is type(event)
    assert restored == event


def test_all_twelve_event_types_covered() -> None:
    assert len({type(e) for e in ALL_EVENTS}) == 12


def test_unknown_event_tag_rejected() -> None:
    with pytest.raises(ValidationError):
        run_event_adapter.validate_python({**BASE, "event": "mystery"})


def test_missing_required_field_rejected() -> None:
    with pytest.raises(ValidationError):
        run_event_adapter.validate_python({**BASE, "event": "token", "step_id": "s1"})


def test_discriminator_selects_correct_model() -> None:
    parsed = run_event_adapter.validate_python(
        {**BASE, "event": "guardrail", "rule": "injection", "action": "block", "detail": None}
    )
    assert isinstance(parsed, GuardrailEvent)
