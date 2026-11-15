"""run-detail-usefulness W2: `capped_output_preview`, the run tree's one-line
"what came out" for a step, computed from the output document at write time."""

from typing import Any

from tamtree_engine.models import (
    MAX_PREVIEW_FIELDS,
    MAX_PREVIEW_VALUE_CHARS,
    TRUNCATION_MARKER,
    capped_output_preview,
)


def test_takes_the_first_item_on_main() -> None:
    doc: dict[str, list[dict[str, Any]]] = {
        "main": [{"json": {"name": "Ada", "n": 1}}, {"json": {"name": "Bo"}}]
    }
    assert capped_output_preview(doc) == {"name": "Ada", "n": 1}


def test_falls_back_to_the_first_port_with_items_in_name_order() -> None:
    doc: dict[str, list[dict[str, Any]]] = {
        "true": [],
        "main": [],
        "false": [{"json": {"ok": False}}],
        "error": [{"json": {"e": 1}}],
    }
    assert capped_output_preview(doc) == {"e": 1}


def test_nothing_produced_is_none() -> None:
    assert capped_output_preview({}) is None
    assert capped_output_preview({"main": []}) is None
    # An attachment-only item has no fields to print.
    attachment_only: dict[str, list[dict[str, Any]]] = {"main": [{"json": {}, "binary": {"f": {}}}]}
    assert capped_output_preview(attachment_only) is None


def test_long_strings_are_clipped_and_big_values_marked() -> None:
    long = "x" * (MAX_PREVIEW_VALUE_CHARS + 50)
    nested = {"rows": list(range(200))}
    preview = capped_output_preview(
        {"main": [{"json": {"s": long, "obj": nested, "small": [1, 2]}}]}
    )
    assert preview is not None
    assert len(preview["s"]) == MAX_PREVIEW_VALUE_CHARS
    assert preview["s"].endswith("…")
    assert preview["obj"] == TRUNCATION_MARKER
    assert preview["small"] == [1, 2]


def test_keeps_at_most_the_field_cap_in_order() -> None:
    fields = {f"k{i}": i for i in range(MAX_PREVIEW_FIELDS + 4)}
    preview = capped_output_preview({"main": [{"json": fields}]})
    assert preview is not None
    assert list(preview) == [f"k{i}" for i in range(MAX_PREVIEW_FIELDS)]
