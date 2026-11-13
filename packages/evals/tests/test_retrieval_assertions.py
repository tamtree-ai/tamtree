"""knowledge-plugins G1: retrieval-quality assertions.

The ranking metrics are checked against hand-computed values on small ranked
lists; the judged pair against a stub judge, for what they hand it. Both read
the run's recorded retrieval, or one workflow step's chunks with `step`.
"""

import math
from typing import Any, ClassVar

import pytest
from tamtree_evals import (
    AssertionResult,
    EvalContext,
    RetrievedPassage,
    RunResult,
    StepResult,
    evaluate_case,
    parse_assertions,
)
from tamtree_plugin_sdk import JudgeScore


class StubJudge:
    name: ClassVar[str] = "stub"

    def __init__(self, score: float) -> None:
        self._score = score
        self.calls: list[tuple[str, str, str]] = []

    async def score(
        self, rubric: str, input: str, output: str, context: dict[str, Any]
    ) -> JudgeScore:
        self.calls.append((rubric, input, output))
        return JudgeScore(score=self._score, rationale="because")


def _run(*ids: str, docs: dict[str, str] | None = None, answer: str = "") -> RunResult:
    return RunResult(
        output_text=answer,
        retrieved=[
            RetrievedPassage(id=i, text=f"text {i}", document_id=(docs or {}).get(i, f"doc-{i}"))
            for i in ids
        ],
    )


async def _one(
    assertion: dict[str, Any], result: RunResult, ctx: EvalContext | None = None
) -> AssertionResult:
    (parsed,) = parse_assertions([assertion])
    case = await evaluate_case([parsed], result, ctx or EvalContext(), case_input="question?")
    (outcome,) = case.results
    return outcome


async def test_recall_at_k_counts_expected_passages_found_in_the_top_k() -> None:
    result = _run("a", "x", "b", "y", "c")
    half = await _one(
        {"type": "retrieval_recall_at_k", "expected_chunks": ["a", "c", "z"], "k": 3}, result
    )
    assert half.score == pytest.approx(1 / 3) and not half.passed
    full = await _one(
        {"type": "retrieval_recall_at_k", "expected_chunks": ["a", "c"], "k": 5}, result
    )
    assert full.passed and full.score == 1.0


async def test_a_document_id_forgives_rechunking() -> None:
    result = _run("new-1", "new-2", docs={"new-2": "handbook"})
    outcome = await _one(
        {"type": "retrieval_recall_at_k", "expected_documents": ["handbook"]}, result
    )
    assert outcome.passed


async def test_mrr_is_one_over_the_first_relevant_rank() -> None:
    outcome = await _one(
        {"type": "retrieval_mrr", "expected_chunks": ["b"], "k": 5}, _run("x", "y", "b")
    )
    assert outcome.score == pytest.approx(1 / 3) and not outcome.passed  # default min 0.5
    miss = await _one(
        {"type": "retrieval_mrr", "expected_chunks": ["b"], "k": 2}, _run("x", "y", "b")
    )
    assert miss.score == 0.0


async def test_ndcg_rewards_relevant_passages_ranked_high() -> None:
    high = await _one(
        {"type": "retrieval_ndcg", "expected_chunks": ["a", "b"]}, _run("a", "b", "x")
    )
    low = await _one({"type": "retrieval_ndcg", "expected_chunks": ["a", "b"]}, _run("x", "a", "b"))
    assert high.score == pytest.approx(1.0)
    ideal = 1 + 1 / math.log2(3)
    assert low.score == pytest.approx((1 / math.log2(3) + 1 / math.log2(4)) / ideal)


async def test_a_repeat_counts_once_at_its_first_rank() -> None:
    outcome = await _one(
        {"type": "retrieval_recall_at_k", "expected_chunks": ["a", "b"], "k": 2},
        _run("a", "a", "b"),
    )
    assert outcome.passed


async def test_retrieval_with_nothing_retrieved_or_nothing_expected_fails_clearly() -> None:
    empty = await _one({"type": "retrieval_recall_at_k", "expected_chunks": ["a"]}, RunResult())
    assert not empty.passed and "retrieved nothing" in (empty.detail or "")
    unnamed = await _one({"type": "retrieval_mrr"}, _run("a"))
    assert not unnamed.passed and "expected_chunks" in (unnamed.detail or "")


async def test_a_step_names_which_workflow_step_retrieved() -> None:
    result = RunResult(
        steps={
            "search": StepResult(
                status="succeeded",
                ports={
                    "main": [
                        {
                            "json": {
                                "chunks": [
                                    {"id": "a", "text": "A"},
                                    {"id": "ctx", "is_context": True},
                                ]
                            }
                        },
                        {"json": {"chunk_id": "b", "text": "B", "document_id": "d"}},
                    ]
                },
            )
        }
    )
    outcome = await _one(
        {"type": "retrieval_recall_at_k", "expected_chunks": ["a", "b"], "step": "search"}, result
    )
    assert outcome.passed


async def test_context_precision_and_faithfulness_hand_the_judge_what_was_retrieved() -> None:
    judge = StubJudge(4.0)
    ctx = EvalContext(judges={"llm": judge})
    result = _run("a", "b", answer="Refunds take 30 days.")
    precision = await _one({"type": "context_precision"}, result, ctx)
    faithful = await _one({"type": "faithfulness", "threshold": 4.5}, result, ctx)
    assert precision.passed and not faithful.passed
    (_, question, passages), (_, _, with_answer) = judge.calls
    assert question == "question?" and "[1] text a" in passages and "Answer:" not in passages
    assert "Refunds take 30 days." in with_answer


async def test_judged_retrieval_without_a_judge_fails_closed() -> None:
    outcome: AssertionResult = await _one({"type": "faithfulness"}, _run("a"))
    assert not outcome.passed and "no eval judge" in (outcome.detail or "")
