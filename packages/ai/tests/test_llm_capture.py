"""OB-T2: opt-in prompt/response capture at the model seam.

The load-bearing assertion is the *negative* one: with capture off — the
default for every workspace — a model call does exactly what it did before
this feature existed. No payload assembled, no event emitted, no work done.
Capture is a privacy decision (OB-D2), so "off" has to mean off, not "stored
somewhere harmless".
"""

import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from tamtree_ai.events import (
    CAPTURE_MAX_BYTES,
    CapturedLlmCall,
    CrewEventEmitter,
    Delegation,
    capture_enabled,
    capture_llm_call,
    capture_payload,
    reset_capture_sink,
    reset_delegation,
    set_capture_sink,
    set_delegation,
)
from tamtree_ai.providers import ScriptedToolModel
from tamtree_kernel.events import RunEvent, run_event_adapter


class RecordingSink:
    def __init__(self) -> None:
        self.events: list[RunEvent] = []

    async def publish(self, event: RunEvent, *, workspace_id: str = "ws") -> str:
        self.events.append(event)
        return f"{len(self.events)}-0"

    async def publish_token(self, event: RunEvent) -> None:  # pragma: no cover - unused
        return None


def _call(messages: int = 2, content: str = "hello") -> CapturedLlmCall:
    return CapturedLlmCall(
        messages=[{"role": "user", "content": content} for _ in range(messages)],
        completion={"role": "assistant", "content": "an answer"},
        model="gpt-test",
        provider="fake",
        tokens_in=10,
        tokens_out=5,
        duration_ms=42,
    )


# -- capture off ---------------------------------------------------------------


async def test_capture_is_inert_when_no_sink_is_set() -> None:
    """The default configuration: the seam reads one ContextVar and stops."""
    assert capture_enabled() is False
    await capture_llm_call(_call())  # must not raise, must not do anything


