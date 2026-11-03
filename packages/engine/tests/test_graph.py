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
    check_crew_agents,
    check_step_timeouts,
    compute_execution_order,
    node_refs,
    partial_run_nodes,
    scoped_plan,
    upstream_to_run,
    validate_flow,
)
from tamtree_engine.graph import coerce_variable, coerce_variable_updates
from tamtree_kernel import FlowDefinition, VariableSpec
from tamtree_kernel.errors import ErrorCategory
from tamtree_plugin_sdk import Item, NodeManifest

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


def test_note_field_is_ignored_by_the_engine() -> None:
    """W4: `NodeInstance.note` is presentation only — same contract as
    `position` — so a noted definition must validate and execute identically
    to the unnoted one it was copied from."""
    fixture, definition = _load(GRAPHS_DIR / "valid_branch.json")
    baseline_order = compute_execution_order(definition, MANIFESTS)
    baseline_plan = ExecutionPlan(definition, MANIFESTS)

    note = "ask finance before changing the threshold"
    noted_nodes = [
        node | {"note": note} if node["id"] == "route" else node
        for node in fixture["definition"]["nodes"]
    ]
    noted = FlowDefinition.model_validate(fixture["definition"] | {"nodes": noted_nodes})

    validate_flow(noted, MANIFESTS, crew_lead_types=CREW_LEAD_TYPES)
    assert compute_execution_order(noted, MANIFESTS) == baseline_order

    noted_plan = ExecutionPlan(noted, MANIFESTS)
    assert [node.id for node in noted_plan.nodes_in_order] == [
        node.id for node in baseline_plan.nodes_in_order
    ]
    results = {
        "trigger": StepOutcome(status="succeeded", emitted_ports=frozenset({"main"})),
        "route": StepOutcome(status="succeeded", emitted_ports=frozenset({"true"})),
    }
    assert noted_plan.should_run("yes", results) == baseline_plan.should_run("yes", results)
    assert noted_plan.should_run("no", results) == baseline_plan.should_run("no", results)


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


def test_upstream_to_run_walks_back_through_unpinned_steps_to_the_pins() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_branch.json")
    # Right after the trigger: an unpinned trigger simply runs.
    assert upstream_to_run(definition, MANIFESTS, "route") == {"trigger"}
    # Both branch sources feed `join`, and nothing is pinned: all of it runs.
    assert upstream_to_run(definition, MANIFESTS, "yes") == {"trigger", "route", "no"}
    # A pin stops the walk: `route` is the data, so nothing behind it runs.
    pinned = definition.model_copy(
        update={"pinned_data": {"route": [Item.model_validate({"json": {"x": 1}})]}}
    )
    assert upstream_to_run(pinned, MANIFESTS, "yes") == {"no"}
    # From the trigger itself there is nothing upstream.
    assert upstream_to_run(definition, MANIFESTS, "trigger") == set()


def test_scoped_plan_step_scope_runs_the_step_and_its_unknown_upstream_only() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_branch.json")
    plan = scoped_plan(definition, MANIFESTS, scope="step", start_node_id="yes")
    # `yes` reads only `route`; nothing downstream (`join`) and no sibling runs.
    assert plan.executes == {"trigger", "route", "yes"}
    assert plan.sources["join"] == "skipped"
    assert plan.sources["no"] == "skipped"


def test_scoped_plan_mock_beats_pin_beats_recorded_and_start_always_runs() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_branch.json")
    pinned = definition.model_copy(
        update={
            "pinned_data": {
                "route": [Item.model_validate({"json": {"x": 1}})],
                "yes": [Item.model_validate({"json": {"x": 2}})],
            }
        }
    )
    plan = scoped_plan(
        pinned,
        MANIFESTS,
        scope="from",
        start_node_id="yes",
        mocked={"route"},
        recorded={"route", "no", "trigger", "yes"},
    )
    assert plan.sources["route"] == "mocked"
    assert plan.sources["no"] == "recorded"
    assert plan.sources["yes"] == "run"  # pinned, but it is the start
    assert plan.executes == {"yes", "join"}
    assert set(plan.precompleted()) == {"route", "no", "trigger"}


