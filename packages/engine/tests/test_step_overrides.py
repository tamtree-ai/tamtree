"""flow-test-management R2: `apply_step_overrides`."""

from tamtree_engine.step_overrides import apply_step_overrides
from tamtree_kernel.flowdef import FlowDefinition

FLOW = FlowDefinition.model_validate(
    {
        "api_version": "tamtree.dev/v1",
        "flow_type": "pipeline",
        "nodes": [
            {"id": "start", "type": "tamtree.manual_trigger", "position": [0, 0]},
            {
                "id": "draft",
                "type": "tamtree.set",
                "params": {"fields": {"a": "1"}, "keep": True},
                "position": [1, 0],
            },
        ],
        "connections": [{"from_node": "start", "to_node": "draft"}],
        "nodes_in_order": ["start", "draft"],
    }
)


def test_replaces_named_params_and_keeps_the_rest() -> None:
    result = apply_step_overrides(FLOW, {"draft": {"fields": {"b": "2"}}})
    draft = next(node for node in result.nodes if node.id == "draft")
    assert draft.params == {"fields": {"b": "2"}, "keep": True}
    # The input definition is not changed.
    assert next(node for node in FLOW.nodes if node.id == "draft").params["fields"] == {"a": "1"}


def test_no_overrides_or_unknown_steps_return_the_definition_itself() -> None:
    assert apply_step_overrides(FLOW, {}) is FLOW
    assert apply_step_overrides(FLOW, {"gone": {"x": 1}, "draft": {}}) is FLOW
