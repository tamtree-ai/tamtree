"""P4.1: the §5.1 `TamtreeChatModel` adapter — langchain messages in,
LiteLLM's OpenAI-format payloads out. Round-trips run through the real
Router with `mock_response` (the fake-provider seam), so the whole call
path is exercised with no key and no network; the OpenAI-shape translation
helpers are tested against constructed payloads."""

import json
from collections.abc import AsyncIterator, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from pydantic import ValidationError
from tamtree_ai.models import FAKE_PROVIDER, FAKE_RESPONSE, ModelProfile, build_router
from tamtree_ai.providers import (
    CascadingChatModel,
    TamtreeChatModel,
    _to_chunk,
    _to_result,
    get_cascading_chat_model,
    get_chat_model,
)


def _fake_profile(name: str = "dev") -> ModelProfile:
    return ModelProfile(
        id="11111111-1111-1111-1111-111111111111",
        name=name,
        provider=FAKE_PROVIDER,
        model="fakemodel",
    )


# -- round-trips through the Router (mock_response, no network) ---------------


def test_sync_generate_roundtrip() -> None:
    model = get_chat_model(_fake_profile())
    result = model.invoke([HumanMessage("ping")])
    assert isinstance(result, AIMessage)
    assert result.content == FAKE_RESPONSE


async def test_async_generate_roundtrip() -> None:
    model = get_chat_model(_fake_profile())
    result = await model.ainvoke([HumanMessage("ping")])
    assert result.content == FAKE_RESPONSE


def test_sync_stream_reassembles_the_response() -> None:
    model = get_chat_model(_fake_profile())
    chunks = list(model.stream([HumanMessage("ping")]))
    assert chunks, "stream yielded nothing"
    assert all(isinstance(chunk, AIMessageChunk) for chunk in chunks)
    assert "".join(str(chunk.content) for chunk in chunks) == FAKE_RESPONSE


async def test_async_stream_reassembles_the_response() -> None:
    model = get_chat_model(_fake_profile())
    parts = [chunk async for chunk in model.astream([HumanMessage("ping")])]
    assert "".join(str(part.content) for part in parts) == FAKE_RESPONSE


# -- LL1: streamed token-usage capture ---------------------------------------


def _delta(content: str, usage: Any = None) -> Any:
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=content, tool_calls=None))],
        usage=usage,
    )


def _usage_frame(prompt: int, completion: int) -> Any:
    # An OpenAI-style final frame: empty choices, usage only.
    return SimpleNamespace(
        choices=[],
        usage=SimpleNamespace(
            prompt_tokens=prompt, completion_tokens=completion, total_tokens=prompt + completion
        ),
    )


