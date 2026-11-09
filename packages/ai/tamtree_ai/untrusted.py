"""Stricter approval once an agent has read outside content (crew-essentials CE5).

Prompt injection through a fetched page or a search result cannot be fully
prevented, so this limits what a hijacked agent can do (OWASP Agentic 2026,
ASI01 goal hijack). Once a segment has received output from a tool marked
`untrusted_source`, every later side-effecting call parks on approval, even on
a trusted channel where the §6.8 gate does not apply, unless that attachment
is `allow_autonomous`.

Two pieces:

- `UntrustedContentMiddleware` sets `untrusted_read` in the agent's graph
  state the first time it sees such a result. It is a checkpointed private
  field, so it survives a resume and carries across segments of the same
  conversation, and it is never cleared. It checks before each model call,
  ahead of summarization, so the evidence is seen before it can be compacted
  away.
- `untrusted_gate` is a `HumanInTheLoopMiddleware` whose `when` predicate
  reads that flag, so it parks only after the agent has read outside content.

A member's reading taints the lead too. Members run inside the lead's `task`
call with their own short-lived state, so a member that reads outside content
records its delegation in the segment's `UntrustedLedger`, and the lead marks
itself when that delegation's result comes back: what the member returns was
written after reading the content.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, NotRequired

from langchain.agents.middleware import HumanInTheLoopMiddleware, InterruptOnConfig
from langchain.agents.middleware.types import AgentMiddleware, AgentState, PrivateStateAttr
from langchain_core.messages import ToolMessage
from langgraph.runtime import Runtime
from tamtree_plugin_sdk.tools import ToolSpec

from tamtree_ai.events import current_delegation

__all__ = [
    "UNTRUSTED_APPROVAL_REASON",
    "UntrustedContentMiddleware",
    "UntrustedLedger",
    "untrusted_gate",
]

UNTRUSTED_APPROVAL_REASON = "This agent read content from the web earlier in this run."

#: The lead's delegation tool (deepagents' `SubAgentMiddleware`).
_TASK_TOOL = "task"


class UntrustedState(AgentState[Any]):
    # OR-reduced: in step mode each parallel `task` resume whose member read
    # outside content writes it in the same superstep, and a plain key takes
    # one write per step (`InvalidUpdateError`, hosted 2026-11-09). The reducer
    # must be the last metadata item for LangGraph to find it.
    untrusted_read: NotRequired[Annotated[bool, PrivateStateAttr, operator.or_]]


class UntrustedLedger:
    """The delegations, by the lead's `task` tool call id, whose member read
    outside content. One per segment, shared by the lead and every member."""

    def __init__(self) -> None:
        self.delegations: set[str] = set()


class UntrustedContentMiddleware(AgentMiddleware[UntrustedState, Any, Any]):
    """Sets `untrusted_read` once this agent has read outside content."""

    state_schema = UntrustedState

    def __init__(self, *, untrusted_tools: set[str], ledger: UntrustedLedger) -> None:
        super().__init__()
        self._untrusted = frozenset(untrusted_tools)
        self._ledger = ledger

    def _read(self, message: object) -> bool:
        if not isinstance(message, ToolMessage) or message.status == "error":
            return False
        if message.name in self._untrusted:
            return True
        return message.name == _TASK_TOOL and message.tool_call_id in self._ledger.delegations

    def before_model(self, state: UntrustedState, runtime: Runtime[Any]) -> dict[str, Any] | None:
        tainted = bool(state.get("untrusted_read")) or any(
            self._read(message) for message in state.get("messages", [])
        )
        if not tainted:
            return None
        # Inside a member: tell the lead, whose `task` result this becomes.
        delegation = current_delegation()
        if delegation is not None:
            self._ledger.delegations.add(delegation.delegation_id)
        return None if state.get("untrusted_read") else {"untrusted_read": True}

    async def abefore_model(
        self, state: UntrustedState, runtime: Runtime[Any]
    ) -> dict[str, Any] | None:
        return self.before_model(state, runtime)


def _after_untrusted_read(request: Any) -> bool:
    return bool(request.state.get("untrusted_read"))


def untrusted_gate(specs: list[ToolSpec]) -> HumanInTheLoopMiddleware | None:
    """The approval gate for side-effecting calls after an untrusted read: the
    same tools the §6.8 gate covers (`allow_autonomous` opts one out), parked
    only once `untrusted_read` is set. None when nothing could be gated."""
    gated: dict[str, bool | InterruptOnConfig] = {
        spec.id: InterruptOnConfig(
            allowed_decisions=["approve", "edit", "reject", "respond"],
            description=f"{UNTRUSTED_APPROVAL_REASON} Approve running {spec.id}?",
            when=_after_untrusted_read,
        )
        for spec in specs
        if spec.side_effecting and not spec.allow_autonomous
    }
    return HumanInTheLoopMiddleware(interrupt_on=gated) if gated else None
