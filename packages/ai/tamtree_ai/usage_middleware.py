"""T4 per-member usage capture: the only seam that can see a crew member's
model spend.

A member runs as a `SubAgentMiddleware` subagent (`harness.py`), which means
its graph executes **inside** the lead's `task` tool call. The lead is driven
with `astream(stream_mode="updates")`, under which a subagent's `AIMessage`s
never surface — `map_stream_chunk` only ever sees the lead's own messages and
the resulting `ToolMessage`. So member spend is not mis-attributed by the
stream; it is invisible to it, and no amount of work on the stream side can
recover it.

Model-call-wrapping middleware can, because it runs inside the member's own
agent. `MemberUsageMiddleware` is appended **last** to each member's middleware
list — innermost, closest to the model — so it counts every call the member
actually makes, including the second one a guardrail `regenerate` provokes
(both were paid for).

Two months of lost crew spend came down to nobody being able to tell "spent
nothing" from "lost the record", so this reports every call, `(0, 0)` included;
`CrewEventEmitter` keeps the call count next to the tokens and the harness
warns when they disagree.
"""

from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware.types import (
    AgentMiddleware,
    ModelRequest,
    ModelResponse,
)
from langchain_core.messages import AIMessage
from langchain_core.messages.utils import count_tokens_approximately
from tamtree_kernel.pricing import step_cost_usd

from tamtree_ai.events import usage_from_message

__all__ = [
    "COST_CAP_REPLY",
    "RESERVED_OUTPUT_TOKENS",
    "CostReservationMiddleware",
    "MemberUsageMiddleware",
    "estimate_call_usd",
]

ReportUsage = Callable[[str, int, int], Awaitable[None]]

#: CE13: what a member answers instead of calling its model once the run is
#: over its cost cap. It ends the member's loop, so the delegation returns and
#: the segment stops at the lead's next superstep rather than after however
#: long the member would otherwise have kept going.
COST_CAP_REPLY = "Stopped: this run reached its cost limit."


class MemberUsageMiddleware(AgentMiddleware[Any, Any, Any]):
    """One instance per member per segment: reports that member's token usage
    to the segment's emitter."""

    def __init__(
        self,
        *,
        member: str,
        report: ReportUsage,
        over_budget: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__()
        self._member = member
        self._report = report
        self._over_budget = over_budget

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        if self._over_budget is not None and self._over_budget():
            return ModelResponse(result=[AIMessage(content=COST_CAP_REPLY)])
        response = await handler(request)
        tokens_in = 0
        tokens_out = 0
        for message in response.result:
            if isinstance(message, AIMessage):
                delta_in, delta_out = usage_from_message(message)
                tokens_in += delta_in
                tokens_out += delta_out
        await self._report(self._member, tokens_in, tokens_out)
        return response


#: Crew step mode S4d: the output a reservation allows for one call. Profiles
#: carry no output limit, so this is the allowance (ADR L8, estimate E-a).
RESERVED_OUTPUT_TOKENS = 4096

Reserve = Callable[[float], Awaitable[bool]]


def estimate_call_usd(request: ModelRequest, rates: dict[str, Any] | None) -> float:
    """S4d: what one call may cost: the prompt's tokens (approximate) at the
    input rate, plus `RESERVED_OUTPUT_TOKENS` at the output rate. An unpriced
    model reserves nothing, so the cap still holds for the spend recorded."""
    if rates is None:
        return 0.0
    messages = list(request.messages)
    if request.system_message is not None:
        messages.insert(0, request.system_message)
    return float(
        step_cost_usd(
            count_tokens_approximately(messages),
            RESERVED_OUTPUT_TOKENS,
            input_per_1k=rates["input_per_1k"],
            output_per_1k=rates["output_per_1k"],
        )
    )


class CostReservationMiddleware(AgentMiddleware[Any, Any, Any]):
    """Crew step mode S4d: before each model call, reserve its estimate
    against the run's cost cap (`reserve`, the activity's atomic store call).
    A step's calls share one reservation, which grows with each: a guardrail
    `regenerate` is a second call of the same step. Refused, the call is not
    made: the agent reads `COST_CAP_REPLY`, and `refuse` stops the step as the
    cap does today (`over_cost_budget`). Innermost, beside the model."""

    def __init__(
        self,
        *,
        reserve: Reserve,
        rates: Callable[[], dict[str, Any] | None],
        refuse: Callable[[], None],
    ) -> None:
        super().__init__()
        self._reserve = reserve
        self._rates = rates
        self._refuse = refuse
        self._held = 0.0

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        total = self._held + estimate_call_usd(request, self._rates())
        if not await self._reserve(total):
            self._refuse()
            return ModelResponse(result=[AIMessage(content=COST_CAP_REPLY)])
        self._held = total
        return await handler(request)