def test_scoped_plan_whole_flow_runs_a_pinned_trigger_and_ignores_records() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_branch.json")
    pinned = definition.model_copy(
        update={"pinned_data": {"trigger": [Item.model_validate({"json": {"x": 1}})]}}
    )
    plan = scoped_plan(pinned, MANIFESTS, scope="flow", start_node_id=None, recorded={"route"})
    assert plan.executes == {"trigger", "route", "yes", "no", "join"}


# -- resume-plan R4: rerun and stop_before -----------------------------------


def test_scoped_plan_rerun_runs_a_recorded_step_without_rerunning_what_follows() -> None:
    # StickStage's shape: `set` changed since the run, `notify` is the start.
    # Re-running `set` must not re-run the recorded steps around it.
    _, definition = _load(GRAPHS_DIR / "valid_linear.json")
    recorded = {"trigger", "set"}
    plan = scoped_plan(
        definition, MANIFESTS, scope="from", start_node_id="notify", recorded=recorded
    )
    assert plan.executes == {"notify"}
    plan = scoped_plan(
        definition,
        MANIFESTS,
        scope="from",
        start_node_id="notify",
        recorded=recorded,
        rerun={"trigger"},
    )
    assert plan.executes == {"trigger", "notify"}
    assert plan.sources["set"] == "recorded"  # downstream of a re-run, still kept


def test_scoped_plan_rerun_brings_its_unknown_upstream_and_beats_a_mock_or_pin() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_linear.json")
    plan = scoped_plan(
        definition, MANIFESTS, scope="from", start_node_id="notify", recorded={"set"}, rerun={"set"}
    )
    # `set` runs again and nothing recorded `trigger`, so it runs first.
    assert plan.executes == {"trigger", "set", "notify"}
    pinned = definition.model_copy(
        update={"pinned_data": {"set": [Item.model_validate({"json": {"x": 1}})]}}
    )
    plan = scoped_plan(
        pinned,
        MANIFESTS,
        scope="step",
        start_node_id="notify",
        mocked={"trigger"},
        rerun={"set", "trigger"},
    )
    assert plan.sources["set"] == "run"
    assert plan.sources["trigger"] == "run"


def test_scoped_plan_stop_before_ends_the_run_before_a_step_and_what_only_it_feeds() -> None:
    _, linear = _load(GRAPHS_DIR / "valid_linear.json")
    plan = scoped_plan(linear, MANIFESTS, scope="flow", start_node_id=None, stop_before={"set"})
    assert plan.executes == {"trigger"}
    assert plan.sources["set"] == "stopped"
    assert plan.sources["notify"] == "stopped"
    assert plan.precompleted() == []

    _, branch = _load(GRAPHS_DIR / "valid_branch.json")
    # `join` still has a live source in `no`, so it runs on that branch.
    plan = scoped_plan(branch, MANIFESTS, scope="flow", start_node_id=None, stop_before={"yes"})
    assert plan.sources["yes"] == "stopped"
    assert plan.sources["join"] == "run"
    plan = scoped_plan(
        branch, MANIFESTS, scope="flow", start_node_id=None, stop_before={"yes", "no"}
    )
    assert plan.sources["join"] == "stopped"


def test_scoped_plan_never_stops_the_start_or_a_covered_step() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_linear.json")
    plan = scoped_plan(
        definition,
        MANIFESTS,
        scope="from",
        start_node_id="set",
        recorded={"trigger"},
        stop_before={"set", "trigger"},
    )
    assert plan.sources["set"] == "run"
    assert plan.sources["trigger"] == "recorded"
    assert plan.sources["notify"] == "run"


def _with_params(definition: FlowDefinition, **params: dict[str, Any]) -> FlowDefinition:
    data = definition.model_dump(mode="json", by_alias=True)
    for node in data["nodes"]:
        node["params"] = {**(node.get("params") or {}), **params.get(node["id"], {})}
    return FlowDefinition.model_validate(data)


def test_node_refs_finds_every_named_step_in_nested_params() -> None:
    params = {
        "value": "{{ $node(\"settings\").json['bucket'] }}",
        "rows": [{"v": "{{ $node('if_1', 'true').json }}"}, {"v": "{{ $json.x }}"}],
        "n": 3,
    }
    assert node_refs(params) == {"settings", "if_1"}