def test_stream_requests_include_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    model = get_chat_model(_fake_profile())
    captured: dict[str, Any] = {}

    def fake_completion(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return iter([])

    monkeypatch.setattr(model.router, "completion", fake_completion)
    list(model._stream([HumanMessage("ping")]))
    assert captured["stream"] is True
    assert captured["stream_options"] == {"include_usage": True}


def test_stream_surfaces_final_empty_choices_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    # The bug LL1 fixes: the trailing empty-`choices` usage frame was dropped,
    # so OpenAI-style streamed spend was invisible. Now it surfaces once, on a
    # content-less chunk, and content chunks carry no usage.
    model = get_chat_model(_fake_profile())
    frames = [_delta("hi"), _delta(" there"), _usage_frame(5, 3)]
    monkeypatch.setattr(model.router, "completion", lambda **kw: iter(frames))

    chunks = list(model._stream([HumanMessage("ping")]))
    with_usage = [
        getattr(c.message, "usage_metadata", None)
        for c in chunks
        if getattr(c.message, "usage_metadata", None)
    ]
    assert with_usage == [{"input_tokens": 5, "output_tokens": 3, "total_tokens": 8}]
    assert "".join(str(c.message.content) for c in chunks) == "hi there"


def test_stream_usage_is_last_wins_no_double_count(monkeypatch: pytest.MonkeyPatch) -> None:
    # A provider that repeats usage on a content frame AND the final frame is
    # counted once (last-wins), never summed — the Anthropic no-double-count
    # guarantee.
    model = get_chat_model(_fake_profile())
    dup = SimpleNamespace(prompt_tokens=5, completion_tokens=3, total_tokens=8)
    frames = [_delta("hi", usage=dup), _usage_frame(5, 3)]
    monkeypatch.setattr(model.router, "completion", lambda **kw: iter(frames))

    chunks = list(model._stream([HumanMessage("ping")]))
    with_usage = [
        getattr(c.message, "usage_metadata", None)
        for c in chunks
        if getattr(c.message, "usage_metadata", None)
    ]
    assert with_usage == [{"input_tokens": 5, "output_tokens": 3, "total_tokens": 8}]
    # Aggregating the whole stream (as LangChain does) yields the usage once.
    agg = chunks[0].message
    for c in chunks[1:]:
        agg = agg + c.message
    assert getattr(agg, "usage_metadata", None) == {
        "input_tokens": 5,
        "output_tokens": 3,
        "total_tokens": 8,
    }


async def test_astream_surfaces_final_usage_frame(monkeypatch: pytest.MonkeyPatch) -> None:
    model = get_chat_model(_fake_profile())

    async def agen() -> Any:
        for frame in [_delta("hi"), _usage_frame(7, 2)]:
            yield frame

    async def fake_acompletion(**kwargs: Any) -> Any:
        assert kwargs["stream_options"] == {"include_usage": True}
        return agen()

    monkeypatch.setattr(model.router, "acompletion", fake_acompletion)
    chunks = [c async for c in model._astream([HumanMessage("ping")])]
    with_usage = [
        getattr(c.message, "usage_metadata", None)
        for c in chunks
        if getattr(c.message, "usage_metadata", None)
    ]
    assert with_usage == [{"input_tokens": 7, "output_tokens": 2, "total_tokens": 9}]


def test_shared_router_is_reused() -> None:
    """Workers build one Router from the DB and hand it to every profile."""
    profile = _fake_profile()
    router = build_router([profile])
    model = get_chat_model(profile, router)
    assert model.router is router
    assert model.model == profile.name
    assert model._llm_type == "tamtree-litellm"


def test_bind_tools_formats_openai_tools() -> None:
    def lookup_order(order_id: str) -> str:
        """Look up one order by id."""
        return order_id

    model = get_chat_model(_fake_profile())
    bound = model.bind_tools([lookup_order], tool_choice="auto")
    kwargs: dict[str, Any] = bound.kwargs  # type: ignore[attr-defined]
    assert kwargs["tool_choice"] == "auto"
    [tool] = kwargs["tools"]
    assert tool["type"] == "function"
    assert tool["function"]["name"] == "lookup_order"


# -- OpenAI-shape translation ---------------------------------------------------


def _completion(message: Any, usage: Any = None) -> Any:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message)], usage=usage, model="anthropic/claude-sonnet-5"
    )


def test_to_result_parses_tool_calls_and_usage() -> None:
    message = SimpleNamespace(
        content=None,
        tool_calls=[
            SimpleNamespace(
                id="call_1",
                function=SimpleNamespace(
                    name="lookup_order", arguments=json.dumps({"order_id": "42"})
                ),
            )
        ],
    )
    usage = SimpleNamespace(prompt_tokens=11, completion_tokens=7, total_tokens=18)
    result = _to_result(_completion(message, usage))
    [generation] = result.generations
    ai_message = generation.message
    assert isinstance(ai_message, AIMessage)
    assert ai_message.content == ""  # null content on tool-call turns
    assert ai_message.tool_calls == [
        {"name": "lookup_order", "args": {"order_id": "42"}, "id": "call_1", "type": "tool_call"}
    ]
    assert ai_message.usage_metadata == {"input_tokens": 11, "output_tokens": 7, "total_tokens": 18}
    assert ai_message.response_metadata["model"] == "anthropic/claude-sonnet-5"


def test_to_result_handles_empty_arguments() -> None:
    message = SimpleNamespace(
        content="",
        tool_calls=[
            SimpleNamespace(id="call_2", function=SimpleNamespace(name="ping", arguments=""))
        ],
    )
    [generation] = _to_result(_completion(message)).generations
    assert generation.message.tool_calls[0]["args"] == {}  # type: ignore[attr-defined]


def test_to_chunk_carries_tool_call_deltas() -> None:
    delta = SimpleNamespace(
        content=None,
        tool_calls=[
            SimpleNamespace(
                id="call_1",
                index=0,
                function=SimpleNamespace(name="lookup_order", arguments='{"order'),
            )
        ],
    )
    chunk = _to_chunk(SimpleNamespace(choices=[SimpleNamespace(delta=delta)], usage=None))
    assert chunk is not None
    message = chunk.message
    assert isinstance(message, AIMessageChunk)
    [tool_chunk] = message.tool_call_chunks
    assert tool_chunk["name"] == "lookup_order"
    assert tool_chunk["args"] == '{"order'
    assert tool_chunk["index"] == 0


def test_to_chunk_skips_choiceless_frames() -> None:
    assert _to_chunk(SimpleNamespace(choices=[], usage=None)) is None


# -- P6.6 CascadingChatModel ------------------------------------------------------


