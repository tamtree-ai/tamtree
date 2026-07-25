"""`fake_model` — a scripted chat-model double for `run_flow` (no API keys)."""

from __future__ import annotations

from typing import Any, cast

from langchain_core.messages import AIMessage
from tamtree_ai.testing.fakes import FakeModel

__all__ = ["fake_model"]


def fake_model(responses: list[str | AIMessage], **kwargs: Any) -> FakeModel:
    """Build a scripted chat model (the §13 `FakeModel`). `responses` are plain
    strings (plain answers) or `AIMessage`s carrying `tool_calls` for fixed
    tool-call sequences; they play back in scripted order (exhausting the script
    raises). Pass the result to `run_flow(..., model=fake_model([...]))` — it is a
    drop-in wherever a chat model is expected, so an agent node runs with no live
    provider and stable, cost-assertable token counts."""
    # FakeModel's field validator coerces plain strings to AIMessages at runtime;
    # the declared field type is list[AIMessage], so narrow for the type checker.
    return FakeModel(responses=cast("list[AIMessage]", responses), **kwargs)
