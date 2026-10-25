"""TR1 polling-trigger item diff (P12.1) — the pure, kernel-safe core the
`execute_poll` activity is a thin I/O skin over.

`diff_poll_items` takes a fetched response body and the trigger's durable
dedupe state, and returns the genuinely-new items plus the advanced state.
Two properties matter and are unit-tested in isolation:

* **No historical backfill.** The first successful poll of a feed *baselines*:
  it records every current item as already-seen and fires nothing, so
  activating a trigger over an endpoint that already has 10k rows does not
  start 10k runs. Only items that appear *after* activation fire.
* **Bounded dedupe memory.** `seen_keys` is capped at the newest
  `SEEN_KEYS_CAP` keys; a feed churning faster than that window may re-fire an
  item it had forgotten (documented, acceptable for v1 — imap/cursor kinds in
  later phases carry a real high-water mark in `cursor`). A *single response*
  larger than the window is refused outright (`FeedTooLargeError`): baselining
  it would drop keys for items still in the feed and re-fire them forever.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from tamtree_plugin_sdk import Item

from tamtree_engine.expressions import ExpressionScope, resolve
from tamtree_engine.filtering import filter_items

# Newest N dedupe keys retained per trigger (task 4 constant). Large enough for
# busy feeds, bounded so `trigger_state.seen_keys` never grows without limit.
SEEN_KEYS_CAP = 5000

# per_item fire mode: at most N runs per fire (I1 burst bound). Also bounds the
# idempotency-key indices a fire can use (`poll:{workflow_id}:{0..N-1}`), which
# the store's crash-recovery lookup relies on.
PER_ITEM_RUN_CAP = 25


class FeedTooLargeError(ValueError):
    """A single response held more items than `SEEN_KEYS_CAP` — the dedupe
    window cannot cover the feed, so polling it would silently re-fire
    forgotten items on every check. Raised instead, so the trigger records a
    visible error and the no-backfill promise holds."""


@dataclass(frozen=True)
class PollDiff:
    """The outcome of one diff: the new items to fire (empty on a baseline, an
    unchanged feed, or one whose new items were all filtered out) and the
    advanced dedupe state to persist."""

    new_items: list[dict[str, Any]] = field(default_factory=list)
    next_seen: list[str] = field(default_factory=list)
    next_cursor: dict[str, Any] = field(default_factory=dict)
    #: TR10b: how many genuinely-new items this poll's filter dropped.
    filtered_count: int = 0
    #: TR10b: the first filter-expression error, when the filter itself broke.
    filter_error: str | None = None


def _content_hash(item: dict[str, Any]) -> str:
    """Stable key for an item with no `dedupe_key` field: a hash of its
    canonical JSON (sorted keys), so identical payloads dedupe."""
    canonical = json.dumps(item, sort_keys=True, separators=(",", ":"), default=str)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]


def _key(item: dict[str, Any], dedupe_key: str) -> str:
    value = item.get(dedupe_key) if dedupe_key else None
    return str(value) if value is not None else _content_hash(item)


def _as_item_dict(value: Any) -> dict[str, Any]:
    """Every fired item is a JSON object (Item.json_ is a dict); a non-object
    element (a bare string/number in a list) is wrapped under `value`."""
    return value if isinstance(value, dict) else {"value": value}


def _extract(body: Any, items_path: str) -> list[dict[str, Any]]:
    """Select the item list from the response body.

    * empty `items_path`: a top-level list becomes its elements; anything else
      is a single item.
    * set `items_path`: a §6.7 expression (e.g. `{{ $json['items'] }}` —
      field access is subscript-only) evaluated with `$json` = the body; a
      list result becomes its elements, a single object becomes one item.
    """
    if items_path and items_path.strip():
        scope_body = body if isinstance(body, dict) else {"value": body}
        selected = resolve(
            items_path, ExpressionScope(item=Item.model_validate({"json": scope_body}))
        )
    else:
        selected = body
    if isinstance(selected, list):
        return [_as_item_dict(element) for element in selected]
    return [_as_item_dict(selected)]


def _capped(keys: list[str]) -> list[str]:
    """Keep the newest SEEN_KEYS_CAP keys (feed order; newest assumed last)."""
    return keys[-SEEN_KEYS_CAP:]


def diff_poll_items(
    body: Any,
    *,
    items_path: str,
    dedupe_key: str,
    seen_keys: list[str],
    baselined: bool,
    filter_expr: str = "",
) -> PollDiff:
    """Diff a fetched body against the durable dedupe state (see module docstring).

    `baselined=False` (the first successful poll) records everything as seen and
    fires nothing; `baselined=True` fires only keys absent from `seen_keys`.

    `filter_expr` (TR10b) is applied to the new items — **after** their keys are
    recorded as seen, never before. This is the subtle bit: a filtered item is
    still an item this trigger has *dealt with*. If its key were left out of
    `next_seen`, it would come back as new on the next poll, be re-evaluated,
    be dropped again, and repeat for as long as it stays in the feed — so a
    filter over a busy feed would grow into a permanent re-evaluation of every
    item it ever rejected. Seen means judged, not fired.
    """
    items = _extract(body, items_path)
    if len(items) > SEEN_KEYS_CAP:
        raise FeedTooLargeError(
            f"the response holds {len(items)} items — more than the "
            f"{SEEN_KEYS_CAP} this trigger can track"
        )
    keyed = [(_key(item, dedupe_key), item) for item in items]

    if not baselined:
        # Baseline: remember everything, fire nothing (no backfill).
        return PollDiff(
            new_items=[],
            next_seen=_capped([key for key, _ in keyed]),
            next_cursor={"baselined": True},
        )

    seen = set(seen_keys)
    fresh: list[tuple[str, dict[str, Any]]] = []
    fresh_keys_added: set[str] = set()
    for key, item in keyed:
        if key in seen or key in fresh_keys_added:
            continue  # already seen, or a duplicate within this same response
        fresh.append((key, item))
        fresh_keys_added.add(key)

    # Every fresh key is recorded as seen regardless of the filter's verdict
    # (see the docstring); only `new_items` narrows to what passed.
    next_seen = _capped(seen_keys + [key for key, _ in fresh])
    kept, filtered_count, filter_error = filter_items(filter_expr, [item for _, item in fresh])
    return PollDiff(
        new_items=kept,
        next_seen=next_seen,
        next_cursor={"baselined": True},
        filtered_count=filtered_count,
        filter_error=filter_error,
    )


# Version clarity D1b: how many items a sample hands back. A sample is for
# seeing the shape and picking test data, not for reading the whole feed.
SAMPLE_ITEMS_CAP = 20


@dataclass(frozen=True)
class PollSample:
    """One sample of a feed: what a fire *would* see, with no dedupe state."""

    #: The items that passed the filter, capped at `SAMPLE_ITEMS_CAP`.
    items: list[dict[str, Any]] = field(default_factory=list)
    #: How many items the response held, before the filter and the cap.
    total: int = 0
    filtered_count: int = 0
    filter_error: str | None = None


def sample_poll_items(body: Any, *, items_path: str, filter_expr: str = "") -> PollSample:
    """The sample half of `diff_poll_items`: the same item selection and the
    same filter, but no `seen_keys`, no baseline and no cursor. Every item in
    the feed counts as new, which is what an author testing the trigger wants
    to see — and since nothing here returns dedupe state, a sample cannot
    advance a live trigger's even by mistake."""
    items = _extract(body, items_path)
    kept, filtered_count, filter_error = filter_items(filter_expr, items)
    return PollSample(
        items=kept[:SAMPLE_ITEMS_CAP],
        total=len(items),
        filtered_count=filtered_count,
        filter_error=filter_error,
    )
