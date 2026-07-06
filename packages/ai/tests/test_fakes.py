"""§13 FakeModel determinism contract: scripted playback order, exhaustion,
the 4-chars-per-token counts, fixed-size stream chunks with usage on the
final chunk, and `.calls` recording for exactly-once spend assertions."""

from typing import cast

import pytest
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage
from tamtree_ai.testing.fakes import FakeModel, fake_token_count


def script(*texts: str) -> list[AIMessage]:
    """Bare strings are the documented script form — the model's before-
    validator coerces them; the cast keeps mypy --strict satisfied."""
    return cast(list[AIMessage], list(texts))


def test_token_count_is_4_chars_per_token_min_1() -> None:
    assert fake_token_count("") == 1
    assert fake_token_count("abc") == 1
    assert fake_token_count("abcd") == 1
    assert fake_token_count("x" * 12) == 3


def test_responses_play_back_in_order() -> None:
    model = FakeModel(responses=script("first", "second"))
    assert model.invoke([HumanMessage("a")]).content == "first"
    assert model.invoke([HumanMessage("b")]).content == "second"


def test_exhausting_the_script_raises() -> None:
    model = FakeModel(responses=script("only"))
    model.invoke([HumanMessage("a")])
    with pytest.raises(IndexError, match="exhausted after 1"):
        model.invoke([HumanMessage("b")])


def test_every_call_is_recorded() -> None:
    model = FakeModel(responses=script("one", "two"))
    model.invoke([HumanMessage("first prompt")])
    model.invoke([HumanMessage("second prompt")])
    assert len(model.calls) == 2  # §6.4 exactly-once spend assertions build on this
    assert model.calls[0][0].content == "first prompt"


def test_usage_is_a_pure_function_of_the_text() -> None:
    model = FakeModel(responses=script("x" * 20))
    result = model.invoke([HumanMessage("y" * 8)])
    assert result.usage_metadata == {"input_tokens": 2, "output_tokens": 5, "total_tokens": 7}


def test_scripted_tool_calls_pass_through() -> None:
    scripted = AIMessage(
        content="",
        tool_calls=[{"name": "lookup", "args": {"id": "42"}, "id": "call_1"}],
    )
    model = FakeModel(responses=[scripted])
    result = model.invoke([HumanMessage("go")])
    assert result.tool_calls == [
        {"name": "lookup", "args": {"id": "42"}, "id": "call_1", "type": "tool_call"}
    ]


def test_stream_chunks_are_fixed_size_with_usage_on_the_last() -> None:
    model = FakeModel(responses=script("abcdefghij"), chunk_chars=4)
    chunks = list(model.stream([HumanMessage("hi")]))
    # `.stream()` may append a final empty bookkeeping chunk — ignore it.
    pieces = [str(chunk.content) for chunk in chunks if chunk.content]
    assert pieces == ["abcd", "efgh", "ij"]
    assert all(isinstance(chunk, AIMessageChunk) for chunk in chunks)
    [usage] = [chunk.usage_metadata for chunk in chunks if chunk.usage_metadata is not None]
    assert usage["output_tokens"] == fake_token_count("abcdefghij")


async def test_async_paths_share_the_script_cursor() -> None:
    model = FakeModel(responses=script("sync", "async", "streamed"))
    assert model.invoke([HumanMessage("a")]).content == "sync"
    assert (await model.ainvoke([HumanMessage("b")])).content == "async"
    parts = [chunk async for chunk in model.astream([HumanMessage("c")])]
    assert "".join(str(part.content) for part in parts) == "streamed"
    assert len(model.calls) == 3


def test_streaming_counts_one_call() -> None:
    model = FakeModel(responses=script("hello world"))
    list(model.stream([HumanMessage("hi")]))
    assert len(model.calls) == 1
