"""§5.1 — the thin `BaseChatModel` adapter over the LiteLLM Router: the
harness's **only** model entry point. Routing, fallback and cost tracking
stay in LiteLLM (`models.py`); this class only translates between langchain
messages and the OpenAI-format payloads LiteLLM normalizes to.

Nothing outside `packages/ai` may import this module (it pulls in
`langchain_core`; §20.2 rule 3) — the server talks to `models.py` instead.
"""

import json
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    convert_to_openai_messages,
)
from langchain_core.messages.ai import UsageMetadata
from langchain_core.messages.tool import tool_call_chunk
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from litellm.router import Router
from pydantic import ConfigDict

from tamtree_ai.models import ModelProfile, build_router

__all__ = ["TamtreeChatModel", "get_chat_model"]


def _usage_metadata(usage: Any) -> UsageMetadata | None:
    if usage is None:
        return None
    return UsageMetadata(
        input_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
        output_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
        total_tokens=int(getattr(usage, "total_tokens", 0) or 0),
    )


def _tool_calls(message: Any) -> list[dict[str, Any]]:
    calls = getattr(message, "tool_calls", None) or []
    return [
        {
            "name": call.function.name,
            "args": json.loads(call.function.arguments or "{}"),
            "id": call.id,
            "type": "tool_call",
        }
        for call in calls
    ]


def _to_result(response: Any) -> ChatResult:
    choice = response.choices[0]
    message = AIMessage(
        content=choice.message.content or "",
        tool_calls=_tool_calls(choice.message),
        usage_metadata=_usage_metadata(getattr(response, "usage", None)),
        response_metadata={"model": getattr(response, "model", None) or ""},
    )
    return ChatResult(generations=[ChatGeneration(message=message)])


def _to_chunk(chunk: Any) -> ChatGenerationChunk | None:
    if not chunk.choices:
        return None
    delta = chunk.choices[0].delta
    chunks = [
        tool_call_chunk(
            name=getattr(call.function, "name", None),
            args=getattr(call.function, "arguments", None),
            id=call.id,
            index=call.index,
        )
        for call in (getattr(delta, "tool_calls", None) or [])
    ]
    message = AIMessageChunk(
        content=delta.content or "",
        tool_call_chunks=chunks,
        usage_metadata=_usage_metadata(getattr(chunk, "usage", None)),
    )
    return ChatGenerationChunk(message=message)


class TamtreeChatModel(BaseChatModel):
    """Chat-model surface over one Router profile (routed by profile name).

    Per-profile sampling params live in the Router's `litellm_params`
    (merged there when the router was built) — this adapter only forwards
    per-call kwargs such as bound `tools`/`tool_choice`.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    router: Router
    model: str

    @property
    def _llm_type(self) -> str:
        return "tamtree-litellm"

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {"model": self.model}

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool],
        *,
        tool_choice: str | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> Runnable[LanguageModelInput, AIMessage]:
        formatted = [convert_to_openai_tool(tool) for tool in tools]
        if tool_choice is not None:
            kwargs["tool_choice"] = tool_choice
        return self.bind(tools=formatted, **kwargs)

    def _request(
        self, messages: list[BaseMessage], stop: list[str] | None, **kwargs: Any
    ) -> dict[str, Any]:
        request: dict[str, Any] = {
            "model": self.model,
            "messages": convert_to_openai_messages(messages),
            **kwargs,
        }
        if stop:
            request["stop"] = stop
        return request

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        response = self.router.completion(**self._request(messages, stop, **kwargs))
        return _to_result(response)

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        response = await self.router.acompletion(**self._request(messages, stop, **kwargs))
        return _to_result(response)

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        response = self.router.completion(**self._request(messages, stop, stream=True, **kwargs))
        for raw in response:
            chunk = _to_chunk(raw)
            if chunk is not None:
                yield chunk

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        response = await self.router.acompletion(
            **self._request(messages, stop, stream=True, **kwargs)
        )
        async for raw in response:
            chunk = _to_chunk(raw)
            if chunk is not None:
                content = chunk.message.content
                if isinstance(content, str) and content:
                    from tamtree_ai.events import emit_token_delta

                    await emit_token_delta(content)
                yield chunk


def get_chat_model(profile: ModelProfile, router: Router | None = None) -> TamtreeChatModel:
    """The §5.1 entry point: a chat model for one profile. Pass the shared
    Router where one exists (workers build it once from the DB); omitting it
    builds a single-profile Router — fine for one-off calls and tests."""
    return TamtreeChatModel(router=router or build_router([profile]), model=profile.name)