def test_upstream_to_run_follows_a_node_reference_past_a_mock() -> None:
    # The hosted bug: `set` is mocked, so the wired walk from `notify` stops
    # there; `notify` still reads `$node("trigger")`, which must run.
    _, definition = _load(GRAPHS_DIR / "valid_linear.json")
    refs = _with_params(definition, notify={"text": '{{ $node("trigger").json.x }}'})
    plan = scoped_plan(refs, MANIFESTS, scope="step", start_node_id="notify", mocked={"set"})
    assert plan.executes == {"trigger", "notify"}
    assert plan.sources["set"] == "mocked"
    # Without the reference the mock is the whole story, as before.
    plan = scoped_plan(definition, MANIFESTS, scope="step", start_node_id="notify", mocked={"set"})
    assert plan.executes == {"notify"}


def test_upstream_to_run_follows_references_transitively_and_stops_at_covered() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_branch.json")
    # Both of `join`'s wired sources are mocked, but it reads `$node("route")`:
    # `route` runs, and so does the trigger it is wired from.
    refs = _with_params(definition, join={"x": "{{ $node('route').json }}"})
    mocked = {"yes", "no"}
    plan = scoped_plan(refs, MANIFESTS, scope="step", start_node_id="join", mocked=mocked)
    assert plan.executes == {"trigger", "route", "join"}
    # A pin on the referenced step is its data: the walk stops there.
    pinned = refs.model_copy(
        update={"pinned_data": {"route": [Item.model_validate({"json": {"x": 1}})]}}
    )
    plan = scoped_plan(pinned, MANIFESTS, scope="step", start_node_id="join", mocked=mocked)
    assert plan.executes == {"join"}
    assert plan.sources["route"] == "pinned"


def test_upstream_to_run_ignores_references_downstream_or_unknown() -> None:
    _, definition = _load(GRAPHS_DIR / "valid_linear.json")
    # `set` names its own downstream (`notify`) and a step the flow lacks.
    refs = _with_params(definition, set={"v": "{{ $node('notify').json }} {{ $node('ghost') }}"})
    assert upstream_to_run(refs, MANIFESTS, "set", scope="step") == {"trigger"}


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


# -- T4.1 one error language --------------------------------------------------


class TestIssuesSpeakTheRunTaxonomy:
    """A publish-time defect and a run-time fault use one vocabulary, so the
    editor can render a rejected publish with the run banner's machinery."""

    def test_a_structural_defect_is_a_workflow_error_with_coordinates(self) -> None:
        _, definition = _load(GRAPHS_DIR / "invalid_missing_credential.json")
        with pytest.raises(FlowValidationError) as excinfo:
            validate_flow(definition, MANIFESTS)
        record = excinfo.value.issues[0].to_error_record()
        assert record.code == "workflow.invalid_definition"
        assert record.category is ErrorCategory.WORKFLOW
        # The slot is the coordinate the inspector opens on — a node id alone
        # would land the author on the node with nothing highlighted.
        assert (record.node_id, record.field) == ("notify", "slack_api")

    def test_a_crew_with_no_lead_carries_the_code_the_run_would_have_failed_with(self) -> None:
        # `load_crew` raises `workflow.missing_agent_root` at run time; publish
        # must not invent a second name for the same defect.
        issues = _crew_issues(_crew(_crew_node("m", "test.model")))
        no_lead = [issue for issue in issues if issue.node_id is None]
        assert [issue.code for issue in no_lead] == ["workflow.missing_agent_root"]

    def test_every_issue_a_flow_can_produce_classifies_as_the_tenants(self) -> None:
        # The whole of `validate_flow` is about the tenant's own definition, so
        # no rule here may ever hand an author a `platform.*` code — that would
        # tell them their editable mistake is our bug. Swept over every invalid
        # fixture rather than asserted rule by rule, so a rule added tomorrow is
        # covered the day it lands.
        seen = 0
        for path in FIXTURES:
            fixture, definition = _load(path)
            if fixture.get("expect") == "valid":
                continue
            with pytest.raises(FlowValidationError) as excinfo:
                validate_flow(definition, MANIFESTS, crew_lead_types=CREW_LEAD_TYPES)
            for issue in excinfo.value.issues:
                assert issue.to_error_record().category in (
                    ErrorCategory.WORKFLOW,
                    ErrorCategory.RESOURCE,
                ), f"{path.stem}: {issue.code}"
                seen += 1
        assert seen > 0


# -- §6.7 workflow variables (Phase 6) ----------------------------------------

VARIABLE_MANIFESTS = {
    **MANIFESTS,
    "tamtree.set_variable": _manifest(
        name="tamtree.set_variable",
        params=[{"name": "assignments", "label": "Set", "type": "json"}],
    ),
}


