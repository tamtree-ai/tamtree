"""P1.2 acceptance: fixture suite of valid/invalid graphs; order stable
across repeated parses; errors carry node id + reason; branch pruning."""

import json
from pathlib import Path
from typing import Any

import pytest
from tamtree_engine import (
    ExecutionPlan,
    FlowValidationError,
    StepOutcome,
    compute_execution_order,
    partial_run_nodes,
    validate_flow,
)
from tamtree_sdk import FlowDefinition, Item, NodeManifest

GRAPHS_DIR = Path(__file__).parent / "data" / "graphs"


def _manifest(**overrides: Any) -> NodeManifest:
    base: dict[str, Any] = {
        "display_name": "Test",
        "description": "test node",
        "category": "test",
        "kind": "action",
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [],
    }
    return NodeManifest.model_validate(base | overrides)


MANIFESTS = {
    "test.trigger": _manifest(name="test.trigger", kind="trigger", inputs=[]),
    "test.set": _manifest(
        name="test.set",
        params=[{"name": "value", "label": "Value", "type": "string"}],
    ),
    "test.if": _manifest(
        name="test.if",
        params=[{"name": "condition", "label": "Condition", "type": "string"}],
        outputs=[{"name": "true"}, {"name": "false"}],
    ),
    "test.slack": _manifest(
        name="test.slack",
        params=[
            {"name": "channel", "label": "Channel", "type": "string"},
            {"name": "text", "label": "Text", "type": "string"},
        ],
        credentials=[{"type": "slack_api"}],
    ),
    "test.agent_root": _manifest(
        name="test.agent_root",
        kind="ai_root",
        inputs=[{"name": "main"}, {"name": "ai_model", "type": "ai_model"}],
    ),
    # Synthetic ai_root with the full attachment-port cluster, kept for
    # validator port-cluster coverage (the real `tamtree.agent` node no longer
    # exposes ai_* ports — its lead is a referenced agent).
    "test.agent": _manifest(
        name="test.agent",
        display_name="Agent",
        description="Synthetic crew lead with the full ai_* attachment-port cluster.",
        category="AI",
        kind="ai_root",
        inputs=[
            {"name": "main"},
            {"name": "ai_model", "type": "ai_model"},
            {"name": "ai_tool", "type": "ai_tool"},
            {"name": "ai_skill", "type": "ai_skill"},
            {"name": "ai_knowledge", "type": "ai_knowledge"},
            {"name": "ai_persona", "type": "ai_persona"},
            {"name": "ai_guardrail", "type": "ai_guardrail"},
            {"name": "ai_memory", "type": "ai_memory"},
        ],
        params=[
            {
                "name": "instructions",
                "label": "Instructions",
                "type": "string",
                "default": "You are the lead agent of this crew.",
            },
            {
                "name": "model_profile",
                "label": "Model",
                "type": "string",
                "description": "Model profile name; blank uses the workspace default.",
            },
            {"name": "members", "label": "Members", "type": "json", "default": []},
            {"name": "tools", "label": "Tools", "type": "json", "default": []},
            {
                "name": "allow_general_subagents",
                "label": "Allow general subagents",
                "type": "boolean",
                "default": False,
            },
            {"name": "max_iterations", "label": "Max iterations", "type": "number", "default": 40},
            {
                "name": "segment_max_turns",
                "label": "Segment max turns",
                "type": "number",
                "default": 10,
            },
            {
                "name": "human_input_timeout_s",
                "label": "Human input timeout (seconds)",
                "type": "number",
                "default": 86_400.0,
            },
            {
                "name": "timeout_default",
                "label": "Timeout default message",
                "type": "string",
                "default": "No human reply arrived in time; continue with your best judgment.",
            },
        ],
    ),
    "test.model": _manifest(
        name="test.model",
        kind="ai_sub",
        inputs=[],
        outputs=[{"name": "ai_model", "type": "ai_model"}],
    ),
}

FIXTURES = sorted(GRAPHS_DIR.glob("*.json"))


