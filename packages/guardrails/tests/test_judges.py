"""P7.1 async judge detectors — verdict parsing, the skip conditions (no
chunks / no policies), the mandatory-vs-advisory policy split, and the
no-judge-wired error path (which the runner folds into fail-open)."""

import json
from typing import Any

import pytest
from tamtree_guardrails import (
    GroundednessDetector,
    InjectionLlmDetector,
    ModerationDetector,
    PolicyComplianceDetector,
)
from tamtree_kernel import GuardrailRunner
from tamtree_plugin_sdk import GuardrailContext


def _judge(reply: dict[str, Any]) -> Any:
    async def _complete(system: str, user: str) -> str:
        return json.dumps(reply)

    return _complete


def _ctx(judge: Any = None, **config: Any) -> GuardrailContext:
    return GuardrailContext(workspace_id="ws-1", direction="out", config=config, judge=judge)


async def test_moderation_flagged_escalates() -> None:
    verdict = await ModerationDetector().check(
        "output",
        _ctx(_judge({"flagged": True, "category": "harassment", "confidence": 0.9})),
    )
    assert verdict.action == "escalate_to_human"
    assert "harassment" in (verdict.detail or "")
    clean = await ModerationDetector().check("output", _ctx(_judge({"flagged": False})))
    assert clean.action == "allow"


async def test_groundedness_skips_without_chunks_and_blocks_when_ungrounded() -> None:
    detector = GroundednessDetector()
    assert (await detector.check("claim", _ctx(_judge({"grounded": False})))).action == "allow"
    verdict = await detector.check(
        "The moon is cheese.",
        _ctx(
            _judge(
                {
                    "grounded": False,
                    "unsupported_claims": ["moon composition"],
                    "confidence": 0.8,
                }
            ),
            chunks=["The moon is rock."],
        ),
    )
    assert verdict.action == "block"  # workspace rules map this to `flag` (WS4 default)
    assert "moon composition" in (verdict.detail or "")
    grounded = await detector.check(
        "The moon is rock.", _ctx(_judge({"grounded": True}), chunks=["The moon is rock."])
    )
    assert grounded.action == "allow"


async def test_injection_llm_blocks_high_confidence_flags_low() -> None:
    detector = InjectionLlmDetector()
    high = await detector.check(
        "input", _ctx(_judge({"injection": True, "technique": "roleplay", "confidence": 0.9}))
    )
    assert high.action == "block"
    low = await detector.check(
        "input", _ctx(_judge({"injection": True, "technique": "unclear", "confidence": 0.3}))
    )
    assert low.action == "allow" and low.detail is not None


async def test_policy_compliance_mandatory_blocks_advisory_flags() -> None:
    detector = PolicyComplianceDetector()
    policies = [
        {"name": "tone", "content": "Always be polite.", "enforcement": "advisory"},
        {"name": "legal", "content": "Never give legal advice.", "enforcement": "mandatory"},
    ]
    assert (await detector.check("out", _ctx(_judge({"compliant": False})))).action == "allow"

    mandatory = await detector.check(
        "Sue them, you'll win.",
        _ctx(
            _judge({"compliant": False, "violated_policy": 2, "reason": "legal advice"}),
            policies=policies,
        ),
    )
    assert mandatory.action == "block"
    assert "legal" in (mandatory.detail or "")

    advisory = await detector.check(
        "Whatever.",
        _ctx(
            _judge({"compliant": False, "violated_policy": 1, "reason": "rude"}),
            policies=policies,
        ),
    )
    assert advisory.action == "allow" and advisory.detail is not None  # event, never blocks

    compliant = await detector.check(
        "Happy to help!", _ctx(_judge({"compliant": True}), policies=policies)
    )
    assert compliant.action == "allow" and compliant.detail is None


async def test_no_judge_wired_raises_and_runner_fails_open() -> None:
    with pytest.raises(RuntimeError, match="guardrail_model_profile"):
        await ModerationDetector().check("output", _ctx(judge=None))
    runner = GuardrailRunner({"moderation": ModerationDetector()})
    outcome = await runner.check("output", tier="async", ctx=_ctx(judge=None))
    assert outcome.action == "allow"
    assert outcome.decisions[0].error is True  # fail-open warning event


async def test_unparseable_judge_reply_is_a_detector_error() -> None:
    async def _garbage(system: str, user: str) -> str:
        return "I refuse to answer in JSON."

    with pytest.raises(ValueError, match="JSON verdict"):
        await ModerationDetector().check("output", _ctx(judge=_garbage))


async def test_cited_claims_are_checked_against_the_passage_they_cite() -> None:
    """knowledge-plugins G3: each source is shown under its own `[n]`, and a
    claim its citation does not support blocks with the claim and the number."""
    seen: list[str] = []

    async def judge(system: str, user: str) -> str:
        seen.append(user)
        return json.dumps(
            {
                "grounded": False,
                "miscited": [{"claim": "Refunds take 90 days", "cited": [2]}],
                "unsupported_claims": [],
                "confidence": 0.9,
            }
        )

    citations = [
        {"n": 1, "chunk_id": "a", "text": "Shipping is free above fifty dollars."},
        {"n": 2, "chunk_id": "b", "text": "Refunds take thirty days."},
    ]
    verdict = await GroundednessDetector().check(
        "Shipping is free [1]. Refunds take 90 days [2].",
        _ctx(judge, citations=citations, chunks=["ignored when citations are present"]),
    )
    assert verdict.action == "block"
    assert "Refunds take 90 days" in (verdict.detail or "") and "[2]" in (verdict.detail or "")
    (sent,) = seen
    assert "[2] Refunds take thirty days." in sent and "ignored" not in sent


async def test_well_cited_answers_pass() -> None:
    verdict = await GroundednessDetector().check(
        "Refunds take thirty days [1].",
        _ctx(
            _judge({"grounded": True, "miscited": [], "unsupported_claims": []}),
            citations=[{"n": 1, "text": "Refunds take thirty days."}],
        ),
    )
    assert verdict.action == "allow"
