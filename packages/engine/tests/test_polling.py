"""P12.1 unit tests for the pure polling diff (`diff_poll_items`): extraction
variants, baseline/no-backfill, dedupe by key and by content hash, the
seen-window cap, oversized-response refusal, and within-response
de-duplication."""

from typing import Any

import pytest
from tamtree_engine.polling import (
    SAMPLE_ITEMS_CAP,
    SEEN_KEYS_CAP,
    FeedTooLargeError,
    PollDiff,
    diff_poll_items,
    sample_poll_items,
)


def _keys(
    body: Any,
    *,
    dedupe_key: str = "id",
    seen_keys: list[str] | None = None,
    baselined: bool = True,
) -> PollDiff:
    return diff_poll_items(
        body,
        items_path="",
        dedupe_key=dedupe_key,
        seen_keys=seen_keys or [],
        baselined=baselined,
    )


def test_first_poll_baselines_and_fires_nothing() -> None:
    diff = _keys([{"id": "a"}, {"id": "b"}], baselined=False)
    assert diff.new_items == []
    assert set(diff.next_seen) == {"a", "b"}
    assert diff.next_cursor == {"baselined": True}


def test_baselined_poll_fires_only_unseen() -> None:
    diff = _keys([{"id": "a"}, {"id": "b"}, {"id": "c"}], seen_keys=["a", "b"])
    assert diff.new_items == [{"id": "c"}]
    assert set(diff.next_seen) == {"a", "b", "c"}


def test_unchanged_feed_fires_nothing() -> None:
    diff = _keys([{"id": "a"}, {"id": "b"}], seen_keys=["a", "b"])
    assert diff.new_items == []


def test_missing_dedupe_key_falls_back_to_content_hash() -> None:
    first = _keys([{"title": "hello"}], baselined=False)
    assert len(first.next_seen) == 1 and first.next_seen[0].startswith("sha256:")
    # Same content is deduped against the baselined hash; different content fires.
    again = _keys([{"title": "hello"}, {"title": "world"}], seen_keys=first.next_seen)
    assert again.new_items == [{"title": "world"}]


def test_duplicate_keys_within_one_response_fire_once() -> None:
    diff = _keys([{"id": "a"}, {"id": "a"}, {"id": "b"}], seen_keys=[])
    assert diff.new_items == [{"id": "a"}, {"id": "b"}]
    assert set(diff.next_seen) == {"a", "b"}


def test_seen_window_is_capped_to_newest_keys() -> None:
    seen = [f"k{i}" for i in range(SEEN_KEYS_CAP)]
    diff = _keys([{"id": "new"}], seen_keys=seen)
    assert diff.new_items == [{"id": "new"}]
    assert len(diff.next_seen) == SEEN_KEYS_CAP
    assert diff.next_seen[-1] == "new"  # newest kept
    assert "k0" not in diff.next_seen  # oldest evicted


def test_response_larger_than_seen_window_is_refused() -> None:
    """A single response beyond SEEN_KEYS_CAP cannot be deduped with bounded
    memory — baselining it would evict keys for items still in the feed and
    re-fire them on every later poll, so it raises instead (no-backfill I8)."""
    oversized = [{"id": str(i)} for i in range(SEEN_KEYS_CAP + 1)]
    with pytest.raises(FeedTooLargeError):
        _keys(oversized, baselined=False)
    with pytest.raises(FeedTooLargeError):
        _keys(oversized, baselined=True)


def test_items_path_selects_nested_list() -> None:
    # §6.7 field access is subscript-only: `$json['items']`, never `$json.items`.
    body = {"items": [{"id": "a"}, {"id": "b"}]}
    diff = diff_poll_items(
        body, items_path="{{ $json['items'] }}", dedupe_key="id", seen_keys=["a"], baselined=True
    )
    assert diff.new_items == [{"id": "b"}]


def test_empty_items_path_top_level_list_becomes_elements() -> None:
    diff = diff_poll_items(
        [{"id": "a"}, {"id": "b"}], items_path="", dedupe_key="id", seen_keys=["a"], baselined=True
    )
    assert diff.new_items == [{"id": "b"}]


def test_empty_items_path_single_object_is_one_item() -> None:
    diff = diff_poll_items(
        {"id": "solo"}, items_path="", dedupe_key="id", seen_keys=[], baselined=True
    )
    assert diff.new_items == [{"id": "solo"}]


