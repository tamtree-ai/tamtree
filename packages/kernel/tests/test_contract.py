"""T3.1/T3.2 — the output-contract vocabulary: inference, merge, rows, drift.

The three rules in `tamtree_kernel.contract`'s docstring are what these tests
guard, because each is a trap a shipping competitor fell into: inventing
requirements from one sample, dropping null fields, and letting a stale
declaration disagree with reality in silence.
"""

from typing import Any

import pytest
from tamtree_kernel.contract import (
    ANSWER_TEXT_MIN,
    MAX_FIELDS,
    answer_text,
    contract_fields,
    detect_drift,
    infer_schema,
    infer_schema_from_items,
    merge_schemas,
    output_schema,
    type_label,
)
from tamtree_kernel.errors import TamtreeRunError
from tamtree_plugin_sdk import PortSpec
from tamtree_plugin_sdk.contract import MAX_DEPTH, validate_schema

# -- inference ------------------------------------------------------------------


def test_scalar_types() -> None:
    assert infer_schema("x") == {"type": "string"}
    assert infer_schema(2) == {"type": "integer"}
    assert infer_schema(2.5) == {"type": "number"}
    # bool before int: `True` is an `int` in Python, and a boolean field
    # rendered as a number control is a wrong form, not a rounding detail.
    assert infer_schema(True) == {"type": "boolean"}


def test_null_is_unknown_not_absent() -> None:
    """Rule 2: a null field stays in the contract, typed `any`."""
    schema = infer_schema({"nickname": None})
    assert schema == {"type": "object", "properties": {"nickname": {}}}
    (row,) = contract_fields(schema)
    assert (row.name, row.type) == ("nickname", "any")


def test_inference_never_requires_anything() -> None:
    """Rule 1: one payload is not a promise."""
    schema = infer_schema({"id": 1, "email": "a@b.c"})
    assert "required" not in schema


def test_nested_objects_and_arrays() -> None:
    schema = infer_schema({"order": {"lines": [{"sku": "A"}, {"sku": "B", "qty": 2}]}})
    lines = schema["properties"]["order"]["properties"]["lines"]
    assert lines["type"] == "array"
    assert lines["items"]["properties"] == {"sku": {"type": "string"}, "qty": {"type": "integer"}}


def test_depth_is_capped_without_failing() -> None:
    value: Any = "bottom"
    for _ in range(MAX_DEPTH + 3):
        value = {"deeper": value}
    schema = infer_schema(value)
    depth = 0
    walk = schema
    while "properties" in walk:
        walk = walk["properties"]["deeper"]
        depth += 1
    assert depth == MAX_DEPTH
    assert walk == {"type": "object"}  # truncated, not raised


def test_items_merge_across_the_whole_port() -> None:
    """A field the second item carries is a field the step produces."""
    schema = infer_schema_from_items([{"json": {"a": 1}}, {"json": {"a": 2, "b": "x"}}])
    assert schema["properties"] == {"a": {"type": "integer"}, "b": {"type": "string"}}


def test_items_without_a_json_payload_are_skipped() -> None:
    assert infer_schema_from_items([{"binary": {}}, "nonsense"]) == {}  # type: ignore[list-item]


# -- merge ----------------------------------------------------------------------


def test_unknown_is_absorbed() -> None:
    assert merge_schemas({}, {"type": "string"}) == {"type": "string"}
    assert merge_schemas({"type": "string"}, {}) == {"type": "string"}


def test_integer_and_number_widen_to_number() -> None:
    assert merge_schemas({"type": "integer"}, {"type": "number"}) == {"type": "number"}


def test_genuine_conflicts_widen_to_a_union() -> None:
    merged = merge_schemas({"type": "string"}, {"type": "boolean"})
    assert merged == {"type": ["boolean", "string"]}
    assert type_label(merged) == "boolean | string"


def test_required_survives_only_where_both_sides_agree() -> None:
    merged = merge_schemas(
        {"type": "object", "required": ["a", "b"]},
        {"type": "object", "required": ["b"]},
    )
    assert merged["required"] == ["b"]


# -- rows -----------------------------------------------------------------------