def _load(path: Path) -> tuple[dict[str, Any], FlowDefinition]:
    fixture = json.loads(path.read_text())
    return fixture, FlowDefinition.model_validate(fixture["definition"])


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.stem)
def test_fixture(path: Path) -> None:
    fixture, definition = _load(path)
    if fixture.get("expect") == "valid":
        validate_flow(definition, MANIFESTS)
        return
    with pytest.raises(FlowValidationError) as excinfo:
        validate_flow(definition, MANIFESTS)
    issues = excinfo.value.issues
    for expected in fixture["expect_errors"]:
        matches = [
            issue
            for issue in issues
            if expected["contains"] in issue.message and issue.node_id == expected.get("node_id")
        ]
        assert matches, f"{path.stem}: no issue matching {expected}; got {issues}"


def test_fixture_suite_covers_both_outcomes() -> None:
    names = [path.stem for path in FIXTURES]
    assert sum(name.startswith("valid") for name in names) >= 3
    assert sum(name.startswith("invalid") for name in names) >= 8


def test_execution_order_is_stable_across_repeated_parses() -> None:
    path = GRAPHS_DIR / "valid_branch.json"
    orders = set()
    for _ in range(5):
        _, definition = _load(path)
        orders.add(tuple(compute_execution_order(definition, MANIFESTS)))
    assert len(orders) == 1


def test_execution_order_ignores_connection_listing_order() -> None:
    fixture, definition = _load(GRAPHS_DIR / "valid_branch.json")
    baseline = compute_execution_order(definition, MANIFESTS)

    shuffled = fixture["definition"] | {
        "connections": list(reversed(fixture["definition"]["connections"]))
    }
    assert compute_execution_order(FlowDefinition.model_validate(shuffled), MANIFESTS) == baseline


def test_validation_error_message_carries_node_id_and_reason() -> None:
    _, definition = _load(GRAPHS_DIR / "invalid_missing_credential.json")
    with pytest.raises(FlowValidationError, match=r"node 'notify'.*slack_api"):
        validate_flow(definition, MANIFESTS)


def test_branch_pruning_via_should_run() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_branch.json")
    plan = ExecutionPlan(definition, MANIFESTS)

    results = {
        "trigger": StepOutcome(status="succeeded", emitted_ports=frozenset({"main"})),
        "route": StepOutcome(status="succeeded", emitted_ports=frozenset({"true"})),
    }
    assert plan.should_run("yes", results)
    assert not plan.should_run("no", results)

    # The join runs as soon as any taken branch emitted on its inbound port.
    results["yes"] = StepOutcome(status="succeeded", emitted_ports=frozenset({"main"}))
    assert plan.should_run("join", results)


def test_source_nodes_always_run_and_on_error_reads_settings() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_linear.json")
    plan = ExecutionPlan(definition, MANIFESTS)
    assert plan.should_run("trigger", {})
    assert plan.on_error("set") == "stop"
    assert plan.error_outcome().emitted_ports == frozenset({"error"})
    assert [node.id for node in plan.nodes_in_order] == ["trigger", "set", "notify"]


def test_pruned_upstream_blocks_downstream() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_linear.json")
    plan = ExecutionPlan(definition, MANIFESTS)
    # `set` never ran (absent from results) -> notify must not run.
    results = {"trigger": StepOutcome(status="succeeded", emitted_ports=frozenset({"main"}))}
    assert not plan.should_run("notify", results)


def test_partial_run_nodes_downstream_set_and_pinned_boundary() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_branch.json")
    included, boundary = partial_run_nodes(definition, MANIFESTS, "yes")
    assert included == {"yes", "join"}
    # `join` is also fed by `no`, so both branch sources need pins.
    assert boundary == {"route", "no"}

    included, boundary = partial_run_nodes(definition, MANIFESTS, "trigger")
    assert included == {"trigger", "route", "yes", "no", "join"}
    assert boundary == set()


def test_pinned_data_must_reference_flow_nodes() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_linear.json")
    pinned = definition.model_copy(
        update={"pinned_data": {"ghost": [Item.model_validate({"json": {"x": 1}})]}}
    )
    with pytest.raises(FlowValidationError, match=r"node 'ghost'.*not in the flow"):
        validate_flow(pinned, MANIFESTS)
