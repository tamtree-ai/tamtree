"""§17.4 crew harness event adapter (P4.6).

Maps LangGraph `astream` chunks to `RunEvent`s and fans them out through a
plain callback seam — the harness never imports Redis (§20.2 rule 3).

Token deltas ride a `ContextVar` sink wired for the segment's duration so
the harness can keep `stream_mode="updates"` (interrupt-safe) while models
stream through `_astream`.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from contextvars import ContextVar, Token
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal, Protocol, runtime_checkable

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from tamtree_sdk.events import (
    ActEvent,
    AwaitingHumanEvent,
    GuardrailEvent,
    ObserveEvent,
    RunEvent,
    ThinkEvent,
    TokenEvent,
    UsageEvent,
)
from tamtree_sdk.pricing import step_cost_usd

__all__ = [
    "CrewEventEmitter",
    "EventSink",
    "map_stream_chunk",
    "reset_token_sink",
    "set_token_sink",
]

_CREW_STEP_ID = "crew"
_WRITE_TODOS = "write_todos"
_DELEGATE_TOOL = "task"
_OBSERVE_MAX = 500

TokenSink = Callable[[str], Awaitable[None]]
_token_sink: ContextVar[TokenSink | None] = ContextVar("crew_token_sink", default=None)


def set_token_sink(sink: TokenSink | None) -> Token[TokenSink | None]:
    return _token_sink.set(sink)


def reset_token_sink(token: Token[TokenSink | None]) -> None:
    _token_sink.reset(token)


async def emit_token_delta(delta: str) -> None:
    """Called from model `_astream` implementations during a crew segment."""
    sink = _token_sink.get()
    if sink is not None and delta:
        await sink(delta)


_CREW_STEP_ID = "crew"
_WRITE_TODOS = "write_todos"
_DELEGATE_TOOL = "task"
_OBSERVE_MAX = 500


@runtime_checkable
class EventSink(Protocol):
    """Minimal publish seam — wired to `EventPublisher` at worker boot, whose
    signature it must mirror: `workspace_id` is required because the persisting
    sink (OB-T1) writes an RLS-scoped `run_events` row and a `RunEvent` carries
    only its `run_id`."""

    async def publish(self, event: RunEvent, *, workspace_id: str) -> str: ...

    async def publish_token(self, event: TokenEvent) -> None: ...


def _now() -> datetime:
    return datetime.now(UTC)


def _usage_from_message(message: BaseMessage) -> tuple[int, int]:
    usage = getattr(message, "usage_metadata", None)
    if usage is None:
        return 0, 0
    tokens_in = int(getattr(usage, "input_tokens", 0) or 0)
    tokens_out = int(getattr(usage, "output_tokens", 0) or 0)
    return tokens_in, tokens_out


def _observe_summary(content: Any) -> str:
    text = content if isinstance(content, str) else json.dumps(content, default=str)
    if len(text) <= _OBSERVE_MAX:
        return text
    return text[: _OBSERVE_MAX - 1] + "…"


class CrewEventEmitter:
    """Stateful per-segment emitter: tracks iteration and cumulative usage.

    `rates` is the lead profile's `model_pricing` row as
    `{"input_per_1k": Decimal, "output_per_1k": Decimal}` (P4.9) — member
    calls price at the lead's rate in v1. None leaves cost at 0."""

    def __init__(
        self,
        *,
        run_id: str,
        workspace_id: str,
        sink: EventSink | None,
        rates: dict[str, Decimal] | None = None,
    ) -> None:
        self._run_id = run_id
        self._workspace_id = workspace_id
        self._sink = sink
        self._rates = rates
        self._iteration = 0
        self._tokens_in = 0
        self._tokens_out = 0
        self._streamed_this_turn = False
        # CW5: `task` tool_call_id -> member name, so the member's returned
        # result (the ToolMessage for that call) is attributed to the member.
        self._member_by_call: dict[str, str] = {}

    @property
    def tokens_in(self) -> int:
        return self._tokens_in

    @property
    def tokens_out(self) -> int:
        return self._tokens_out

    @property
    def cost_usd(self) -> Decimal:
        """Cumulative segment cost at the configured rates (P4.9)."""
        if self._rates is None or not (self._tokens_in or self._tokens_out):
            return Decimal(0)
        return step_cost_usd(
            self._tokens_in,
            self._tokens_out,
            input_per_1k=self._rates["input_per_1k"],
            output_per_1k=self._rates["output_per_1k"],
        )

    async def _publish(self, event: RunEvent) -> None:
        if self._sink is None:
            return
        await self._sink.publish(event, workspace_id=self._workspace_id)

    async def _publish_token(self, event: TokenEvent) -> None:
        if self._sink is None:
            return
        await self._sink.publish_token(event)

    async def on_ai_message(self, message: AIMessage) -> None:
        self._iteration += 1
        content = message.content
        if isinstance(content, str) and content and not self._streamed_this_turn:
            await self.on_token_delta(content)
        self._streamed_this_turn = False
        tokens_in, tokens_out = _usage_from_message(message)
        if tokens_in or tokens_out:
            self._tokens_in += tokens_in
            self._tokens_out += tokens_out
            await self._publish(
                UsageEvent(
                    run_id=self._run_id,
                    seq=0,
                    ts=_now(),
                    tokens_in=self._tokens_in,
                    tokens_out=self._tokens_out,
                    cost_usd=float(self.cost_usd),
                )
            )
        for call in message.tool_calls or []:
            name = str(call.get("name", ""))
            if name == _WRITE_TODOS:
                todos = call.get("args", {}).get("todos", [])
                summary = json.dumps(todos, default=str) if todos else "updated todos"
                await self._publish(
                    ThinkEvent(
                        run_id=self._run_id,
                        seq=0,
                        ts=_now(),
                        iteration=self._iteration,
                        summary=summary,
                    )
                )
                continue
            act_type: Literal["tool", "delegate"] = "delegate" if name == _DELEGATE_TOOL else "tool"
            target = (
                str(call.get("args", {}).get("subagent_type", name))
                if act_type == "delegate"
                else name
            )
            if act_type == "delegate":
                call_id = call.get("id")
                if isinstance(call_id, str) and call_id:
                    # Attribute this delegation's returned result (CW5).
                    self._member_by_call[call_id] = target
            await self._publish(
                ActEvent(
                    run_id=self._run_id,
                    seq=0,
                    ts=_now(),
                    iteration=self._iteration,
                    act_type=act_type,
                    target=target,
                )
            )

    async def on_tool_message(self, message: ToolMessage) -> None:
        # CW5: a `task` result is the member's returned work — attribute it.
        # (The member's internal token/act/think events run inside the
        # subagent subgraph and don't surface to the parent `stream_mode=
        # "updates"` stream, so per-member attribution is at delegation +
        # result granularity in v1; see the harness module docstring.)
        member = self._member_by_call.get(str(getattr(message, "tool_call_id", "")))
        await self._publish(
            ObserveEvent(
                run_id=self._run_id,
                seq=0,
                ts=_now(),
                iteration=self._iteration,
                summary=_observe_summary(message.content),
                member=member,
            )
        )

    async def on_token_delta(self, delta: str) -> None:
        if not delta:
            return
        self._streamed_this_turn = True
        await self._publish_token(
            TokenEvent(
                run_id=self._run_id,
                seq=0,
                ts=_now(),
                step_id=_CREW_STEP_ID,
                delta=delta,
            )
        )

    async def on_awaiting_human(
        self, *, kind: str, prompt: str, payload: dict[str, Any] | None
    ) -> None:
        await self._publish(
            AwaitingHumanEvent(
                run_id=self._run_id,
                seq=0,
                ts=_now(),
                kind=kind,  # type: ignore[arg-type]
                prompt=prompt,
                payload=payload,
            )
        )

    async def on_guardrail(self, *, rule: str, action: str, detail: str | None) -> None:
        """P7.1 WS4: one guardrail decision from the crew middleware — the
        §17.4 `guardrail` event (inline badge on the affected step)."""
        await self._publish(
            GuardrailEvent(
                run_id=self._run_id,
                seq=0,
                ts=_now(),
                rule=rule,
                action=action,
                detail=detail,
            )
        )


async def map_stream_chunk(
    emitter: CrewEventEmitter,
    chunk: Any,
    *,
    on_interrupt: Callable[[], Awaitable[None]] | None = None,
) -> bool:
    """Map one `astream` updates chunk. Returns True when interrupted."""
    update = chunk
    if not isinstance(update, dict):
        return False
    if "__interrupt__" in update:
        if on_interrupt is not None:
            await on_interrupt()
        return True

    for node_payload in update.values():
        if not isinstance(node_payload, dict):
            continue
        messages = node_payload.get("messages")
        if not isinstance(messages, list):
            continue
        for message in messages:
            if isinstance(message, AIMessage):
                await emitter.on_ai_message(message)
            elif isinstance(message, ToolMessage):
                await emitter.on_tool_message(message)
    return False