def test_expression_paths_are_subscript_only() -> None:
    """§6.7 has no dot access, so a nested path is `["a"]["b"]`."""
    schema = infer_schema({"customer": {"name": "Ada"}})
    (customer,) = contract_fields(schema)
    (name,) = customer.children
    assert customer.expression == '["customer"]'
    assert name.expression == '["customer"]["name"]'
    assert name.path == "customer.name"


def test_array_children_are_addressed_by_index() -> None:
    schema = infer_schema({"items": [{"sku": "A"}]})
    (items,) = contract_fields(schema, sample={"items": [{"sku": "A"}]})
    (sku,) = items.children
    assert sku.expression == '["items"][0]["sku"]'
    assert sku.path == "items[0].sku"
    assert sku.sample == "A"


def test_declared_fields_survive_a_run_that_did_not_send_them() -> None:
    """The sample walks alongside the schema; it does not drive it."""
    schema = {
        "type": "object",
        "properties": {"a": {"type": "string"}, "b": {"type": "string"}},
        "required": ["a"],
    }
    rows = contract_fields(schema, sample={"a": "here"})
    assert [(row.name, row.required, row.sample) for row in rows] == [
        ("a", True, "here"),
        ("b", False, None),
    ]


def test_a_field_carries_the_description_its_author_wrote() -> None:
    """T3.21b: `email` and `billing_email` differ by this line and nothing else
    in the pill menu's row — the name and the type are identical."""
    schema = {
        "type": "object",
        "properties": {
            "email": {"type": "string", "description": "  Where the receipt goes  "},
            "billing_email": {"type": "string"},
            "customer": {
                "type": "object",
                "properties": {"id": {"type": "string", "description": "Stripe id"}},
            },
        },
    }
    email, billing, customer = contract_fields(schema)
    assert email.description == "Where the receipt goes"
    assert billing.description is None
    # Nested rows carry it too — the flattening is one walk, not two.
    assert customer.children[0].description == "Stripe id"


def test_a_non_string_description_is_ignored_rather_than_rendered() -> None:
    schema = {"type": "object", "properties": {"a": {"type": "string", "description": {"x": 1}}}}
    (row,) = contract_fields(schema)
    assert row.description is None


def test_samples_are_truncated_and_single_line() -> None:
    (row,) = contract_fields(infer_schema({"body": ""}), sample={"body": "a\nb" + "x" * 400})
    assert row.sample is not None
    assert "\n" not in row.sample
    assert len(row.sample) <= 120


def test_row_count_is_capped() -> None:
    wide = {f"f{i}": i for i in range(MAX_FIELDS + 50)}
    assert len(contract_fields(infer_schema(wide))) == MAX_FIELDS


# -- drift ----------------------------------------------------------------------


def test_missing_extra_and_changed() -> None:
    declared = {
        "type": "object",
        "properties": {"a": {"type": "string"}, "b": {"type": "number"}},
        "required": ["b"],
    }
    drift = {
        entry.path: entry.kind for entry in detect_drift(declared, infer_schema({"a": 1, "c": 2}))
    }
    assert drift == {"a": "type_changed", "b": "missing", "c": "extra"}


def test_an_optional_field_that_did_not_arrive_is_not_drift() -> None:
    """`required` is how a schema says "always". An HTTP step with a binary
    response emits no `body`, and badging that run would teach the author to
    ignore the badge."""
    declared = {
        "type": "object",
        "properties": {"status": {"type": "integer"}, "body": {}},
        "required": ["status"],
    }
    assert detect_drift(declared, infer_schema({"status": 204})) == []


def test_a_promise_broken_is_still_reported() -> None:
    declared = {
        "type": "object",
        "properties": {"status": {"type": "integer"}},
        "required": ["status"],
    }
    drift = detect_drift(declared, infer_schema({"other": 1}))
    (entry,) = [item for item in drift if item.kind == "missing"]
    assert entry.path == "status"
    assert "always sent" in entry.detail


def test_unknowns_never_drift() -> None:
    """Rule 2 again, from the other side: a null read is not a type change."""
    declared = {"type": "object", "properties": {"tag": {"type": "string"}}}
    assert detect_drift(declared, infer_schema({"tag": None})) == []


def test_an_integer_satisfies_a_declared_number() -> None:
    declared = {"type": "object", "properties": {"total": {"type": "number"}}}
    assert detect_drift(declared, infer_schema({"total": 3})) == []


