"""§17.2 `ParamConstraint`: stored param combinations a node refuses at save
(added for the Cloud Function node, cloud-functions F2.5)."""

from typing import Any

import pytest
from tamtree_engine.graph import FlowValidationError, validate_flow
from tamtree_kernel import FlowDefinition
from tamtree_plugin_sdk import NodeManifest

MANIFEST = NodeManifest.model_validate(
    {
        "name": "test.fn",
        "display_name": "fn",
        "description": "test node",
        "category": "test",
        "kind": "action",
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [
            {"name": "batch", "label": "Calls", "type": "string", "default": "per_run"},
            {"name": "wait_for", "label": "Wait for", "type": "string", "default": "result"},
        ],
        "constraints": [
            {
                "when": {"batch": ["per_item"], "wait_for": ["callback"]},
                "message": "one call when waiting for a callback",
            }
        ],
    }
)


def _flow(**params: Any) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [{"id": "fn", "type": "test.fn", "position": (0.0, 0.0), "params": params}],
            "connections": [],
            "nodes_in_order": ["fn"],
        }
    )


def test_the_combination_is_refused_naming_the_node_and_field() -> None:
    with pytest.raises(FlowValidationError) as caught:
        validate_flow(_flow(batch="per_item", wait_for="callback"), {"test.fn": MANIFEST})
    [issue] = caught.value.issues
    assert issue.message == "one call when waiting for a callback"
    assert (issue.node_id, issue.field) == ("fn", "batch")


def test_an_unset_param_counts_as_its_default() -> None:
    validate_flow(_flow(wait_for="callback"), {"test.fn": MANIFEST})  # batch defaults per_run


def test_an_expression_is_not_known_until_the_run() -> None:
    validate_flow(_flow(batch="{{ $vars.batch }}", wait_for="callback"), {"test.fn": MANIFEST})


def test_a_constraint_must_name_declared_params() -> None:
    with pytest.raises(ValueError, match="unknown params"):
        NodeManifest.model_validate(
            {
                **MANIFEST.model_dump(),
                "constraints": [{"when": {"nope": [1]}, "message": "x"}],
            }
        )