def _variables_flow(
    variables: list[dict[str, Any]], assignments: dict[str, Any] | None = None
) -> FlowDefinition:
    nodes: list[dict[str, Any]] = [{"id": "start", "type": "test.trigger", "position": (0.0, 0.0)}]
    connections: list[dict[str, Any]] = []
    order = ["start"]
    if assignments is not None:
        nodes.append(
            {
                "id": "write",
                "type": "tamtree.set_variable",
                "position": (200.0, 0.0),
                "params": {"assignments": assignments},
            }
        )
        connections.append({"from_node": "start", "to_node": "write"})
        order.append("write")
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": nodes,
            "connections": connections,
            "nodes_in_order": order,
            "variables": variables,
        }
    )


def test_a_declaration_is_identifier_shaped_by_the_model_itself() -> None:
    # Enforced by `VariableSpec`, so a definition cannot reach `validate_flow`
    # carrying a name the expression language could never address.
    with pytest.raises(ValueError, match="String should match pattern"):
        FlowDefinition.model_validate(
            {
                "flow_type": "pipeline",
                "nodes": [],
                "connections": [],
                "nodes_in_order": [],
                "variables": [{"name": "not a name", "type": "string"}],
            }
        )


def test_duplicate_declarations_are_rejected() -> None:
    flow = _variables_flow(
        [
            {"name": "flag", "type": "string"},
            {"name": "flag", "type": "number"},
        ]
    )
    with pytest.raises(FlowValidationError, match="declared twice"):
        validate_flow(flow, VARIABLE_MANIFESTS)


def test_a_default_must_match_its_declared_type() -> None:
    flow = _variables_flow([{"name": "retries", "type": "number", "default": "lots"}])
    with pytest.raises(FlowValidationError, match="declared as number"):
        validate_flow(flow, VARIABLE_MANIFESTS)
    # A boolean is not a number here, even though Python says a bool is an int.
    flow = _variables_flow([{"name": "retries", "type": "number", "default": True}])
    with pytest.raises(FlowValidationError, match="declared as number"):
        validate_flow(flow, VARIABLE_MANIFESTS)
    # No default at all is fine: it starts unset, which reads as None.
    validate_flow(_variables_flow([{"name": "retries", "type": "number"}]), VARIABLE_MANIFESTS)


def test_writing_an_undeclared_variable_is_rejected_at_save() -> None:
    """D-V7: a typo fails in the editor, not at 3am in a production run."""
    flow = _variables_flow(
        [{"name": "draft_ready", "type": "string"}],
        assignments={"draft_redy": "YES"},
    )
    with pytest.raises(FlowValidationError, match="not declared on this flow") as exc:
        validate_flow(flow, VARIABLE_MANIFESTS)
    issue = exc.value.issues[0]
    assert issue.node_id == "write"  # anchored to the node the author must fix
    assert "draft_ready" in issue.message  # and it names what *is* declared


def test_writing_a_declared_variable_validates() -> None:
    flow = _variables_flow(
        [{"name": "draft_ready", "type": "string", "default": "NO"}],
        assignments={"draft_ready": '{{ $json["approved"] }}'},
    )
    validate_flow(flow, VARIABLE_MANIFESTS)


def test_a_flow_declaring_nothing_is_unaffected() -> None:
    validate_flow(_variables_flow([]), VARIABLE_MANIFESTS)


# -- §WS2 Loop (Phase 7) ------------------------------------------------------

LOOP_MANIFESTS = {
    **MANIFESTS,
    "tamtree.loop": _manifest(
        name="tamtree.loop",
        outputs=[{"name": "main"}, {"name": "failed"}],
        params=[
            {"name": "flow_id", "label": "Loop body", "type": "string"},
            {
                "name": "mode",
                "label": "Repeat",
                "type": "options",
                "default": "for_each",
                "options": [
                    {"value": "for_each", "label": "Once per batch"},
                    {"value": "while", "label": "While a condition holds"},
                ],
            },
            {"name": "condition", "label": "Repeat while", "type": "string", "default": ""},
            {"name": "batch_size", "label": "Items per pass", "type": "number", "default": 1},
        ],
    ),
}


