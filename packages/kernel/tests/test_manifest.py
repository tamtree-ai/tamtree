from typing import Any

import pytest
from pydantic import ValidationError
from tamtree_plugin_sdk import NodeManifest, ParamField, ParamOption, PortSpec


def slack_manifest(**overrides: Any) -> NodeManifest:
    data: dict[str, Any] = {
        "name": "tamtree-nodes.slack",
        "display_name": "Slack",
        "description": "Send messages to Slack",
        "category": "communication",
        "kind": "action",
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}, {"name": "error", "type": "error"}],
        "params": [
            {
                "name": "channel",
                "label": "Channel",
                "type": "string",
                "required": True,
            },
            {
                "name": "resource",
                "label": "Resource",
                "type": "options",
                "options": [{"value": "message", "label": "Message"}],
            },
            {
                "name": "text",
                "label": "Text",
                "type": "string",
                "display_options": {"show": {"resource": ["message"]}},
            },
        ],
        "credentials": [{"type": "slack_api"}],
    }
    data.update(overrides)
    return NodeManifest.model_validate(data)


def test_valid_manifest_builds() -> None:
    manifest = slack_manifest()
    assert manifest.version == 1
    assert manifest.outputs[1].type == "error"
    assert manifest.params[1].options == [ParamOption(value="message", label="Message")]


def test_bad_port_type_rejected() -> None:
    with pytest.raises(ValidationError):
        PortSpec.model_validate({"name": "main", "type": "banana"})


def test_bad_param_type_rejected() -> None:
    with pytest.raises(ValidationError):
        ParamField.model_validate({"name": "x", "label": "X", "type": "dropdown"})


def test_bad_kind_rejected() -> None:
    with pytest.raises(ValidationError):
        slack_manifest(kind="widget")


def test_options_param_requires_options_or_loader() -> None:
    with pytest.raises(ValidationError, match="options"):
        ParamField.model_validate({"name": "res", "label": "Resource", "type": "options"})


def test_options_param_with_load_options_method_is_valid() -> None:
    field = ParamField.model_validate(
        {
            "name": "channel",
            "label": "Channel",
            "type": "options",
            "load_options_method": "list_channels",
        }
    )
    assert field.load_options_method == "list_channels"


def test_duplicate_output_port_names_rejected() -> None:
    with pytest.raises(ValidationError, match="duplicate"):
        slack_manifest(outputs=[{"name": "main"}, {"name": "main"}])


def test_duplicate_param_names_rejected() -> None:
    with pytest.raises(ValidationError, match="duplicate"):
        slack_manifest(
            params=[
                {"name": "text", "label": "Text", "type": "string"},
                {"name": "text", "label": "Text 2", "type": "string"},
            ]
        )


def test_unknown_manifest_field_rejected() -> None:
    with pytest.raises(ValidationError):
        slack_manifest(colour="green")


def test_max_connections_and_required_ports() -> None:
    port = PortSpec.model_validate(
        {"name": "ai_tool", "type": "ai_tool", "required": True, "max_connections": 8}
    )
    assert port.required is True
    assert port.max_connections == 8
