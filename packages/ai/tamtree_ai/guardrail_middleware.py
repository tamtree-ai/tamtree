"""P7.1 crew guardrail middleware (WS4 inline tier): every crew LLM call —
lead and members — passes guardrail-in/out as model-call-wrapping middleware
(§5.1 adoption matrix: guardrails are Build, implemented exactly here).

Semantics per the WS4 table:

- **in**: the untrusted messages appended since the previous assistant turn
  (human replies, tool observations) are checked before the model sees them.
  `redact` rewrites the message content for this call; `block` short-circuits
  the call with a refusal message (the injected content never reaches the
  model); `escalate_to_human` parks the run via `interrupt()` (§6.8 — the
  crew surfaces it as `awaiting_human`, the accept-path for "escalation
  parks the run").
- **out**: the assistant reply is checked before it is committed to the
  thread. `redact` rewrites it, `regenerate` re-invokes the model exactly
  once then blocks, `block` replaces the reply with a refusal,
  `escalate_to_human` parks the run.

`interrupt()` re-executes this wrapper on resume (langgraph node-replay
semantics, same as the HiL tool-approval middleware): deterministic local
detectors re-check for free; an escalation raised by an inline-opted judge
re-calls the judge once on resume. Decisions re-emitted on that replay are
an accepted v1 cost, recorded in ROADMAP session notes.
"""

from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware.types import (
    AgentMiddleware,
    ModelRequest,
    ModelResponse,
)
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.types import interrupt
from tamtree_kernel import GuardrailDecision, GuardrailOutcome, GuardrailRunner
from tamtree_plugin_sdk.extensions import GuardrailContext

__all__ = ["GuardrailMiddleware"]

EmitDecision = Callable[[GuardrailDecision], Awaitable[None]]


def _message_text(message: BaseMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        return "\n".join(parts)
    return ""


def _refusal(decision: GuardrailDecision, direction: str) -> str:
    subject = "This request" if direction == "in" else "The reply"
    return (
        f"{subject} was stopped by the {decision.detector!r} guardrail"
        f" ({decision.detail or 'no detail'})."
    )


class GuardrailMiddleware(AgentMiddleware[Any, Any, Any]):
    """One instance per segment, shared by the lead and every member agent
    (the runner and emit sink are segment-scoped, not agent-scoped)."""

    def __init__(
        self,
        *,
        runner: GuardrailRunner,
        workspace_id: str,
        run_id: str,
        emit: EmitDecision,
        judge: Callable[[str, str], Awaitable[str]] | None = None,
    ) -> None:
        super().__init__()
        self._runner = runner
        self._workspace_id = workspace_id
        self._run_id = run_id
        self._emit = emit
        self._judge = judge

    def _ctx(self, direction: str) -> GuardrailContext:
        return GuardrailContext(
            workspace_id=self._workspace_id,
            direction=direction,  # type: ignore[arg-type]
            run_id=self._run_id,
            judge=self._judge,
        )

    async def _check(self, text: str, direction: str) -> GuardrailOutcome:
        outcome = await self._runner.check(text, tier="inline", ctx=self._ctx(direction))
        for decision in outcome.decisions:
            await self._emit(decision)
        return outcome

    async def _check_in(self, request: ModelRequest) -> ModelRequest | AIMessage:
        """Check the messages appended since the last assistant turn. Returns
        the (possibly redacted) request, or a refusal AIMessage that
        short-circuits the model call on a block."""
        messages = list(request.messages)
        changed = False
        for index in range(len(messages) - 1, -1, -1):
            message = messages[index]
            if isinstance(message, AIMessage):
                break  # everything earlier was checked on a previous call
            if not isinstance(message, HumanMessage | ToolMessage):
                continue
            text = _message_text(message)
            if not text:
                continue
            outcome = await self._check(text, "in")
            blocking = outcome.blocking_decision
            if blocking is not None:
                if blocking.action == "escalate_to_human":
                    interrupt(
                        {
                            "kind": "input",
                            "prompt": (
                                "A guardrail escalated this input for review: "
                                f"{blocking.detail or blocking.detector}. Reply to continue."
                            ),
                        }
                    )
                    continue  # human reviewed — proceed with the original
                return AIMessage(content=_refusal(blocking, "in"))
            if outcome.text != text and isinstance(message.content, str):
                messages[index] = message.model_copy(update={"content": outcome.text})
                changed = True
        if changed:
            return request.override(messages=messages)
        return request

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse | AIMessage:
        checked = await self._check_in(request)
        if isinstance(checked, AIMessage):
            return checked
        request = checked
        response = await handler(request)
        for attempt in (0, 1):
            index = next(
                (
                    i
                    for i in range(len(response.result) - 1, -1, -1)
                    if isinstance(response.result[i], AIMessage)
                ),
                None,
            )
            if index is None:
                return response
            message = response.result[index]
            text = _message_text(message)
            if not text:
                return response
            outcome = await self._check(text, "out")
            blocking = outcome.blocking_decision
            if blocking is None:
                if outcome.text != text and isinstance(message.content, str):
                    response.result[index] = message.model_copy(update={"content": outcome.text})
                return response
            if blocking.action == "regenerate":
                if attempt == 0:
                    response = await handler(request)
                    continue
                blocked = blocking.model_copy(update={"action": "block"})
                await self._emit(blocked)
                response.result[index] = message.model_copy(
                    update={"content": _refusal(blocked, "out"), "tool_calls": []}
                )
                return response
            if blocking.action == "escalate_to_human":
                interrupt(
                    {
                        "kind": "input",
                        "prompt": (
                            "A guardrail escalated this reply for review: "
                            f"{blocking.detail or blocking.detector}. Reply to continue."
                        ),
                    }
                )
                return response  # human reviewed — release the reply
            response.result[index] = message.model_copy(
                update={"content": _refusal(blocking, "out"), "tool_calls": []}
            )
            return response
        return response
