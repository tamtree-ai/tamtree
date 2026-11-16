"""B1 — the authoring compiler.

- a builder script reproduces the §17.10 worked example (`github-issues-to-slack`)
  byte-identical after YAML serialization (golden; `UPDATE_GOLDENS=1` regens);
- compiling the same source twice yields identical bytes (determinism);
- an invalid graph (cycle, unknown port, unknown type) fails with the *validator's*
  error, not a compiler-specific one.
"""

import os
from pathlib import Path

import pytest
from tamtree_authoring import Agent, AuthoringError, Crew, Member, Pipeline, node, to_yaml
from tamtree_engine.graph import FlowValidationError

GOLDEN = Path(__file__).parent / "data" / "github-issues-to-slack.yaml"


def _github_issues_to_slack() -> Pipeline:
    """The §17.10 worked example, authored with the DP-B builders."""
    flow = Pipeline("github-issues-to-slack")
    trigger = flow.add(node("tamtree.webhook_trigger", name="trigger", path="whk_gh"))
    filter_ = flow.add(
        node("tamtree.if", name="filter", condition="{{ $json['action'] == 'opened' }}")
    )
    notify = flow.add(
        node(
            "tamtree.slack_post_message",
            name="notify",
            channel="#alerts",
            text="New issue: {{ $json['issue']['title'] }}",
            credentials={"slack_api": "notifications"},
            settings={"retry_on_fail": True, "max_retries": 3},
        )
    )
    trigger >> filter_
    filter_.port("true") >> notify
    return flow


def _yaml() -> str:
    definition = _github_issues_to_slack().compile()
    return to_yaml(definition, name="github-issues-to-slack", display_name="GitHub issues to Slack")


def test_worked_example_matches_golden() -> None:
    rendered = _yaml()
    if os.environ.get("UPDATE_GOLDENS"):
        GOLDEN.write_text(rendered)
    assert rendered == GOLDEN.read_text(), "compiled YAML changed: rerun with UPDATE_GOLDENS=1"


def test_compilation_is_deterministic() -> None:
    assert _yaml() == _yaml()


def test_compiled_structure() -> None:
    definition = _github_issues_to_slack().compile()
    assert definition.flow_type == "pipeline"
    assert [n.id for n in definition.nodes] == ["trigger", "filter", "notify"]
    assert definition.nodes_in_order == ["trigger", "filter", "notify"]
    branch = next(c for c in definition.connections if c.from_node == "filter")
    assert (branch.from_port, branch.to_node) == ("true", "notify")


def test_stable_ids_collision_suffixed() -> None:
    flow = Pipeline("dup")
    a = flow.add(node("tamtree.set", name="step"))
    b = flow.add(node("tamtree.set", name="step"))
    a >> b
    definition = flow.compile()
    assert [n.id for n in definition.nodes] == ["step", "step-2"]


def test_cycle_raises_validator_error() -> None:
    flow = Pipeline("cyclic")
    a = flow.add(node("tamtree.set", name="a"))
    b = flow.add(node("tamtree.set", name="b"))
    a >> b
    b >> a
    with pytest.raises(FlowValidationError, match="cycle"):
        flow.compile()


def test_unknown_port_raises_validator_error() -> None:
    flow = Pipeline("bad-port")
    trigger = flow.add(node("tamtree.webhook_trigger", name="trigger", path="p"))
    sink = flow.add(node("tamtree.set", name="sink"))
    trigger.port("nope") >> sink
    with pytest.raises(FlowValidationError):
        flow.compile()


def test_unknown_type_raises_validator_error() -> None:
    flow = Pipeline("bad-type")
    flow.add(node("tamtree.does_not_exist", name="ghost"))
    with pytest.raises(FlowValidationError, match="unknown node type"):
        flow.compile()


def test_crew_compiles_and_validates() -> None:
    crew = Crew("support")
    crew.add(Agent("support-agent"))
    definition = crew.compile()
    assert definition.flow_type == "crew"
    assert [n.type for n in definition.nodes] == ["tamtree.agent"]
    assert definition.nodes[0].params == {"agent_id": "support-agent"}


def test_crew_helper_method() -> None:
    crew = Crew("support")
    crew.agent("support-agent")
    definition = crew.compile()
    assert definition.nodes[0].params["agent_id"] == "support-agent"


def test_crew_members_are_based_on_agents() -> None:
    """Lead agent authoring: every agent in a crew is a workspace agent."""
    crew = Crew("support")
    crew.agent(
        "support-agent",
        members=[Member("Researcher", "research-agent", description="Finds things")],
    )
    definition = crew.compile()
    assert definition.nodes[0].params["members"] == [
        {"name": "Researcher", "description": "Finds things", "agent_id": "research-agent"}
    ]


def test_a_member_without_an_agent_is_refused() -> None:
    with pytest.raises(AuthoringError, match="needs an agent_id"):
        Agent("support-agent", members=[{"name": "Researcher", "instructions": "Dig."}])
    with pytest.raises(AuthoringError, match="needs an agent_id"):
        Member("Researcher", "")
    with pytest.raises(AuthoringError, match="lead needs an agent_id"):
        Agent("")
