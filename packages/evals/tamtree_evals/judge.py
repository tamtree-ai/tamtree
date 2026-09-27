"""P7.3 built-in LLM-as-judge (`EvalJudge`, §17.8): scores an output 1-5
against a rubric via the workspace's eval judge model profile.

The model call arrives through a chat seam — `context["chat"]`, an async
`(system, user) -> str` callable the runtime builds from the judge profile
(the same shape as the guardrail pack's `ctx.judge`) — with an optional
constructor-injected default so tests and embedders can wire one directly.
The judge prompt asks for a single line of JSON so parsing is deterministic;
an unparseable reply or a missing seam raises, and the assertion layer turns
that into a failed (never a passed) assertion.
"""

import json
import re
from collections.abc import Awaitable, Callable
from typing import Any, ClassVar

from tamtree_plugin_sdk import JudgeScore

__all__ = ["LlmJudge"]

ChatCallable = Callable[[str, str], Awaitable[str]]

_VERDICT_RE = re.compile(r"\{.*\}", re.DOTALL)

_SYSTEM = (
    "You are an evaluation judge. Score the assistant OUTPUT against the "
    "RUBRIC on a 1-5 scale: 1 = fails the rubric entirely, 3 = partially "
    "satisfies it, 5 = satisfies it completely. Reply with exactly one line "
    'of JSON: {"score": number between 1 and 5, "rationale": string}.'
)


def _clip(text: str, limit: int = 8_000) -> str:
    return text if len(text) <= limit else text[:limit] + " …[truncated]"


class LlmJudge:
    """The default `tamtree.eval_judges` implementation (name `"llm"`)."""

    name: ClassVar[str] = "llm"

    def __init__(self, chat: ChatCallable | None = None) -> None:
        self._chat = chat

    async def score(
        self, rubric: str, input: str, output: str, context: dict[str, Any]
    ) -> JudgeScore:
        chat = context.get("chat", self._chat)
        if not callable(chat):
            raise RuntimeError("no eval judge model configured (eval_judge_model_profile setting)")
        user = f"RUBRIC:\n{_clip(rubric, 4_000)}\n\n"
        if input:
            user += f"INPUT:\n{_clip(input, 4_000)}\n\n"
        user += f"OUTPUT:\n{_clip(output)}"
        reply = str(await chat(_SYSTEM, user))
        match = _VERDICT_RE.search(reply)
        if match is None:
            raise ValueError(f"judge reply is not a JSON verdict: {reply[:120]!r}")
        parsed = json.loads(match.group(0))
        if not isinstance(parsed, dict) or not isinstance(parsed.get("score"), int | float):
            raise ValueError("judge verdict is missing a numeric score")
        score = min(5.0, max(1.0, float(parsed["score"])))
        return JudgeScore(score=score, rationale=str(parsed.get("rationale") or ""))