class FakeCascadeModel(BaseChatModel):
    """Scripted inner model: a fixed reply, optionally raising before any
    output (`fail`) or after the first streamed chunk (`fail_mid_stream`)."""

    label: str
    reply: str = "ok"
    fail: bool = False
    fail_mid_stream: bool = False
    calls: int = 0
    seen_kwargs: dict[str, Any] | None = None

    @property
    def _llm_type(self) -> str:
        return "fake-cascade"

    def _result(self) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.reply))])

    def _maybe_fail(self, kwargs: dict[str, Any]) -> None:
        self.calls += 1
        self.seen_kwargs = kwargs
        if self.fail:
            raise RuntimeError(f"{self.label} exploded")

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self._maybe_fail(kwargs)
        return self._result()

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self._maybe_fail(kwargs)
        return self._result()

    def _chunks(self) -> list[ChatGenerationChunk]:
        half = len(self.reply) // 2 or 1
        return [
            ChatGenerationChunk(message=AIMessageChunk(content=part))
            for part in (self.reply[:half], self.reply[half:])
            if part
        ]

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        self._maybe_fail(kwargs)
        for index, chunk in enumerate(self._chunks()):
            yield chunk
            if self.fail_mid_stream and index == 0:
                raise RuntimeError(f"{self.label} died mid-stream")

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        self._maybe_fail(kwargs)
        for index, chunk in enumerate(self._chunks()):
            yield chunk
            if self.fail_mid_stream and index == 0:
                raise RuntimeError(f"{self.label} died mid-stream")


def _ping() -> list[HumanMessage]:
    return [HumanMessage("ping")]


def test_cascade_requires_at_least_one_model() -> None:
    with pytest.raises(ValidationError, match="at least one model"):
        CascadingChatModel(models=[])


def test_cascade_accepts_first_when_adequate() -> None:
    first = FakeCascadeModel(label="small", reply="fine")
    second = FakeCascadeModel(label="big", reply="unused")
    cascading = CascadingChatModel(models=[first, second])
    result = cascading.invoke(_ping())
    assert result.content == "fine"
    outcome = cascading.last_outcome
    assert outcome is not None
    assert outcome.candidate is first
    assert outcome.escalated is False
    assert [record.outcome for record in outcome.attempts] == ["accepted"]
    assert second.calls == 0


async def test_cascade_async_escalates_to_second_on_inadequate_text() -> None:
    first = FakeCascadeModel(label="small", reply="weak")
    second = FakeCascadeModel(label="big", reply="strong")
    cascading = CascadingChatModel(
        models=[first, second], should_escalate=lambda text: text == "weak"
    )
    result = await cascading.ainvoke(_ping())
    assert result.content == "strong"
    outcome = cascading.last_outcome
    assert outcome is not None
    assert outcome.candidate is second
    assert outcome.escalated is True
    assert [record.outcome for record in outcome.attempts] == ["escalated", "accepted"]


def test_cascade_sync_escalates_to_second_on_inadequate_text() -> None:
    first = FakeCascadeModel(label="small", reply="weak")
    second = FakeCascadeModel(label="big", reply="strong")
    cascading = CascadingChatModel(
        models=[first, second], should_escalate=lambda text: text == "weak"
    )
    assert cascading.invoke(_ping()).content == "strong"
    outcome = cascading.last_outcome
    assert outcome is not None
    assert [record.outcome for record in outcome.attempts] == ["escalated", "accepted"]


async def test_cascade_all_escalate_accepts_last() -> None:
    first = FakeCascadeModel(label="small", reply="weak")
    second = FakeCascadeModel(label="big", reply="also weak")
    cascading = CascadingChatModel(models=[first, second], should_escalate=lambda _t: True)
    result = await cascading.ainvoke(_ping())
    assert result.content == "also weak"
    outcome = cascading.last_outcome
    assert outcome is not None
    assert outcome.candidate is second
    assert outcome.attempts[-1].outcome == "accepted"


async def test_cascade_fails_over_on_provider_error() -> None:
    first = FakeCascadeModel(label="small", fail=True)
    second = FakeCascadeModel(label="big", reply="rescued")
    cascading = CascadingChatModel(models=[first, second])
    result = await cascading.ainvoke(_ping())
    assert result.content == "rescued"
    outcome = cascading.last_outcome
    assert outcome is not None
    assert [record.outcome for record in outcome.attempts] == ["error", "accepted"]
    assert outcome.attempts[0].error == "small exploded"
    assert outcome.escalated is True


async def test_cascade_all_errors_reraise_the_underlying_error() -> None:
    first = FakeCascadeModel(label="small", fail=True)
    second = FakeCascadeModel(label="big", fail=True)
    cascading = CascadingChatModel(models=[first, second])
    with pytest.raises(RuntimeError, match="big exploded"):
        await cascading.ainvoke(_ping())
    with pytest.raises(RuntimeError, match="big exploded"):
        cascading.invoke(_ping())


