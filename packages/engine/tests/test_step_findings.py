"""function-error-reporting B2: what a persisted step-findings record holds.

The storage cap and the `None`-means-never-reported rule, as
`test_step_logs.py` asks of `logs`. The drain onto the step row is exercised
by the lifecycle suite.
"""

from tamtree_engine.models import (
    MAX_FINDING_AT_BYTES,
    MAX_FINDING_MESSAGE,
    MAX_FINDINGS,
    capped_findings,
)


def test_never_reported_is_not_found_nothing() -> None:
    assert capped_findings(None) is None
    assert capped_findings([]) == []


def test_errors_come_first_and_keep_their_order() -> None:
    findings = [
        {"level": "info", "message": "i1"},
        {"level": "error", "message": "e1"},
        {"level": "warning", "message": "w1"},
        {"level": "error", "message": "e2"},
    ]
    assert [f["message"] for f in capped_findings(findings) or []] == ["e1", "e2", "w1", "i1"]


def test_over_the_count_drops_the_least_severe_and_says_how_many() -> None:
    findings = [{"level": "info", "message": f"i{n}"} for n in range(MAX_FINDINGS + 5)]
    findings.append({"level": "error", "message": "the one that matters"})
    capped = capped_findings(findings)
    assert capped is not None
    assert capped[0]["message"] == "the one that matters"
    assert len(capped) == MAX_FINDINGS + 1  # the closing count is not one of the kept
    assert capped[-1] == {"level": "info", "message": "6 more findings not kept"}


def test_a_long_message_is_clipped_and_a_huge_locator_dropped() -> None:
    capped = capped_findings(
        [
            {
                "level": "error",
                "message": "x" * (MAX_FINDING_MESSAGE * 2),
                "at": {"blob": "y" * MAX_FINDING_AT_BYTES},
                "check": "kept",
            }
        ]
    )
    assert capped is not None
    assert len(capped[0]["message"]) == MAX_FINDING_MESSAGE
    assert "at" not in capped[0]
    assert capped[0]["check"] == "kept"
