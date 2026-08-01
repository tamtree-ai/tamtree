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
    ValidationIssue,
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
    # A single-call AI step: `ai_root` kind (like LLM Chat/Classify/Extract/
    # Embed) but NOT a crew lead — the state the crew rules must reject as a root.
    "test.llm": _manifest(name="test.llm", kind="ai_root"),
    # The Agent step (`tamtree.agent_step`): `ai_root` with an `agent_id`, i.e.
    # a node that looks like the lead in every way the crew rules care about
    # except its type. Kept distinct from `test.llm` so the "pasted into a crew"
    # case reads as itself.
    "test.agent_step": _manifest(
        name="test.agent_step",
        display_name="Agent step",
        category="AI",
        kind="ai_root",
        params=[{"name": "agent_id", "label": "Agent", "type": "agent_reference"}],
    ),
}

# Which `ai_root` types count as a crew lead here (injected policy, CP-CC1):
# the two synthetic agent roots. `test.llm` is deliberately excluded so the
# "LLM Chat as the only AI node" case is rejected.
CREW_LEAD_TYPES = frozenset({"test.agent", "test.agent_root"})

FIXTURES = sorted(GRAPHS_DIR.glob("*.json"))


def _load(path: Path) -> tuple[dict[str, Any], FlowDefinition]:
    fixture = json.loads(path.read_text())
    return fixture, FlowDefinition.model_validate(fixture["definition"])


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.stem)
def test_fixture(path: Path) -> None:
    fixture, definition = _load(path)
    if fixture.get("expect") == "valid":
        validate_flow(definition, MANIFESTS, crew_lead_types=CREW_LEAD_TYPES)
        return
    with pytest.raises(FlowValidationError) as excinfo:
        validate_flow(definition, MANIFESTS, crew_lead_types=CREW_LEAD_TYPES)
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


# -- WS5 crew topology rules (§17.10, Task 1.2 / DoD-1) -------------------------


def _crew_node(node_id: str, node_type: str) -> dict[str, Any]:
    return {"id": node_id, "type": node_type, "position": [0.0, 0.0]}


def _crew(*nodes: dict[str, Any], flow_type: str = "crew") -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": flow_type,
            "nodes": list(nodes),
            "connections": [],
            "nodes_in_order": [node["id"] for node in nodes],
        }
    )


def _crew_issues(definition: FlowDefinition) -> list[ValidationIssue]:
    with pytest.raises(FlowValidationError) as excinfo:
        validate_flow(definition, MANIFESTS, crew_lead_types=CREW_LEAD_TYPES)
    return excinfo.value.issues


def test_crew_with_one_agent_lead_is_valid() -> None:
    validate_flow(
        _crew(_crew_node("lead", "test.agent")), MANIFESTS, crew_lead_types=CREW_LEAD_TYPES
    )


def test_crew_with_no_agent_is_rejected() -> None:
    issues = _crew_issues(_crew(_crew_node("m", "test.model")))
    assert any("runs its lead agent" in i.message and i.node_id is None for i in issues)


def test_crew_with_llm_chat_as_only_ai_node_is_rejected() -> None:
    # The regression the whole rule exists for: `test.llm` is `ai_root` but not a
    # lead, so `load_crew` (which matches on kind alone) would silently pick it.
    # Validation must forbid the state.
    issues = _crew_issues(_crew(_crew_node("chat", "test.llm")))
    assert any(i.node_id is None and "lead agent" in i.message for i in issues)  # no lead
    assert any(i.node_id == "chat" and "never run" in i.message for i in issues)  # dead step


def test_crew_with_two_agents_flags_only_the_extra() -> None:
    issues = _crew_issues(_crew(_crew_node("a", "test.agent"), _crew_node("b", "test.agent")))
    extras = [i for i in issues if "one lead" in i.message]
    assert [i.node_id for i in extras] == ["b"]


def test_crew_rejects_a_trigger() -> None:
    issues = _crew_issues(_crew(_crew_node("lead", "test.agent"), _crew_node("t", "test.trigger")))
    assert any(i.node_id == "t" and "triggers" in i.message for i in issues)


def test_crew_rejects_a_dead_action_step() -> None:
    issues = _crew_issues(_crew(_crew_node("lead", "test.agent"), _crew_node("s", "test.set")))
    assert any(i.node_id == "s" and "never run" in i.message for i in issues)


def test_crew_rejects_an_agent_step_pasted_into_it() -> None:
    # Task 2.3: the Agent step is `ai_root` + `agent_id`, so it reads like a lead
    # — but its type is not a lead type, so `_check_crew` already calls it a dead
    # step. No new rule; this pins that an otherwise-valid crew (lead present)
    # flags the pasted step and nothing else, so the copy the author sees names
    # the real problem.
    issues = _crew_issues(
        _crew(_crew_node("lead", "test.agent"), _crew_node("step", "test.agent_step"))
    )
    assert [i.node_id for i in issues] == ["step"]
    assert "never run" in issues[0].message


def test_crew_allows_ai_sub_cluster_attachments() -> None:
    # A lead plus an `ai_sub` attachment (the port-cluster shape the golden
    # fixtures exercise) stays valid — attachments are not dead steps.
    validate_flow(
        _crew(_crew_node("lead", "test.agent"), _crew_node("model", "test.model")),
        MANIFESTS,
        crew_lead_types=CREW_LEAD_TYPES,
    )


def test_pipeline_gets_no_crew_rules() -> None:
    # `test.agent` (ai_root) and `test.set` as plain pipeline steps: a pipeline
    # is validated exactly as before — no lead requirement, no dead-step flag
    # (IC3). This is what keeps `tamtree.agent`-as-a-step legal in pipelines.
    validate_flow(
        _crew(_crew_node("a", "test.agent"), _crew_node("s", "test.set"), flow_type="pipeline"),
        MANIFESTS,
        crew_lead_types=CREW_LEAD_TYPES,
    )