async def test_cascade_astream_yields_from_first_model() -> None:
    first = FakeCascadeModel(label="small", reply="streamed")
    second = FakeCascadeModel(label="big", reply="unused")
    cascading = CascadingChatModel(models=[first, second])
    parts = [chunk async for chunk in cascading.astream(_ping())]
    assert "".join(str(part.content) for part in parts) == "streamed"
    outcome = cascading.last_outcome
    assert outcome is not None
    assert outcome.candidate is first
    assert second.calls == 0


async def test_cascade_astream_fails_over_before_first_chunk() -> None:
    first = FakeCascadeModel(label="small", fail=True)
    second = FakeCascadeModel(label="big", reply="rescued")
    cascading = CascadingChatModel(models=[first, second])
    parts = [chunk async for chunk in cascading.astream(_ping())]
    assert "".join(str(part.content) for part in parts) == "rescued"
    outcome = cascading.last_outcome
    assert outcome is not None
    assert outcome.candidate is second
    assert [record.outcome for record in outcome.attempts] == ["error", "accepted"]


def test_cascade_sync_stream_fails_over_before_first_chunk() -> None:
    first = FakeCascadeModel(label="small", fail=True)
    second = FakeCascadeModel(label="big", reply="rescued")
    cascading = CascadingChatModel(models=[first, second])
    parts = list(cascading.stream(_ping()))
    assert "".join(str(part.content) for part in parts) == "rescued"
    outcome = cascading.last_outcome
    assert outcome is not None
    assert [record.outcome for record in outcome.attempts] == ["error", "accepted"]


async def test_cascade_streaming_ignores_should_escalate() -> None:
    """Streaming never escalates on content — tokens already went out."""
    first = FakeCascadeModel(label="small", reply="weak")
    second = FakeCascadeModel(label="big", reply="strong")
    cascading = CascadingChatModel(models=[first, second], should_escalate=lambda _t: True)
    parts = [chunk async for chunk in cascading.astream(_ping())]
    assert "".join(str(part.content) for part in parts) == "weak"
    outcome = cascading.last_outcome
    assert outcome is not None
    assert outcome.candidate is first
    assert outcome.escalated is False
    assert second.calls == 0


async def test_cascade_mid_stream_error_propagates() -> None:
    """Past the first chunk there is no failover: the error surfaces."""
    first = FakeCascadeModel(label="small", reply="ab", fail_mid_stream=True)
    second = FakeCascadeModel(label="big", reply="unused")
    received: list[str] = []
    cascading = CascadingChatModel(models=[first, second])
    with pytest.raises(RuntimeError, match="died mid-stream"):
        async for chunk in cascading.astream(_ping()):
            received.append(str(chunk.content))
    assert received == ["a"]
    assert second.calls == 0


def test_cascade_bind_tools_forwards_tools_to_inner_models() -> None:
    def lookup_order(order_id: str) -> str:
        """Look up one order by id."""
        return order_id

    first = FakeCascadeModel(label="small", reply="weak")
    second = FakeCascadeModel(label="big", reply="strong")
    cascading = CascadingChatModel(
        models=[first, second], should_escalate=lambda text: text == "weak"
    )
    bound = cascading.bind_tools([lookup_order], tool_choice="auto")
    result = bound.invoke(_ping())
    assert isinstance(result, AIMessage)
    assert result.content == "strong"
    for model in (first, second):
        assert model.seen_kwargs is not None
        assert model.seen_kwargs["tool_choice"] == "auto"
        [tool] = model.seen_kwargs["tools"]
        assert tool["function"]["name"] == "lookup_order"
    assert cascading.last_outcome is None  # binding copies; the original is untouched


def test_get_cascading_chat_model_builds_one_shared_router() -> None:
    primary = ModelProfile(
        id="11111111-1111-1111-1111-111111111111",
        name="primary",
        provider=FAKE_PROVIDER,
        model="fakemodel",
        params={"mock_response": "primary answer"},
    )
    fallback = ModelProfile(
        id="22222222-2222-2222-2222-222222222222",
        name="fallback",
        provider=FAKE_PROVIDER,
        model="fakemodel",
        params={"mock_response": "fallback answer"},
    )
    cascading = get_cascading_chat_model([primary, fallback])
    inner = [model for model in cascading.models if isinstance(model, TamtreeChatModel)]
    assert len(inner) == 2
    assert inner[0].router is inner[1].router
    assert [model.model for model in inner] == ["primary", "fallback"]
    assert cascading.invoke(_ping()).content == "primary answer"


def test_get_cascading_chat_model_reuses_a_passed_router() -> None:
    profile = _fake_profile("solo")
    router = build_router([profile])
    cascading = get_cascading_chat_model([profile], router)
    [inner] = cascading.models
    assert isinstance(inner, TamtreeChatModel)
    assert inner.router is router
    assert cascading._llm_type == "tamtree-cascade"
