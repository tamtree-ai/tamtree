"""P7.3 LLM-as-judge tests: verdict parsing, clamping, the chat seam
(constructor default + per-call context override), the sdk contract base,
and entry-point registration of the pack."""

import pytest
from tamtree_evals import JUDGES, LlmJudge
from tamtree_evals.judge import ChatCallable
from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk.testing import EvalJudgeContract


def _chat_returning(reply: str) -> ChatCallable:
    async def chat(system: str, user: str) -> str:
        return reply

    return chat


async def test_scores_from_json_verdict() -> None:
    judge = LlmJudge(_chat_returning('{"score": 4, "rationale": "clear and polite"}'))
    verdict = await judge.score("Be polite.", "hi", "hello there", {})
    assert verdict.score == 4.0
    assert verdict.rationale == "clear and polite"


async def test_clamps_score_into_1_to_5() -> None:
    low = await LlmJudge(_chat_returning('{"score": 0, "rationale": "r"}')).score("r", "", "o", {})
    high = await LlmJudge(_chat_returning('{"score": 9, "rationale": "r"}')).score("r", "", "o", {})
    assert low.score == 1.0
    assert high.score == 5.0


async def test_context_chat_overrides_constructor_seam() -> None:
    judge = LlmJudge(_chat_returning('{"score": 1, "rationale": "default"}'))
    verdict = await judge.score(
        "r", "", "o", {"chat": _chat_returning('{"score": 5, "rationale": "override"}')}
    )
    assert verdict.score == 5.0 and verdict.rationale == "override"


async def test_prompt_carries_rubric_input_and_output() -> None:
    seen: list[str] = []

    async def chat(system: str, user: str) -> str:
        seen.append(user)
        return '{"score": 3, "rationale": "r"}'

    await LlmJudge(chat).score("the rubric", "the input", "the output", {})
    assert "the rubric" in seen[0] and "the input" in seen[0] and "the output" in seen[0]


async def test_no_chat_seam_raises() -> None:
    with pytest.raises(RuntimeError, match="eval_judge_model_profile"):
        await LlmJudge().score("r", "", "o", {})


async def test_unparseable_reply_raises() -> None:
    with pytest.raises(ValueError, match="not a JSON verdict"):
        await LlmJudge(_chat_returning("a five, I think")).score("r", "", "o", {})
    with pytest.raises(ValueError, match="numeric score"):
        await LlmJudge(_chat_returning('{"rationale": "no score"}')).score("r", "", "o", {})


class TestLlmJudgeContract(EvalJudgeContract):
    def make_judge(self) -> LlmJudge:
        return LlmJudge(_chat_returning('{"score": 4, "rationale": "meets the rubric"}'))


def test_pack_registers_llm_judge_via_entry_point() -> None:
    assert [judge.name for judge in JUDGES] == ["llm"]
    registry = PluginRegistry()
    registry.discover()
    assert "llm" in registry.judges()
    assert "tamtree-evals" in registry.plugins()
