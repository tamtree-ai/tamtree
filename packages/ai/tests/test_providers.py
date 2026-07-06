"""P4.1: the §5.1 `TamtreeChatModel` adapter — langchain messages in,
LiteLLM's OpenAI-format payloads out. Round-trips run through the real
Router with `mock_response` (the fake-provider seam), so the whole call
path is exercised with no key and no network; the OpenAI-shape translation
helpers are tested against constructed payloads."""

import json
from types import SimpleNamespace
from typing import Any

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage
from tamtree_ai.models import FAKE_PROVIDER, FAKE_RESPONSE, ModelProfile, build_router
from tamtree_ai.providers import _to_chunk, _to_result, get_chat_model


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
