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

from tamtree_ai.events import usage_from_message

__all__ = ["MemberUsageMiddleware"]

ReportUsage = Callable[[str, int, int], Awaitable[None]]


class MemberUsageMiddleware(AgentMiddleware[Any, Any, Any]):
    """One instance per member per segment: reports that member's token usage
    to the segment's emitter."""

    def __init__(self, *, member: str, report: ReportUsage) -> None:
        super().__init__()
        self._member = member
        self._report = report

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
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
