"""§17.12: the declarations the stock nodes make about their own output.

Two kinds of check. The sweep below holds for every node in the package and
needs no fixtures — a declaration that names a required field it never declares
is a typo that would show up as a permanent drift badge on someone's canvas.
The other kind lives next to each node's own tests
(`assert_matches_declaration`), because only a real run can say whether the
promise is kept.
"""

from types import SimpleNamespace
from typing import Any

import pytest
from tamtree_kernel import PluginRegistry
from tamtree_kernel.contract import detect_drift, infer_schema_from_items
from tamtree_nodes.connectors._helpers import RESPONSE_SCHEMA
from tamtree_plugin_sdk import Item, PortSpec
from tamtree_plugin_sdk.contract import validate_schema

from ._contract import assert_matches_declaration


def _stock_manifests() -> dict[str, Any]:
    registry = PluginRegistry()
    registry.discover()
    return {name: impl.manifest for name, impl in registry.nodes().items()}


def test_every_declaration_is_in_dialect_and_self_consistent() -> None:
    declared = 0
    for name, manifest in _stock_manifests().items():
        for port in manifest.outputs:
            if not port.output_schema:
                continue
            declared += 1
            validate_schema(port.output_schema, where=f"{name}.{port.name}")
            properties = set(port.output_schema.get("properties") or {})
            required = set(port.output_schema.get("required") or [])
            assert required <= properties, (
                f"{name}.{port.name} requires {sorted(required - properties)}, "
                "which it never declares"
            )
    # A guard on the guard: if this drops to zero, every node stopped declaring
    # and every assertion above passed vacuously.
    assert declared >= 10


def test_the_connectors_share_one_response_shape() -> None:
    """Six connectors emit `response_item`; all six declare the schema that
    sits beside it, so the declaration cannot be updated for one and forgotten
    for the rest."""
    manifests = _stock_manifests()
    sharing = [
        name
        for name, manifest in manifests.items()
        if manifest.outputs and manifest.outputs[0].output_schema == RESPONSE_SCHEMA
    ]
    assert sorted(sharing) == [
        "tamtree.github_create_issue",
        "tamtree.gmail_send",
        "tamtree.google_sheets_append",
        "tamtree.notion_create_page",
        "tamtree.slack_post_message",
        "tamtree.telegram_send_message",
    ]


def test_the_guard_bites() -> None:
    """The check next to each node's tests is only worth its line if a wrong
    declaration fails it."""
    node = SimpleNamespace(
        manifest=SimpleNamespace(
            name="tamtree.fake",
            outputs=[
                PortSpec(
                    name="main",
                    output_schema={
                        "type": "object",
                        "properties": {"status": {"type": "integer"}},
                        "required": ["status"],
                    },
                )
            ],
        )
    )
    with pytest.raises(AssertionError, match="does not emit what it declares"):
        assert_matches_declaration(node, {"main": [Item.model_validate({"json": {"other": 1}})]})


def test_an_optional_field_a_run_skipped_does_not_bite() -> None:
    """The HTTP node's `body` is absent on a binary response, and that run is
    not a broken promise (see `detect_drift`)."""
    manifest = _stock_manifests()["tamtree.http_request"]
    schema = manifest.outputs[0].output_schema
    assert schema is not None
    observed = infer_schema_from_items([{"json": {"status": 200, "headers": {}}}])
    assert detect_drift(schema, observed) == []
