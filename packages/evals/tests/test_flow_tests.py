"""Step Workbench 2.2/2.3: fixtures and step-targeted assertions.

The regression half lives in `test_assertions.py`, unchanged: every assertion
without a `step` must answer exactly as it did before 2.3.
"""

from typing import Any

import pytest
from pydantic import ValidationError
from tamtree_evals import (
    EvalContext,
    FlowFixture,
    RunResult,
    StepResult,
    applied_overrides,
    evaluate_case,
    mentioned_steps,
    parse_assertions,
    stale_steps,
)

RESULT = RunResult(
    output_text="done",
    steps={
        "lines": StepResult(
            status="succeeded",
            ports={"main": [{"json": {"sku": "A", "qty": 2}}, {"json": {"sku": "B", "qty": 0}}]},
            variables_after={"tier": "gold"},
        ),
        "route": StepResult(status="succeeded", ports={"false": [{"json": {}}], "true": []}),
        "send": StepResult(
            status="succeeded",
            ports={"main": [{"json": {"status": "dry_run"}}]},
            sent={"kind": "email", "to": "ada@example.com", "subject": "Invoice INV-1"},
            dry_run=True,
        ),
        "charge": StepResult(status="failed", error="card_declined: insufficient funds"),
    },
)


async def _passes(raw: list[dict[str, Any]]) -> list[bool]:
    case = await evaluate_case(parse_assertions(raw), RESULT, EvalContext())
    return [item.passed for item in case.results]


async def test_step_targeted_equals_reads_the_items_json() -> None:
    assert await _passes(
        [
            {"type": "equals", "step": "lines", "path": "sku", "value": "A"},
            {"type": "equals", "step": "lines", "items": 1, "path": "sku", "value": "B"},
            {"type": "equals", "step": "lines", "items": 5, "path": "sku", "value": "B"},
        ]
    ) == [True, True, False]


async def test_items_all_and_any() -> None:
    assert await _passes(
        [
            {"type": "regex", "step": "lines", "items": "all", "path": "sku", "pattern": "^[AB]$"},
            {"type": "equals", "step": "lines", "items": "all", "path": "qty", "value": 2},
            {"type": "equals", "step": "lines", "items": "any", "path": "qty", "value": 0},
        ]
    ) == [True, False, True]


async def test_checks_on_the_sent_record() -> None:
    assert await _passes(
        [
            {
                "type": "equals",
                "step": "send",
                "source": "sent",
                "path": "to",
                "value": "ada@example.com",
            },
            {
                "type": "contains",
                "step": "send",
                "source": "sent",
                "path": "subject",
                "value": "INV-1",
            },
            {"type": "contains", "step": "lines", "source": "sent", "value": "x"},
        ]
    ) == [True, True, False]


async def test_the_new_assertion_types() -> None:
    assert await _passes(
        [
            {"type": "item_count", "step": "lines", "eq": 2},
            {"type": "item_count", "step": "lines", "min": 3},
            {"type": "step_status", "step": "charge", "status": "failed"},
            {"type": "step_status", "step": "ghost", "status": "not_run"},
            {"type": "branch_taken", "step": "route", "port": "false"},
            {"type": "branch_taken", "step": "route", "port": "true"},
            {"type": "error_matches", "step": "charge", "pattern": "card_declined"},
            {"type": "variable_equals", "step": "lines", "name": "tier", "value": "gold"},
        ]
    ) == [True, False, True, True, True, False, True, True]


def test_mentioned_steps_names_only_what_is_read() -> None:
    assertions = parse_assertions(
        [
            {"type": "contains", "value": "done"},
            {"type": "equals", "step": "lines", "path": "sku", "value": "A"},
            {"type": "equals", "step": "send", "source": "sent", "path": "to", "value": "x"},
            {"type": "step_status", "step": "charge", "status": "failed"},
        ]
    )
    assert mentioned_steps(assertions) == {
        "lines": {"output"},
        "send": {"sent"},
        "charge": set(),
    }


def test_a_fixture_validates_its_shape() -> None:
    fixture = FlowFixture.model_validate(
        {
            "v": 1,
            "trigger": {"items": [{"json": {"invoice": 1}}]},
            "mocks": {"route": {"port": "false", "items": [{"json": {}}]}},
            "overrides": {"draft": {"model": "anthropic/claude-haiku"}},
            "live": [],
        }
    )
    assert fixture.mocks["route"].port == "false"
    assert fixture.overrides == {"draft": {"model": "anthropic/claude-haiku"}}
    with pytest.raises(ValidationError, match="needs `trigger`"):
        FlowFixture.model_validate({"v": 1, "scope": {"kind": "flow"}})
    with pytest.raises(ValidationError, match="must name its node"):
        FlowFixture.model_validate({"v": 1, "scope": {"kind": "from"}})
    # flow-test-management R3: a case tests the whole flow.
    for scope in ({"kind": "step", "node": "send"}, {"kind": "from", "node": "send"}):
        with pytest.raises(ValidationError, match="tests the whole flow"):
            FlowFixture.model_validate({"scope": scope, "trigger": {"items": []}})
    with pytest.raises(ValidationError, match="both mocked and allowed live"):
        FlowFixture.model_validate({"trigger": {"items": []}, "mocks": {"b": {}}, "live": ["b"]})
    with pytest.raises(ValidationError):
        FlowFixture.model_validate({"v": 2, "trigger": {}})


def test_a_deleted_step_makes_the_case_stale() -> None:
    fixture = FlowFixture.model_validate(
        {
            "trigger": {"node": "send", "items": []},
            "mocks": {"gone": {}},
            "live": ["also_gone"],
            "overrides": {"renamed": {"model": "x"}, "route": {"threshold": 2}},
        }
    )
    assert stale_steps(fixture, {"send", "route"}) == ["also_gone", "gone", "renamed"]


def test_an_unpinned_step_runs_with_the_draft_settings() -> None:
    """send-plan D10: a step unpinned from its recording runs with the draft's
    settings, so a setting the case kept for it is not laid over them. A kept
    setting on a step with no recorded pin still applies (D11)."""
    record = {"params": {"code": "1 + 19"}, "at_run": "r1", "definition_hash": "h"}
    fixture = FlowFixture.model_validate(
        {
            "trigger": {"items": []},
            "mocks": {
                "code": {"items": [{"json": {"sum": 20}}], "recorded": record, "replay": False},
                "draft": {"items": [{"json": {}}], "recorded": record},
            },
            "overrides": {
                "code": {"code": "1 + 19"},
                "draft": {"prompt": "p"},
                "post": {"url": "u"},
            },
        }
    )
    assert applied_overrides(fixture) == {"draft": {"prompt": "p"}, "post": {"url": "u"}}
