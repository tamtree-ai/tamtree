"""Contracts 1.33.0: what a `ToolSpec` tells the model about itself.

`description` and `input_schema` are the catalog's own columns, synced from an
MCP server's `tools/list`. The two `advertised_*` accessors are the only thing
that reads them, so that a crew shim and a pipeline Agent step -- which build
their function declarations independently -- cannot drift on the fallback.
"""

from tamtree_plugin_sdk.tools import ToolSpec

SCHEMA = {
    "type": "object",
    "properties": {"to": {"type": "string"}, "subject": {"type": "string"}},
    "required": ["to"],
}


def test_an_undescribed_tool_reads_exactly_as_it_did_before_1_33() -> None:
    """The fallback is the whole backward-compatibility story: a plugin that
    builds a `ToolSpec` without the new fields is advertised byte-for-byte as
    it was, so `^1.x` pins keep working."""
    spec = ToolSpec(id="tool-read", kind="native")
    assert spec.advertised_description() == "Execute the tool-read tool."
    assert spec.advertised_input_schema() == {"type": "object", "additionalProperties": True}


def test_the_catalog_description_is_what_the_model_reads() -> None:
    spec = ToolSpec(id="send-email", kind="mcp_external", description="Send an email.")
    assert spec.advertised_description() == "Send an email."


def test_a_blank_description_falls_back_rather_than_advertising_nothing() -> None:
    """A server that publishes `""` (or whitespace) for a tool must not leave
    the model with an empty description -- that reads as a broken tool."""
    assert ToolSpec(id="t", kind="mcp_external", description="   ").advertised_description() == (
        "Execute the t tool."
    )


def test_a_synced_schema_is_passed_through_with_its_fields_named() -> None:
    """The defect this contract exists for: the model could not see `to` or
    `subject`, so it guessed and the server rejected the call."""
    spec = ToolSpec(id="send-email", kind="mcp_external", input_schema=SCHEMA)
    assert spec.advertised_input_schema() == SCHEMA


def test_dialect_keywords_are_dropped_from_the_embedded_subschema() -> None:
    """`$schema`/`$id` are not valid on a subschema of a function's parameters
    and some providers reject the whole payload over them."""
    advertised = ToolSpec(
        id="send-email",
        kind="mcp_external",
        input_schema={"$schema": "https://json-schema.org/draft/2020-12/schema"}
        | {"$id": "urn:x"}
        | SCHEMA,
    ).advertised_input_schema()
    assert advertised == SCHEMA


def test_a_schema_naming_no_properties_falls_back_to_an_open_object() -> None:
    """A `native` tool has no declared schema anywhere, and an MCP server may
    sync `{"type": "object"}` with nothing in it. Advertising that as-is would
    tell the model the tool takes no arguments, which is a stronger claim than
    the runtime makes."""
    for schema in ({}, {"type": "object"}, {"type": "object", "properties": {}}):
        spec = ToolSpec(id="t", kind="native", input_schema=schema)
        assert spec.advertised_input_schema() == {"type": "object", "additionalProperties": True}