def test_non_object_elements_are_wrapped() -> None:
    diff = diff_poll_items(["x", "y"], items_path="", dedupe_key="id", seen_keys=[], baselined=True)
    assert diff.new_items == [{"value": "x"}, {"value": "y"}]


# -- P12.2 TR10b: the ingress filter, and the ordering it depends on ------------


def test_filter_drops_non_matching_new_items() -> None:
    diff = diff_poll_items(
        [{"id": "1", "status": "open"}, {"id": "2", "status": "closed"}],
        items_path="",
        dedupe_key="id",
        seen_keys=[],
        baselined=True,
        filter_expr="{{ $json['status'] == 'open' }}",
    )
    assert diff.new_items == [{"id": "1", "status": "open"}]
    assert diff.filtered_count == 1
    assert diff.filter_error is None


def test_filtered_items_are_still_recorded_as_seen() -> None:
    """The subtle one. A filtered item has been *judged*, so its key must be
    remembered — otherwise it returns as new on the very next poll, is
    re-evaluated, dropped again, and repeats for as long as it stays in the
    feed. Seen means judged, not fired."""
    feed = [{"id": "1", "status": "open"}, {"id": "2", "status": "closed"}]
    first = diff_poll_items(
        feed,
        items_path="",
        dedupe_key="id",
        seen_keys=[],
        baselined=True,
        filter_expr="{{ $json['status'] == 'open' }}",
    )
    assert sorted(first.next_seen) == ["1", "2"]  # the dropped item too

    # The same feed on the next poll: nothing is new, so nothing is re-judged.
    second = diff_poll_items(
        feed,
        items_path="",
        dedupe_key="id",
        seen_keys=first.next_seen,
        baselined=True,
        filter_expr="{{ $json['status'] == 'open' }}",
    )
    assert second.new_items == []
    assert second.filtered_count == 0  # not re-evaluated, so not re-counted


def test_all_new_items_filtered_out_fires_nothing_but_advances() -> None:
    diff = diff_poll_items(
        [{"id": "1", "status": "closed"}, {"id": "2", "status": "closed"}],
        items_path="",
        dedupe_key="id",
        seen_keys=[],
        baselined=True,
        filter_expr="{{ $json['status'] == 'open' }}",
    )
    assert diff.new_items == []
    assert diff.filtered_count == 2
    assert sorted(diff.next_seen) == ["1", "2"]


def test_a_broken_filter_fires_everything_and_records_the_error() -> None:
    """Fail open (I8): a typo must not silently discard a feed. The error rides
    the health row so the mistake is findable."""
    diff = diff_poll_items(
        [{"id": "1", "status": "open"}],
        items_path="",
        dedupe_key="id",
        seen_keys=[],
        baselined=True,
        filter_expr="{{ $json.status == 'open' }}",  # dot access: not §6.7
    )
    assert diff.new_items == [{"id": "1", "status": "open"}]
    assert diff.filtered_count == 0
    assert diff.filter_error


def test_baseline_ignores_the_filter() -> None:
    """The first poll fires nothing regardless, so there is nothing to filter —
    and every current item is baselined as seen, filter or no filter."""
    diff = diff_poll_items(
        [{"id": "1", "status": "closed"}],
        items_path="",
        dedupe_key="id",
        seen_keys=[],
        baselined=False,
        filter_expr="{{ $json['status'] == 'open' }}",
    )
    assert diff.new_items == []
    assert diff.filtered_count == 0
    assert diff.next_seen == ["1"]


# -- version clarity D1b: a sample ------------------------------------------------


def test_sample_selects_and_filters_like_a_fire() -> None:
    sample = sample_poll_items(
        {"items": [{"id": "1", "status": "open"}, {"id": "2", "status": "closed"}]},
        items_path="{{ $json['items'] }}",
        filter_expr="{{ $json['status'] == 'open' }}",
    )
    assert sample.items == [{"id": "1", "status": "open"}]
    assert sample.total == 2
    assert sample.filtered_count == 1


def test_sample_has_no_baseline_and_caps_what_it_returns() -> None:
    # A first poll fires nothing (no backfill); a sample shows the feed, since
    # seeing it is the point — but only the first SAMPLE_ITEMS_CAP of it.
    feed = [{"id": str(n)} for n in range(SAMPLE_ITEMS_CAP + 5)]
    sample = sample_poll_items(feed, items_path="")
    assert sample.total == SAMPLE_ITEMS_CAP + 5
    assert sample.items == feed[:SAMPLE_ITEMS_CAP]
