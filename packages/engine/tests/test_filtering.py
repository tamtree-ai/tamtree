"""P12.2 TR10b: the ingress filter predicate — the pure half both the webhook
route and the poll activity run.

Two properties carry the feature and are asserted here in isolation: the scope
an expression can reach (item-only, the SEC boundary), and fail-open on error
(a typo must never silently discard a tenant's events).
"""

import pytest
from tamtree_engine.filtering import evaluate_item_filter, filter_items

ITEM = {"status": "open", "count": 5, "nested": {"a": 1}}


def test_empty_filter_passes_everything() -> None:
    for empty in ("", "   ", "\n"):
        assert evaluate_item_filter(empty, ITEM).passes is True
        assert evaluate_item_filter(empty, ITEM).error is None


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("{{ $json['status'] == 'open' }}", True),
        ("{{ $json['status'] == 'closed' }}", False),
        ("{{ $json['count'] > 3 }}", True),
        ("{{ $json['count'] > 10 }}", False),
        ("{{ $json['nested']['a'] == 1 }}", True),
        # Truthiness, not just booleans: a bare value decides on its own.
        ("{{ $json['status'] }}", True),
        ("{{ $json['missing'] }}", False),
    ],
)
def test_filter_decides_on_the_item(expression: str, expected: bool) -> None:
    outcome = evaluate_item_filter(expression, ITEM)
    assert outcome.passes is expected
    assert outcome.error is None


def test_a_broken_expression_fails_open_and_reports() -> None:
    """The event is the tenant's, not ours to lose: a run that should not have
    started is visible and undoable; an event we silently dropped is neither."""
    outcome = evaluate_item_filter("{{ $json['status'].nope() }}", ITEM)
    assert outcome.passes is True
    assert outcome.error


def test_a_broken_filter_error_reads_as_a_sentence_not_an_exception() -> None:
    """The health panel shows `last_error` verbatim to a non-technical author,
    so it is framed as a sentence about their filter (the raw evaluator detail
    is kept on the end for whoever can use it)."""
    outcome = evaluate_item_filter("{{ $json['body']['x'] }}", {"body": None})
    assert outcome.error is not None
    assert outcome.error.startswith("this trigger's filter couldn't be checked:")


def test_dot_access_is_an_error_not_a_silent_drop() -> None:
    """§6.7 has no dot access on dicts — the mistake authors will actually make.
    It must read as a broken filter (fail open + report), never as "no match"."""
    outcome = evaluate_item_filter("{{ $json.status == 'open' }}", ITEM)
    assert outcome.passes is True
    assert outcome.error


def test_a_filter_without_braces_reports_rather_than_passing_silently() -> None:
    """Bare text resolves to itself — truthy — so the filter would quietly
    accept everything. Say so instead of pretending it worked."""
    outcome = evaluate_item_filter("$json['status'] == 'open'", ITEM)
    assert outcome.passes is True
    assert "{{ }}" in (outcome.error or "")


class TestScopeBoundary:
    """SEC: an ingress filter can only ever talk about the item in front of it."""

    def test_cannot_reach_other_nodes(self) -> None:
        # There are no prior nodes at ingress; `$node` must find nothing rather
        # than resolve against anything left in scope.
        outcome = evaluate_item_filter("{{ $node('secrets').json['token'] }}", ITEM)
        assert outcome.passes is True  # fail open
        assert "secrets" in (outcome.error or "") or "node" in (outcome.error or "")

    @pytest.mark.parametrize(
        "expression",
        [
            "{{ __import__('os').environ }}",
            "{{ open('/etc/passwd') }}",
            "{{ $json.__class__.__mro__ }}",
            "{{ eval('1+1') }}",
        ],
    )
    def test_cannot_escape_the_evaluator_sandbox(self, expression: str) -> None:
        outcome = evaluate_item_filter(expression, ITEM)
        assert outcome.error  # refused by the evaluator, reported as a filter error
        assert outcome.passes is True  # and still fail-open


class TestFilterItems:
    def test_keeps_matches_and_counts_drops(self) -> None:
        items = [{"status": "open"}, {"status": "closed"}, {"status": "open"}]
        kept, dropped, error = filter_items("{{ $json['status'] == 'open' }}", items)
        assert kept == [{"status": "open"}, {"status": "open"}]
        assert dropped == 1
        assert error is None

    def test_all_dropped_is_an_empty_list_not_an_error(self) -> None:
        kept, dropped, error = filter_items("{{ $json['status'] == 'never' }}", [ITEM, ITEM])
        assert kept == []
        assert dropped == 2
        assert error is None

    def test_no_filter_short_circuits_to_the_same_items(self) -> None:
        items = [ITEM]
        kept, dropped, error = filter_items("", items)
        assert kept is items
        assert (dropped, error) == (0, None)

    def test_a_broken_filter_keeps_every_item_and_reports_once(self) -> None:
        kept, dropped, error = filter_items("{{ $json.status }}", [ITEM, ITEM, ITEM])
        assert len(kept) == 3
        assert dropped == 0
        assert error
