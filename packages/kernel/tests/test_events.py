import types
from datetime import UTC, datetime
from typing import Any, get_args, get_origin

import pytest
from pydantic import ValidationError
from tamtree_kernel import run_event_adapter
from tamtree_kernel.errors import ErrorCategory
from tamtree_kernel.events import (
    ActEvent,
    AwaitingHumanEvent,
    CitationsEvent,
    ComposerDoneEvent,
    FlowEditEvent,
    GuardrailEvent,
    HumanMessageEvent,
    LlmCallEvent,
    MessageStatusEvent,
    ObserveEvent,
    RunCompleteEvent,
    RunEvent,
    RunFailedEvent,
    StepCompleteEvent,
    StepStartEvent,
    StepWaitingEvent,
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
    LlmCallEvent(
        **BASE,
        step_id="crew",
        iteration=1,
        model="claude-x",
        provider="anthropic",
        tokens_in=10,
        tokens_out=20,
        cost_usd=0.001,
        duration_ms=340,
        payload_ref="ws/w1/runs/r1/llm/1.json",
    ),
    FlowEditEvent(
        **BASE,
        op="add_node",
        node_id="slack_1",
        summary='Added "Slack" as slack_1',
        detail={"node_type": "tamtree-nodes.slack"},
        revision=1,
    ),
    ComposerDoneEvent(
        **BASE,
        status="applied",
        definition={"flow_type": "pipeline"},
        open_items=["slack_1 needs a slack_api credential"],
        revision=1,
    ),
    StepWaitingEvent(**BASE, step_id="fn", kind="callback", deadline=TS, step_path="fn"),
    CitationsEvent(**BASE, citations=[{"n": 1, "chunk_id": "c1", "title": "Handbook", "page": 4}]),
    MessageStatusEvent(**BASE, message_id="msg-1", status="delivered", answered_by="r1"),
]


def _union_members() -> set[type]:
    """Every concrete model in the `RunEvent` discriminated union."""
    inner = get_args(RunEvent)[0]  # strip the Annotated[..., Field(discriminator=...)]
    assert get_origin(inner) is types.UnionType
    return set(get_args(inner))


@pytest.mark.parametrize("event", ALL_EVENTS, ids=lambda e: e.event)
def test_json_roundtrip_through_discriminator(event: Any) -> None:
    wire = event.model_dump_json()
    restored = run_event_adapter.validate_json(wire)
    assert type(restored) is type(event)
    assert restored == event


def test_every_union_member_is_round_tripped() -> None:
    """The union is append-only within a major (§20.3), so adding a member
    without a round-trip sample is the omission worth failing on — not a
    hand-maintained count."""
    assert {type(event) for event in ALL_EVENTS} == _union_members()


def test_unknown_event_tag_rejected() -> None:
    with pytest.raises(ValidationError):
        run_event_adapter.validate_python({**BASE, "event": "mystery"})


def test_missing_required_field_rejected() -> None:
    with pytest.raises(ValidationError):
        run_event_adapter.validate_python({**BASE, "event": "token", "step_id": "s1"})


def test_run_failed_derives_its_category_from_the_code() -> None:
    """T3.1: nobody passes a category in, so a consumer switching on blame can
    never be handed one its code contradicts."""
    ours = RunFailedEvent(**BASE, error_code="platform.schema_drift", message="internal error")
    theirs = RunFailedEvent(**BASE, error_code="resource.missing", message="no such agent")
    assert ours.category is ErrorCategory.PLATFORM
    assert theirs.category is ErrorCategory.RESOURCE


def test_run_failed_classification_survives_the_wire() -> None:
    wire = RunFailedEvent(
        **BASE,
        error_code="transient.database",
        message="temporary problem. Ref: ERR-abc.",
        ref="ERR-abc",
        node_id="slack_1",
        attempt=3,
    ).model_dump_json()
    restored = run_event_adapter.validate_json(wire)
    assert isinstance(restored, RunFailedEvent)
    assert restored.category is ErrorCategory.TRANSIENT
    assert (restored.ref, restored.node_id, restored.attempt) == ("ERR-abc", "slack_1", 3)


def test_run_failed_calls_an_unrecognised_code_ours() -> None:
    """`composer_failed` predates the taxonomy and still emits. An unknown code
    is the platform's until proven otherwise — never blamed on the tenant."""
    event = RunFailedEvent(**BASE, error_code="composer_failed", message="could not finish")
    assert event.category is ErrorCategory.PLATFORM


def test_discriminator_selects_correct_model() -> None:
    parsed = run_event_adapter.validate_python(
        {**BASE, "event": "guardrail", "rule": "injection", "action": "block", "detail": None}
    )
    assert isinstance(parsed, GuardrailEvent)


def test_the_failure_coordinates_are_additive() -> None:
    """A Code step's failing line and code fingerprint, and the parameter a
    run failure blames, are optional: a payload from a worker that predates
    them still parses, and reads as "not known" rather than as a value."""
    old_step = StepCompleteEvent(
        **BASE,
        step_id="code_1",
        status="failed",
        duration_ms=5,
        output_ref=None,
        tokens_in=0,
        tokens_out=0,
        cost_usd=0.0,
    )
    assert (old_step.error_line, old_step.code_hash) == (None, None)
    assert RunFailedEvent(**BASE, error_code="node_error", message="boom").field is None

    step = run_event_adapter.validate_python(
        {**old_step.model_dump(mode="json"), "error_line": 12, "code_hash": "0a1b2c3d"}
    )
    assert isinstance(step, StepCompleteEvent)
    assert (step.error_line, step.code_hash) == (12, "0a1b2c3d")
    failed = RunFailedEvent(
        **BASE, error_code="workflow.invalid_expression", message="bad", field="url"
    )
    assert failed.model_dump(mode="json")["field"] == "url"
