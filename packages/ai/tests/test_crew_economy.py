"""Crew economy and hardening P0.4: the measuring scenario.

One scripted crew turn, run through the step path as `CrewWorkflow` drives
it (`_drive`), with what every model call was shown recorded so the context
work (B1, B2, B3) can be measured against it:

- the lead sends four members out at once;
- each member makes twenty tool calls, one per step, each returning about
  8 KB of text no other call returns, and then replies with about 4 KB;
- the lead sends two members out again (new delegations, new threads);
- the lead answers with a structured object.

The test fixes its own numbers so that a product default moving (O1, O2)
cannot move the scenario: the crew's `context_budgeter` is set here, and the
driver's member loop allows more steps than the scenario takes.

What is asserted today is only that the turn completes and that the answer
carries something from every member's reply, which the scripted lead can
only write from what it was actually shown. Sizes are printed (run with
`-s`); the context tasks add their assertions on top of `Measured`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field, PrivateAttr
from tests.test_harness import _drive, _noop_heartbeat, _runner, _segment, crew_flow

MEMBERS = ("alpha", "beta", "gamma", "delta")
SECOND_ROUND = ("alpha", "beta")
CALLS_PER_MEMBER = 20
PAGE_BYTES = 8 * 1024
REPLY_BYTES = 4 * 1024

#: What the scenario's crew sets for itself (O6): summarise from 8,000 tokens
#: and keep the last 6 messages (three turns).
BUDGETER: dict[str, Any] = {"keep_recent_turns": 3, "summarize_at_tokens": 8_000}

_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"brief": {"type": "string"}, "members": {"type": "integer"}},
    "required": ["brief"],
}


def _filler(stem: str, size: int) -> str:
    """`size` characters of text that only `stem` produces, so content read
    from the wrong call cannot pass for the right one."""
    words: list[str] = []
    length = 0
    index = 0
    while length < size:
        word = f"{stem}w{index}"
        words.append(word)
        length += len(word) + 1
        index += 1
    return " ".join(words)[:size]


def page_text(member: str, round_: int, n: int) -> str:
    stem = f"PAGE-{member}-r{round_}-n{n}"
    return f"{stem}: " + _filler(stem, PAGE_BYTES)


@dataclass
class Call:
    agent: str  # "lead", "<member>#r<round>", or "summariser"
    ordinal: int  # 1-based, per agent
    tokens: int  # `count_tokens_approximately` of the messages shown


@dataclass
class Measured:
    calls: list[Call] = field(default_factory=list)

    def of(self, agent: str) -> list[Call]:
        return [call for call in self.calls if call.agent == agent]

    @property
    def total(self) -> int:
        return sum(call.tokens for call in self.calls)

    def agents(self) -> list[str]:
        return list(dict.fromkeys(call.agent for call in self.calls))

    def report(self) -> str:
        lines = [f"total prompt tokens: {self.total}"]
        for agent in self.agents():
            calls = self.of(agent)
            line = f"{agent}: {len(calls)} calls, {sum(c.tokens for c in calls)} tokens"
            if agent not in ("lead", "summariser") and len(calls) >= 3:
                line += f", third call {calls[2].tokens}, last call {calls[-1].tokens}"
            lines.append(line)
        return "\n".join(lines)


class ScenarioModel(BaseChatModel):
    """The whole crew from one model, routed by the caller's system message:
    a member's carries `MEMBER-<NAME>`, the lead's carries none, and a call
    with no system message at all is a summariser's (deepagents sends the
    summary prompt alone). Members keep their place in their own counter,
    not by counting messages, so a thread that has been summarised still
    makes exactly twenty calls."""

    measured: Measured = Field(default_factory=Measured)
    _lead_calls: int = PrivateAttr(default=0)
    _rounds: dict[str, int] = PrivateAttr(default_factory=dict)
    _made: dict[str, int] = PrivateAttr(default_factory=dict)

    @property
    def _llm_type(self) -> str:
        return "tamtree-economy-scenario"

    def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
        return self.bind(**kwargs)

    def _generate(self, messages: list[Any], *a: Any, **k: Any) -> Any:  # pragma: no cover
        raise NotImplementedError("ScenarioModel is async-only")

    @staticmethod
    def _member(messages: list[BaseMessage]) -> str | None:
        system = next((m for m in messages if isinstance(m, SystemMessage)), None)
        if system is None:
            return "summariser"
        found = re.search(r"MEMBER-([A-Z]+)", str(system.content))
        return found.group(1).lower() if found else None

    def _record(self, agent: str, messages: list[BaseMessage]) -> None:
        ordinal = len(self.measured.of(agent)) + 1
        self.measured.calls.append(Call(agent, ordinal, count_tokens_approximately(messages)))

    async def _agenerate(self, messages: list[Any], *a: Any, **k: Any) -> Any:
        member = self._member(messages)
        if member == "summariser":
            self._record("summariser", messages)
            message = AIMessage(content="Summary of the earlier work.")
        elif member is None:
            self._record("lead", messages)
            message = self._lead(messages)
        else:
            message = self._member_step(member, messages)
        return ChatResult(generations=[ChatGeneration(message=message)])

    def _lead(self, messages: list[BaseMessage]) -> AIMessage:
        self._lead_calls += 1
        if self._lead_calls == 1:
            return _delegate(MEMBERS, round_=1)
        if self._lead_calls == 2:
            return _delegate(SECOND_ROUND, round_=2)
        # The brief is written from what the lead was shown: every finding
        # that came back in a `task` result.
        shown = " ".join(str(m.content) for m in messages if isinstance(m, ToolMessage))
        findings = sorted(set(re.findall(r"FINDING-[a-z]+-r\d \(last read [^)]*\)", shown)))
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "final_answer",
                    "args": {"brief": "Findings: " + ", ".join(findings), "members": len(findings)},
                    "id": "call-answer",
                }
            ],
        )

    def _member_step(self, member: str, messages: list[BaseMessage]) -> AIMessage:
        made = self._made.get(member, 0)
        if made == 0:
            self._rounds[member] = self._rounds.get(member, 0) + 1
        round_ = self._rounds[member]
        self._record(f"{member}#r{round_}", messages)
        if made < CALLS_PER_MEMBER:
            self._made[member] = made + 1
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "fetch",
                        "args": {"input": {"member": member, "round": round_, "n": made + 1}},
                        "id": f"call-{member}-r{round_}-{made + 1}",
                    }
                ],
            )
        self._made[member] = 0
        last = next((m for m in reversed(messages) if isinstance(m, ToolMessage)), None)
        seen = re.search(r"PAGE-[a-z]+-r\d+-n\d+", str(last.content) if last else "")
        stem = f"FINDING-{member}-r{round_}"
        opening = f"{stem} (last read {seen.group(0) if seen else 'nothing'}): "
        return AIMessage(content=opening + _filler(stem, REPLY_BYTES))


def _delegate(members: tuple[str, ...], *, round_: int) -> AIMessage:
    return AIMessage(
        content=f"Round {round_}.",
        tool_calls=[
            {
                "name": "task",
                "args": {"description": f"Research part {member}.", "subagent_type": member},
                "id": f"call-task-{member}-r{round_}",
            }
            for member in members
        ],
    )


class PageTools:
    """A tool runtime whose `fetch` returns the page for the input it got."""

    def __init__(self) -> None:
        self.fetched: list[tuple[str, int, int]] = []

    async def execute(
        self,
        tool: Any,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: Any,
        binary_store: Any = None,
    ) -> Any:
        from tamtree_plugin_sdk.tools import ToolResult

        member, round_, n = str(input["member"]), int(input["round"]), int(input["n"])
        self.fetched.append((member, round_, n))
        return ToolResult(
            ok=True, output={"page": page_text(member, round_, n)}, error=None, duration_ms=1
        )


def scenario_flow(budgeter: dict[str, Any] | None = None) -> Any:
    tools = [{"id": "fetch", "kind": "native", "side_effecting": False}]
    return crew_flow(
        instructions="You lead the research.",
        members=[
            {
                "name": member,
                "description": f"Researches part {member}.",
                "instructions": f"You are MEMBER-{member.upper()}.",
                "tools": tools,
            }
            for member in MEMBERS
        ],
        output_schema=_SCHEMA,
        context_budgeter=BUDGETER if budgeter is None else budgeter,
    )


async def run_scenario(
    budgeter: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], Measured, PageTools]:
    model = ScenarioModel()
    tools = PageTools()
    runner, _ = _runner(model, scenario_flow(budgeter), tool_runtime=tools)
    result = await _drive(
        runner,
        _segment(resume_value="go", input_message_id="msg-1", output_schema=_SCHEMA),
        heartbeat=_noop_heartbeat,
    )
    return result, model.measured, tools


async def test_the_measuring_scenario_completes_and_the_answer_names_every_member() -> None:
    result, measured, tools = await run_scenario()
    print("\n" + measured.report())

    assert result["kind"] == "final_answer"
    brief = str((result.get("structured") or {}).get("brief"))
    rounds = [(m, 1) for m in MEMBERS] + [(m, 2) for m in SECOND_ROUND]
    for member, round_ in rounds:
        # The member's reply reached the lead, and the member read its own
        # last page: the reply names it.
        finding = f"FINDING-{member}-r{round_} (last read PAGE-{member}-r{round_}-n20)"
        assert finding in brief, f"the answer lost {finding}: {brief}"
        assert len(measured.of(f"{member}#r{round_}")) == CALLS_PER_MEMBER + 1
    # Every member made all its calls, each once.
    assert sorted(tools.fetched) == sorted(
        (m, r, n) for m, r in rounds for n in range(1, CALLS_PER_MEMBER + 1)
    )


#: P0.4's numbers on `main` @ `84e0e7f3`, before any context work.
BASELINE_TOTAL = 2_681_132
BASELINE_MEMBER = 444_500


async def test_criterion_2_a_member_s_last_call_is_at_most_twice_its_third() -> None:
    """Crew economy B1 + B3, criterion 2: with the crew's own trigger
    (8,000 tokens here) a member's thread stops growing call by call. Measured
    2026-11-11: total 1,080,588 (summary calls 315,870 of it); each member
    ~125,000 over 21 calls, third call 4,380, last 6,568. The lead's largest
    call is 7,912, under the trigger, so the lead is not summarised here."""
    _, measured, _ = await run_scenario()
    rounds = [f"{m}#r1" for m in MEMBERS] + [f"{m}#r2" for m in SECOND_ROUND]
    for agent in rounds:
        calls = measured.of(agent)
        assert calls[-1].tokens <= 2 * calls[2].tokens, (agent, calls[2], calls[-1])
        assert sum(c.tokens for c in calls) < BASELINE_MEMBER // 2, agent
    assert measured.of("summariser"), "no thread was summarised"
    assert measured.total < BASELINE_TOTAL // 2
