"""§5.1 — the thin `BaseChatModel` adapter over the LiteLLM Router: the
harness's **only** model entry point. Routing, fallback and cost tracking
stay in LiteLLM (`models.py`); this class only translates between langchain
messages and the OpenAI-format payloads LiteLLM normalizes to.

Nothing outside `packages/ai` may import this module (it pulls in
`langchain_core`; §20.2 rule 3) — the server talks to `models.py` instead.
"""

import json
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from typing import Any, cast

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
from pydantic import ConfigDict, PrivateAttr, field_validator

from tamtree_ai.cascade import AttemptRecord, CascadeExhaustedError, CascadeOutcome, run_cascade
from tamtree_ai.models import ModelProfile, build_router

__all__ = [
    "CascadingChatModel",
    "TamtreeChatModel",
    "get_cascading_chat_model",
    "get_chat_model",
]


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
    """Content/tool delta for one streamed frame. Usage is deliberately NOT
    attached here — LL1: the streaming loop tracks the last-seen usage and emits
    it once (a provider may put usage on content chunks *and* the final
    empty-`choices` frame; LangChain sums chunk usage, so attaching it per-chunk
    would double-count). Empty-`choices` frames carry only usage → None here."""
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
    message = AIMessageChunk(content=delta.content or "", tool_call_chunks=chunks)
    return ChatGenerationChunk(message=message)


def _usage_chunk(usage: UsageMetadata) -> ChatGenerationChunk:
    """The single content-less frame that carries a streamed call's token usage
    (LL1) — emitted once, after the stream, with the last-seen usage."""
    return ChatGenerationChunk(message=AIMessageChunk(content="", usage_metadata=usage))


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
        # LL1: ask OpenAI-style providers for a final usage frame; LiteLLM
        # normalizes/strips it per provider.
        kwargs.setdefault("stream_options", {"include_usage": True})
        response = self.router.completion(**self._request(messages, stop, stream=True, **kwargs))
        last_usage: UsageMetadata | None = None
        for raw in response:
            usage = _usage_metadata(getattr(raw, "usage", None))
            if usage is not None:
                last_usage = usage  # last-wins: at most one usage frame counted
            chunk = _to_chunk(raw)
            if chunk is not None:
                yield chunk
        if last_usage is not None:
            yield _usage_chunk(last_usage)

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        kwargs.setdefault("stream_options", {"include_usage": True})
        response = await self.router.acompletion(
            **self._request(messages, stop, stream=True, **kwargs)
        )
        last_usage: UsageMetadata | None = None
        async for raw in response:
            usage = _usage_metadata(getattr(raw, "usage", None))
            if usage is not None:
                last_usage = usage
            chunk = _to_chunk(raw)
            if chunk is not None:
                content = chunk.message.content
                if isinstance(content, str) and content:
                    from tamtree_ai.events import emit_token_delta

                    await emit_token_delta(content)
                yield chunk
        if last_usage is not None:
            yield _usage_chunk(last_usage)


def get_chat_model(profile: ModelProfile, router: Router | None = None) -> TamtreeChatModel:
    """The §5.1 entry point: a chat model for one profile. Pass the shared
    Router where one exists (workers build it once from the DB); omitting it
    builds a single-profile Router — fine for one-off calls and tests."""
    return TamtreeChatModel(router=router or build_router([profile]), model=profile.name)


def _never_escalate(_text: str) -> bool:
    """Default judge: every answer is adequate (v1 ships no judge; P6.6)."""
    return False


def _text_of(result: ChatResult) -> str:
    """The first generation's message content as str (empty string if none)."""
    if not result.generations:
        return ""
    content = result.generations[0].message.content
    return content if isinstance(content, str) else ""


