"""TR10b ingress filters (P12.2) — the pure, kernel-safe predicate both trigger
ingress paths share: the webhook route (server side) and the poll activity.

A trigger's optional `filter` param is a §6.7 boolean expression evaluated once
per inbound item against an **item-only** scope: `$json` is the item, and there
is deliberately nothing else — an ingress has no prior nodes, so `$node(...)`
resolves to nothing and the expression cannot reach past the item it is judging.

**Errors fail open.** A filter that throws lets the item through and records the
message, rather than dropping it. A typo in an expression must never silently
discard a tenant's production events: the events are not ours to lose, and a
run that should not have started is visible and undoable in a way that an event
that never arrived is not. The trigger's health surface (TR10e) is what makes
the mistake findable — `last_status='filtered'` with `last_error` set.
"""

from __future__ import annotations

from typing import Any

from tamtree_plugin_sdk import Item

from tamtree_engine.expressions import ExpressionError, ExpressionScope, resolve

__all__ = ["FilterOutcome", "evaluate_item_filter", "filter_items"]


class FilterOutcome:
    """One item's verdict: whether it passes, and the error that made the
    decision unsafe (None when the expression evaluated cleanly)."""

    __slots__ = ("error", "passes")

    def __init__(self, *, passes: bool, error: str | None = None) -> None:
        self.passes = passes
        self.error = error


def evaluate_item_filter(filter_expr: str, item: dict[str, Any]) -> FilterOutcome:
    """Judge one item against the filter. An empty filter passes everything.

    The scope holds the item and nothing else, so an ingress filter can only
    ever talk about the event in front of it.
    """
    expression = filter_expr.strip()
    if not expression:
        return FilterOutcome(passes=True)
    if "{{" not in expression:
        # Without `{{ }}` the §6.7 resolver returns the text itself, which is
        # truthy — the filter would silently pass everything. Say so instead.
        return FilterOutcome(
            passes=True,
            error=(
                "the filter must be an expression in {{ }}, for example "
                "{{ $json['status'] == 'open' }}"
            ),
        )
    scope = ExpressionScope(item=Item.model_validate({"json": item}))
    try:
        return FilterOutcome(passes=bool(resolve(expression, scope)))
    except ExpressionError as error:
        # The evaluator's message is precise but reads as a raw exception
        # ("'NoneType' object is not subscriptable"); the health panel shows
        # this verbatim to a non-technical author, so frame it as a sentence
        # about their filter. The underlying detail stays, for whoever can use
        # it. (The message is already secret-safe — it never carries the item.)
        return FilterOutcome(
            passes=True, error=f"this trigger's filter couldn't be checked: {error.message}"
        )


def filter_items(
    filter_expr: str, items: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], int, str | None]:
    """Apply the filter to every item.

    Returns the items that pass, how many were dropped, and the first error (if
    any) — one message is enough to point at a broken expression, and every item
    would report the same one.
    """
    if not filter_expr.strip():
        return items, 0, None
    kept: list[dict[str, Any]] = []
    error: str | None = None
    for item in items:
        outcome = evaluate_item_filter(filter_expr, item)
        error = error or outcome.error
        if outcome.passes:
            kept.append(item)
    return kept, len(items) - len(kept), error