def test_drift_walks_into_nested_objects() -> None:
    declared = {
        "type": "object",
        "properties": {"customer": {"type": "object", "properties": {"id": {"type": "string"}}}},
    }
    (entry,) = detect_drift(declared, infer_schema({"customer": {"id": 7}}))
    assert (entry.path, entry.kind) == ("customer.id", "type_changed")
    assert "declared string" in entry.detail


# -- validation / PortSpec -------------------------------------------------------


def test_a_port_may_declare_its_shape() -> None:
    port = PortSpec(output_schema={"type": "object", "properties": {"url": {"type": "string"}}})
    assert port.output_schema is not None
    assert port.name == "main"


def test_a_port_declaring_nothing_is_still_valid() -> None:
    assert PortSpec().output_schema is None


def test_unknown_type_is_refused_where_the_author_can_see_it() -> None:
    with pytest.raises(ValueError, match="unknown type 'strng'"):
        PortSpec(name="main", output_schema={"type": "strng"})


def test_refs_are_refused() -> None:
    with pytest.raises(ValueError, match=r"\$ref"):
        validate_schema({"$ref": "#/definitions/Thing"}, where="output_schema")


def test_properties_have_to_be_schemas() -> None:
    with pytest.raises(ValueError, match="properties"):
        validate_schema({"type": "object", "properties": ["a"]}, where="output_schema")


# -- CE14: an Agent or Crew step's `output_schema` --------------------------------


def test_output_schema_unset_is_none() -> None:
    assert output_schema(None) is None
    assert output_schema("") is None
    assert output_schema({}) is None


def test_output_schema_reads_json_text_and_defaults_to_an_object() -> None:
    schema = output_schema('{"properties": {"eta": {"type": "string"}}}')
    assert schema == {"type": "object", "properties": {"eta": {"type": "string"}}}


@pytest.mark.parametrize(
    ("raw", "says"),
    [
        ("{not json", "not valid JSON"),
        ({"type": "array", "items": {"type": "string"}}, "has to describe an object"),
        ({"anyOf": [{"type": "string"}]}, "'anyOf' is not supported"),
    ],
)
def test_output_schema_refuses_what_it_cannot_ask_for(raw: Any, says: str) -> None:
    with pytest.raises(TamtreeRunError) as raised:
        output_schema(raw)
    assert raised.value.error.code == "workflow.invalid_definition"
    assert says in raised.value.error.message


# -- answer_text (crew chat answer delivery A1) ----------------------------------

_BRIEF = "## Brief\n\n" + "The market moved. " * 20


def test_answer_text_prefers_the_field_described_as_markdown() -> None:
    schema = {
        "type": "object",
        "properties": {
            "notes": {"type": "string"},
            "brief": {"type": "string", "description": "The brief, in Markdown."},
        },
    }
    answer = {"notes": "x" * 500, "brief": "short brief", "score": 3}
    assert answer_text(answer, schema) == "short brief"


def test_answer_text_skips_an_empty_markdown_field() -> None:
    schema = {"properties": {"brief": {"type": "string", "description": "markdown"}}}
    assert answer_text({"brief": "  ", "body": _BRIEF}, schema) == _BRIEF


def test_answer_text_takes_the_longest_long_string() -> None:
    answer = {"title": "Weekly", "body": _BRIEF, "summary": "y" * ANSWER_TEXT_MIN}
    assert answer_text(answer, {"properties": {"title": {"type": "string"}}}) == _BRIEF


def test_answer_text_without_a_schema_falls_back_to_the_longest_string() -> None:
    assert answer_text({"body": _BRIEF, "count": 2}) == _BRIEF


def test_answer_text_with_no_prose_is_the_object_as_json() -> None:
    answer = {"title": "Weekly", "count": 2, "café": "ü"}
    assert answer_text(answer) == '{\n  "title": "Weekly",\n  "count": 2,\n  "café": "ü"\n}'
    assert answer_text({"body": "z" * (ANSWER_TEXT_MIN - 1)}).startswith("{")


def test_answer_text_of_a_non_object_is_json() -> None:
    assert answer_text(["a", "b"]) == '[\n  "a",\n  "b"\n]'
    assert answer_text("plain") == '"plain"'