class CascadingChatModel(BaseChatModel):
    """Cascade over an ordered list of chat models (one per routed profile,
    P6.6). Non-streaming calls get full cascade: try each model in order,
    escalate to the next on a provider error OR when `should_escalate(text)`
    says the answer is inadequate (the judge seam), accept the first adequate
    answer (or the last if all escalate). Streaming can only fail OVER, never
    escalate on content: once a token has been yielded it cannot be unsent, so
    `_astream`/`_stream` try the next model ONLY when the current one raises
    BEFORE yielding its first chunk — `should_escalate` is never consulted in
    streaming. Records which profile answered + the attempt trail on
    `last_outcome` for the caller's cost/telemetry rollup (streaming outcomes
    carry `result=None`; the chunks already went to the caller).

    `models` is typed `list[BaseChatModel]` so tests (and future adapters) can
    cascade over any chat model; `get_cascading_chat_model` builds
    `TamtreeChatModel`s, one per profile, over a single shared Router.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    models: list[BaseChatModel]
    should_escalate: Callable[[str], bool] = _never_escalate

    # Kwargs bound by `bind_tools` (tools/tool_choice), merged into every call.
    _bound: dict[str, Any] = PrivateAttr(default_factory=dict)
    _last_outcome: CascadeOutcome[BaseChatModel, Any] | None = PrivateAttr(default=None)

    @field_validator("models")
    @classmethod
    def _non_empty(cls, value: list[BaseChatModel]) -> list[BaseChatModel]:
        if not value:
            raise ValueError("CascadingChatModel needs at least one model")
        return value

    @property
    def last_outcome(self) -> CascadeOutcome[BaseChatModel, Any] | None:
        """The attempt trail of the most recent call (None before any call)."""
        return self._last_outcome

    @property
    def _llm_type(self) -> str:
        return "tamtree-cascade"

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {"models": [model._llm_type for model in self.models]}

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool],
        *,
        tool_choice: str | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> Runnable[LanguageModelInput, AIMessage]:
        """Bind tools by storing the formatted kwargs on a copy — they are
        merged into every inner model's request, so each cascade attempt sees
        the same tools (rather than wrapping each inner model in a Runnable
        binding, which would erase its chat-model surface)."""
        formatted = [convert_to_openai_tool(tool) for tool in tools]
        if tool_choice is not None:
            kwargs["tool_choice"] = tool_choice
        bound = self.model_copy()
        bound._bound = {**self._bound, "tools": formatted, **kwargs}
        bound._last_outcome = None
        return cast("Runnable[LanguageModelInput, AIMessage]", bound)

    def _merged(self, kwargs: dict[str, Any]) -> dict[str, Any]:
        return {**self._bound, **kwargs}

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        merged = self._merged(kwargs)
        # Synchronous mirror of `run_cascade` (which is async-only).
        attempts: list[AttemptRecord[BaseChatModel]] = []
        last_error: Exception | None = None
        last_index = len(self.models) - 1
        for index, model in enumerate(self.models):
            try:
                result = model._generate(messages, stop, run_manager, **merged)
            except Exception as error:
                attempts.append(AttemptRecord(model, "error", str(error)))
                last_error = error
                continue
            if index < last_index and self.should_escalate(_text_of(result)):
                attempts.append(AttemptRecord(model, "escalated"))
                continue
            attempts.append(AttemptRecord(model, "accepted"))
            self._last_outcome = CascadeOutcome(result, model, attempts)
            return result
        assert last_error is not None
        raise last_error

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        merged = self._merged(kwargs)

        async def attempt(model: BaseChatModel) -> ChatResult:
            return await model._agenerate(messages, stop, run_manager, **merged)

        try:
            outcome = await run_cascade(
                self.models,
                attempt,
                should_escalate=lambda result: self.should_escalate(_text_of(result)),
            )
        except CascadeExhaustedError as error:
            # Surface the underlying provider error to the caller.
            raise error.last_error from error
        self._last_outcome = outcome
        return outcome.result

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        merged = self._merged(kwargs)
        attempts: list[AttemptRecord[BaseChatModel]] = []
        last_error: Exception | None = None
        for model in self.models:
            stream = iter(model._stream(messages, stop, run_manager, **merged))
            try:
                first = next(stream)
            except StopIteration:
                # An empty stream is a successful (empty) answer, not a failure.
                attempts.append(AttemptRecord(model, "accepted"))
                self._last_outcome = CascadeOutcome(None, model, attempts)
                return
            except Exception as error:
                attempts.append(AttemptRecord(model, "error", str(error)))
                last_error = error
                continue
            attempts.append(AttemptRecord(model, "accepted"))
            self._last_outcome = CascadeOutcome(None, model, attempts)
            yield first
            yield from stream  # past the first chunk, errors propagate
            return
        assert last_error is not None
        raise last_error

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        merged = self._merged(kwargs)
        attempts: list[AttemptRecord[BaseChatModel]] = []
        last_error: Exception | None = None
        for model in self.models:
            stream = model._astream(messages, stop, run_manager, **merged)
            try:
                first = await anext(stream)
            except StopAsyncIteration:
                # An empty stream is a successful (empty) answer, not a failure.
                attempts.append(AttemptRecord(model, "accepted"))
                self._last_outcome = CascadeOutcome(None, model, attempts)
                return
            except Exception as error:
                attempts.append(AttemptRecord(model, "error", str(error)))
                last_error = error
                continue
            attempts.append(AttemptRecord(model, "accepted"))
            self._last_outcome = CascadeOutcome(None, model, attempts)
            yield first
            async for chunk in stream:  # past the first chunk, errors propagate
                yield chunk
            return
        assert last_error is not None
        raise last_error


def get_cascading_chat_model(
    profiles: list[ModelProfile],
    router: Router | None = None,
    *,
    should_escalate: Callable[[str], bool] = _never_escalate,
) -> CascadingChatModel:
    """Build a cascading chat model from an ordered profile list. A single
    shared Router is built across ALL profiles (routed by name) so failover
    reuses connection pools; pass one in where the worker already built it."""
    shared = router or build_router(profiles)
    models: list[BaseChatModel] = [
        TamtreeChatModel(router=shared, model=profile.name) for profile in profiles
    ]
    return CascadingChatModel(models=models, should_escalate=should_escalate)
