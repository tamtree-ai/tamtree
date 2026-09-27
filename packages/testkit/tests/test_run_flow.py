"""DP-C/C6 — the `tamtree-testkit` contract, exercised as docs-tested examples.

`run_flow` executes a real compiled pipeline on an ephemeral in-memory engine
(no Postgres/Redis/API keys); `fake_model` scripts a chat model. These are the
same public entry points the `tamtree new crew --python` scaffold imports.
"""

from __future__ import annotations

from pathlib import Path

from langchain_core.messages import AIMessage
from tamtree_authoring import Pipeline, node
from tamtree_kernel import FlowDefinition
from tamtree_testkit import fake_model, run_flow
from tamtree_testkit.plugin import TamtreeInstance
from tamtree_testkit.runner import _load_definition


def _greeting_pipeline() -> FlowDefinition:
    """manual_trigger → set {greeting: "hi"} — a deterministic, model-free flow."""
    flow = Pipeline("greet")
    trigger = flow.add(node("tamtree.manual_trigger"))
    setter = flow.add(node("tamtree.set", fields={"greeting": "hi"}))
    trigger >> setter
    return flow.compile()


# -- fake_model (pure) ----------------------------------------------------------


def test_fake_model_scripts_responses() -> None:
    model = fake_model(["first", "second"])
    assert [message.content for message in model.responses] == ["first", "second"]


def test_fake_model_accepts_ai_messages_with_tool_calls() -> None:
    scripted = AIMessage(
        content="",
        tool_calls=[{"name": "lookup", "args": {"id": 1}, "id": "call_1"}],
    )
    model = fake_model([scripted])
    assert model.responses[0].tool_calls[0]["name"] == "lookup"


# -- _load_definition -----------------------------------------------------------


def test_load_definition_unwraps_envelope(tmp_path: Path) -> None:
    definition = _greeting_pipeline()
    from tamtree_authoring import to_yaml

    flow_file = tmp_path / "greet.yaml"
    flow_file.write_text(to_yaml(definition, name="greet"))
    loaded = _load_definition(flow_file)
    assert loaded.flow_type == "pipeline"
    assert {n.type for n in loaded.nodes} == {"tamtree.manual_trigger", "tamtree.set"}


def test_load_definition_passes_through_a_definition() -> None:
    definition = _greeting_pipeline()
    assert _load_definition(definition) is definition


# -- run_flow (real ephemeral engine) -------------------------------------------


def test_run_flow_executes_pipeline_end_to_end() -> None:
    result = run_flow(_greeting_pipeline())
    assert result.ok
    assert result.status == "succeeded"
    # the Set node stamped `greeting` onto the trigger's item.
    assert result.output("set")[0]["json"] == {"greeting": "hi"}


def test_run_flow_from_yaml_file(tmp_path: Path) -> None:
    from tamtree_authoring import to_yaml

    flow_file = tmp_path / "greet.yaml"
    flow_file.write_text(to_yaml(_greeting_pipeline(), name="greet"))
    result = run_flow(flow_file)
    assert result.ok


def test_tamtree_instance_fixture_runs_flows(tamtree_instance: TamtreeInstance) -> None:
    result = tamtree_instance.run_flow(_greeting_pipeline())
    assert result.ok