async def test_scripted_model_assembles_no_payload_with_capture_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A whole model call through the real provider path with capture off must
    not even reach the capture helper — that is what makes "off" free."""
    reached: list[CapturedLlmCall] = []

    async def spy(call: CapturedLlmCall) -> None:  # pragma: no cover - must not run
        reached.append(call)

    monkeypatch.setattr("tamtree_ai.events.capture_llm_call", spy)

    model = ScriptedToolModel(tool_name="noop", final_text="done")
    result = await model._agenerate([HumanMessage(content="go")])

    assert result.generations  # the call itself worked
    assert reached == []


# -- capture on ----------------------------------------------------------------


async def test_scripted_model_hands_the_call_to_the_sink_when_capture_is_on() -> None:
    captured: list[CapturedLlmCall] = []

    async def sink(call: CapturedLlmCall) -> None:
        captured.append(call)

    token = set_capture_sink(sink)
    try:
        model = ScriptedToolModel(tool_name="noop", final_text="done")
        await model._agenerate([HumanMessage(content="what is the weather")])
    finally:
        reset_capture_sink(token)

    assert len(captured) == 1
    assert captured[0].messages[0]["content"] == "what is the weather"
    assert captured[0].provider == "fake"


async def test_the_sink_is_scoped_to_the_segment_that_set_it() -> None:
    """Reset must genuinely unset it — a leaked sink would keep capturing for
    every later run on the same worker, including workspaces that opted out."""

    async def sink(call: CapturedLlmCall) -> None:  # pragma: no cover - not reached
        raise AssertionError("captured after reset")

    token = set_capture_sink(sink)
    reset_capture_sink(token)

    assert capture_enabled() is False
    await capture_llm_call(_call())


# -- the stored body -----------------------------------------------------------


def test_payload_carries_the_messages_and_completion() -> None:
    body, truncated = capture_payload(_call())
    document = json.loads(body)

    assert truncated is False
    assert document["completion"]["content"] == "an answer"
    assert document["model"] == "gpt-test"
    assert document["usage"] == {"tokens_in": 10, "tokens_out": 5}


def test_an_oversized_payload_is_truncated_and_still_parses() -> None:
    """Over the cap the body is marked and shortened — never cut mid-JSON,
    because a viewer that cannot parse the document shows nothing at all."""
    huge = "x" * (CAPTURE_MAX_BYTES * 2)
    body, truncated = capture_payload(_call(messages=1, content=huge))
    document = json.loads(body)  # must not raise

    assert truncated is True
    assert document["truncated"] is True
    assert len(body.encode()) < CAPTURE_MAX_BYTES * 2
    assert document["messages"][0]["content"].endswith("…")


# -- the event -----------------------------------------------------------------


async def test_emitter_publishes_a_priced_llm_call_event() -> None:
    sink = RecordingSink()
    emitter = CrewEventEmitter(
        run_id="run-1",
        workspace_id="ws-1",
        sink=sink,
        rates={"input_per_1k": Decimal("1"), "output_per_1k": Decimal("2")},
    )
    await emitter.on_ai_message(AIMessage(content="thinking"))

    await emitter.on_llm_call(_call(), payload_ref="ws/w/runs/r/llm/0-0.json")

    event = sink.events[-1]
    assert event.event == "llm_call"
    assert event.model == "gpt-test"
    assert event.payload_ref == "ws/w/runs/r/llm/0-0.json"
    # 10 in @ 1/1k + 5 out @ 2/1k
    assert event.cost_usd == 0.02


async def _captured(model: ScriptedToolModel, messages: list) -> CapturedLlmCall:
    captured: list[CapturedLlmCall] = []

    async def sink(call: CapturedLlmCall) -> None:
        captured.append(call)

    token = set_capture_sink(sink)
    try:
        await model._agenerate(messages)
    finally:
        reset_capture_sink(token)
    assert len(captured) == 1
    return captured[0]


async def test_a_reply_that_calls_a_tool_keeps_its_tool_calls() -> None:
    """T6a: a turn that only called tools stored as blank — the calls are what
    the model said."""
    model = ScriptedToolModel(tool_name="lookup", tool_args={"city": "Colombo"})
    call = await _captured(model, [HumanMessage(content="weather?")])

    (tool_call,) = call.completion["tool_calls"]
    assert tool_call["type"] == "function"
    assert tool_call["function"]["name"] == "lookup"
    assert json.loads(tool_call["function"]["arguments"]) == {"city": "Colombo"}
    assert tool_call["id"]


async def test_a_text_reply_stores_no_tool_calls_key() -> None:
    model = ScriptedToolModel(tool_name="lookup", tool_args={}, final_text="Sunny.")
    first = AIMessage(content="", tool_calls=[{"name": "lookup", "args": {}, "id": "c1"}])
    call = await _captured(
        model,
        [HumanMessage(content="weather?"), first, ToolMessage(content="ok", tool_call_id="c1")],
    )

    assert "tool_calls" not in call.completion
    assert call.completion["content"] == "Sunny."


async def test_a_call_inside_a_delegation_is_the_members() -> None:
    """Decision 6: every `llm_call` read `member: null`, so the trace showed
    the lead's model for a member's call. The delegation is set around a
    lead's `task` call and for a member's step in step mode alike."""
    sink = RecordingSink()
    emitter = CrewEventEmitter(run_id="run-1", workspace_id="ws-1", sink=sink)

    await emitter.on_llm_call(_call(), payload_ref=None)
    token = set_delegation(Delegation(delegation_id="call-1", member="Fact Checker"))
    try:
        await emitter.on_llm_call(_call(), payload_ref=None)
    finally:
        reset_delegation(token)

    lead, member = sink.events
    assert lead.member is None
    assert member.member == "Fact Checker"


def test_llm_call_is_additive_to_the_frozen_event_union() -> None:
    """§0.9: new types go at the end of the union, and every payload an older
    consumer already knew still parses unchanged."""
    old = {
        "event": "think",
        "run_id": "r",
        "seq": 1,
        "ts": datetime.now(UTC).isoformat(),
        "iteration": 1,
        "summary": "still parses",
    }
    assert run_event_adapter.validate_python(old).event == "think"

    new = {
        "event": "llm_call",
        "run_id": "r",
        "seq": 2,
        "ts": datetime.now(UTC).isoformat(),
        "step_id": "crew",
        "iteration": 1,
        "model": "m",
        "provider": "p",
        "tokens_in": 1,
        "tokens_out": 2,
        "cost_usd": 0.0,
        "duration_ms": 3,
    }
    parsed = run_event_adapter.validate_python(new)
    assert parsed.event == "llm_call"
    assert parsed.payload_ref is None
