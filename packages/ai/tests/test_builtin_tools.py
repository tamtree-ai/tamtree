"""CE4: the built-in tool registry and its native specs."""

import pytest
from pydantic import ValidationError
from tamtree_ai.builtin_tools import (
    BUILTIN_TOOLS,
    DEFAULT_BUILTIN_TOOLS,
    BuiltinToolEntry,
    builtin_tool_specs,
    with_builtin_tools,
)
from tamtree_plugin_sdk.tools import ToolSpec


def test_ids_are_provider_safe_and_defaults_are_read_only() -> None:
    for tool_id, tool in BUILTIN_TOOLS.items():
        assert tool.id == tool_id
        assert tool_id.replace("_", "").replace("-", "").isalnum()
    # D5: what a new agent starts with never needs approval.
    assert all(not BUILTIN_TOOLS[tool_id].side_effecting for tool_id in DEFAULT_BUILTIN_TOOLS)


def test_specs_carry_the_policy_flags() -> None:
    specs = builtin_tool_specs(
        [
            BuiltinToolEntry(id="http_request", allow_autonomous=True),
            BuiltinToolEntry(id="current_datetime"),
        ]
    )
    by_id = {spec.id: spec for spec in specs}
    request = by_id["http_request"]
    assert request.kind == "native"
    assert request.entrypoint == "builtin.http_request"
    assert request.side_effecting and request.untrusted_source and request.allow_autonomous
    clock = by_id["current_datetime"]
    assert not clock.side_effecting and not clock.untrusted_source
    # The model is told the declared schema, not the open-object fallback.
    assert request.advertised_input_schema()["required"] == ["method", "url"]


def test_a_repeated_id_binds_once() -> None:
    specs = builtin_tool_specs(
        [BuiltinToolEntry(id="web_fetch"), BuiltinToolEntry(id="web_fetch", allow_autonomous=True)]
    )
    assert [(spec.id, spec.allow_autonomous) for spec in specs] == [("web_fetch", False)]


def test_unknown_id_is_refused() -> None:
    with pytest.raises(ValidationError, match="web_fetch"):
        BuiltinToolEntry.model_validate({"id": "web_scrape"})


def test_with_builtin_tools_never_doubles_an_id() -> None:
    catalog = ToolSpec(id="web_fetch", kind="native", entrypoint="custom.fetch")
    bound = with_builtin_tools(
        [catalog], [BuiltinToolEntry(id="web_fetch"), BuiltinToolEntry(id="current_datetime")]
    )
    assert [(spec.id, spec.entrypoint) for spec in bound] == [
        ("web_fetch", "custom.fetch"),
        ("current_datetime", "builtin.current_datetime"),
    ]