def _loop_flow(node_id: str = "lp", **params: Any) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "start", "type": "test.trigger", "position": (0.0, 0.0)},
                {
                    "id": node_id,
                    "type": "tamtree.loop",
                    "position": (200.0, 0.0),
                    "params": {"flow_id": "flow-body"} | params,
                },
            ],
            "connections": [{"from_node": "start", "to_node": node_id}],
            "nodes_in_order": ["start", node_id],
        }
    )


def test_a_for_each_loop_validates() -> None:
    validate_flow(_loop_flow(), LOOP_MANIFESTS)
    validate_flow(_loop_flow(mode="while", condition="{{ True }}"), LOOP_MANIFESTS)


def test_a_while_loop_needs_a_condition() -> None:
    with pytest.raises(FlowValidationError, match="needs that condition"):
        validate_flow(_loop_flow(mode="while"), LOOP_MANIFESTS)
    with pytest.raises(FlowValidationError, match="needs that condition"):
        validate_flow(_loop_flow(mode="while", condition="   "), LOOP_MANIFESTS)


def test_a_loop_needs_a_body_flow() -> None:
    with pytest.raises(FlowValidationError, match="pick the flow"):
        validate_flow(_loop_flow(flow_id=""), LOOP_MANIFESTS)


def test_a_batch_of_no_items_is_rejected() -> None:
    with pytest.raises(FlowValidationError, match="at least one item per pass"):
        validate_flow(_loop_flow(batch_size=0), LOOP_MANIFESTS)
    with pytest.raises(FlowValidationError, match="at least one item per pass"):
        validate_flow(_loop_flow(batch_size="lots"), LOOP_MANIFESTS)


def test_a_loop_id_may_not_forge_a_nesting_level() -> None:
    """D-L5: passes are namespaced `{id}:{k}.` and the depth guard counts dots,
    so a dot or a colon in the id itself would slip past it."""
    for node_id in ("my.loop", "my:loop"):
        with pytest.raises(FlowValidationError, match="only letters, numbers"):
            validate_flow(_loop_flow(node_id), LOOP_MANIFESTS)


class TestCoerceVariable:
    """The write-time type check (§6.7). Coercing, not merely checking:
    values arrive from expressions over JSON, which is careless about which
    side of the string boundary a number sits on."""

    @pytest.mark.parametrize(
        ("declared", "given", "expected"),
        [
            ("string", "text", "text"),
            ("string", 42, "42"),
            ("string", True, "true"),  # JSON's spelling, not Python's
            ("string", {"a": 1}, '{"a": 1}'),  # re-readable, not a repr
            ("number", 42, 42),
            ("number", 4.5, 4.5),
            ("number", "42", 42),
            ("number", "4.5", 4.5),
            ("boolean", True, True),
            ("boolean", "true", True),
            ("boolean", "FALSE", False),
            ("json", {"a": [1]}, {"a": [1]}),
            ("json", "anything", "anything"),
            ("number", None, None),  # unset is legal for every type
        ],
    )
    def test_coerces(self, declared: str, given: Any, expected: Any) -> None:
        assert coerce_variable("v", declared, given) == expected

    @pytest.mark.parametrize(
        ("declared", "given"),
        [
            ("number", "abc"),  # not a zero, and not a silent pass
            ("number", True),  # a flag in a counter is the confusion this catches
            ("number", ["1"]),
            ("boolean", "yes"),  # only the two JSON spellings
            ("boolean", 1),  # truthiness never stands in for a boolean
        ],
    )
    def test_refuses(self, declared: str, given: Any) -> None:
        with pytest.raises(ValueError, match="declared as"):
            coerce_variable("v", declared, given)

    def test_updates_are_checked_against_the_declarations(self) -> None:
        specs = [
            VariableSpec(name="n", type="number"),
            VariableSpec(name="label", type="string"),
        ]
        assert coerce_variable_updates(specs, {"n": "7", "label": 3}) == {"n": 7, "label": "3"}
        with pytest.raises(ValueError, match="not declared on this flow"):
            coerce_variable_updates(specs, {"ghost": 1})


# -- ParamField.max_value (§17.13) ----------------------------------------------

BOUNDED_MANIFESTS = {
    "test.bounded": _manifest(
        name="test.bounded",
        params=[{"name": "timeout_s", "label": "Timeout", "type": "number", "max_value": 300}],
    )
}


def _bounded_flow(timeout: object) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "nodes": [
                {
                    "id": "fn",
                    "type": "test.bounded",
                    "position": [0, 0],
                    "params": {"timeout_s": timeout},
                }
            ],
            "connections": [],
            "flow_type": "pipeline",
            "nodes_in_order": ["fn"],
        }
    )


def test_a_stored_number_above_max_value_is_refused_at_save() -> None:
    """The Cloud Function node's 300 s sync ceiling is refused when the flow is
    saved, not discovered on the first run."""
    with pytest.raises(FlowValidationError, match="the most this step allows is 300") as exc:
        validate_flow(_bounded_flow(360), BOUNDED_MANIFESTS)
    issue = exc.value.issues[0]
    assert (issue.node_id, issue.field) == ("fn", "timeout_s")


@pytest.mark.parametrize("value", [300, 12.5, "{{ $json.timeout }}", None, True])
def test_max_value_passes_what_it_cannot_or_need_not_judge(value: object) -> None:
    """At the limit is fine; an expression has no value until the run, where the
    node re-checks."""
    validate_flow(_bounded_flow(value), BOUNDED_MANIFESTS)


def _timed(timeout_s: int | None) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {
                    "id": "t",
                    "type": "test.trigger",
                    "position": [0, 0],
                    "settings": {"timeout_s": timeout_s},
                },
            ],
            "connections": [],
            "nodes_in_order": ["t"],
        }
    )


@pytest.mark.parametrize("timeout_s", [None, 1, 900])
def test_step_timeouts_within_the_ceiling_pass(timeout_s: int | None) -> None:
    assert check_step_timeouts(_timed(timeout_s), 900) == []


@pytest.mark.parametrize("timeout_s", [0, -5, 901, 86_400 * 7])
def test_step_timeouts_outside_the_ceiling_are_refused(timeout_s: int) -> None:
    """L1: a multi-day timeout held a worker slot that long."""
    [issue] = check_step_timeouts(_timed(timeout_s), 900)
    assert issue.node_id == "t"
    assert issue.field == "timeout_s"
    assert "900" in issue.message


# -- LA2: every agent in a crew is a workspace agent (publish only) --------------


def _lead(**params: Any) -> dict[str, Any]:
    return {"id": "lead", "type": "test.agent", "position": [0.0, 0.0], "params": params}


def test_crew_agents_a_lead_and_members_with_agents_pass() -> None:
    definition = _crew(_lead(agent_id="a-1", members=[{"name": "Researcher", "agent_id": "a-2"}]))
    assert check_crew_agents(definition, CREW_LEAD_TYPES) == []


def test_crew_agents_a_lead_without_an_agent_points_at_its_field() -> None:
    [issue] = check_crew_agents(_crew(_lead(agent_id="  ")), CREW_LEAD_TYPES)
    assert (issue.code, issue.node_id, issue.field) == (
        "workflow.crew_agent_missing",
        "lead",
        "agent_id",
    )
    assert "＋ New agent" in issue.message  # noqa: RUF001
    assert issue.to_error_record().category is ErrorCategory.WORKFLOW


def test_crew_agents_each_member_without_an_agent_is_named_and_pointed_at() -> None:
    members = [
        {"name": "Researcher", "agent_id": "a-2"},
        {"name": "Writer", "instructions": "Write."},
        {"instructions": "No name."},
    ]
    issues = check_crew_agents(_crew(_lead(agent_id="a-1", members=members)), CREW_LEAD_TYPES)
    assert [(i.node_id, i.field, i.message) for i in issues] == [
        ("lead", "members[1]", "Writer needs an agent — pick one or create one"),
        ("lead", "members[2]", "Member 3 needs an agent — pick one or create one"),
    ]
    assert {issue.code for issue in issues} == {"workflow.crew_agent_missing"}


def test_crew_agents_is_not_part_of_validate_flow() -> None:
    # A crew is saved halfway built, and a version pinned before LA1 still runs
    # (D12): only Publish refuses it.
    definition = _crew(_lead(members=[{"name": "Writer", "instructions": "Write."}]))
    validate_flow(definition, MANIFESTS, crew_lead_types=CREW_LEAD_TYPES)
    assert len(check_crew_agents(definition, CREW_LEAD_TYPES)) == 2


def test_crew_agents_says_nothing_about_a_pipeline() -> None:
    assert check_crew_agents(_crew(_lead(), flow_type="pipeline"), CREW_LEAD_TYPES) == []
