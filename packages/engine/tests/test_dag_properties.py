"""P1.9 property-based DAG tests (§13): on arbitrary generated DAGs the
execution order always terminates and is topological, cyclic graphs are
rejected rather than walked forever, and a generated DAG executed through
the real `PipelineWorkflow` neither drops nor duplicates items.

The pure-graph properties run hundreds of examples; the executed property
runs a smaller sample through Temporal's time-skipping environment.
"""

from collections import Counter
from collections.abc import AsyncIterator
from typing import ClassVar

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from tamtree_engine.graph import FlowValidationError, compute_execution_order
from tamtree_engine.local import run_flow_locally
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

DagShape = tuple[list[str], list[tuple[str, str]]]
InTree = tuple[list[str], list[tuple[str, str]], dict[str, list[str]]]

PASS_MANIFEST = NodeManifest.model_validate(
    {
        "name": "test.pass",
        "display_name": "Pass",
        "description": "pass-through",
        "category": "test",
        "kind": "action",
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [],
    }
)


def _flow(node_ids: list[str], edges: list[tuple[str, str]], node_type: str) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": node_id, "type": node_type, "position": (0.0, 0.0)} for node_id in node_ids
            ],
            "connections": [{"from_node": a, "to_node": b} for a, b in edges],
            "nodes_in_order": node_ids,
        }
    )


@st.composite
def dag_shapes(draw: st.DrawFn) -> DagShape:
    """A random DAG: node ids in a topological baseline order, each node
    wired to 0-2 predecessors among the earlier nodes (acyclic by
    construction, disconnected nodes and multi-source shapes included)."""
    count = draw(st.integers(min_value=2, max_value=8))
    node_ids = [f"n{i}" for i in range(count)]
    edges: list[tuple[str, str]] = []
    for j in range(1, count):
        predecessors = draw(st.lists(st.sampled_from(node_ids[:j]), max_size=2, unique=True))
        edges.extend((predecessor, node_ids[j]) for predecessor in predecessors)
    return node_ids, edges


@given(shape=dag_shapes())
@settings(max_examples=300)
def test_execution_order_is_a_topological_permutation(shape: DagShape) -> None:
    node_ids, edges = shape
    definition = _flow(node_ids, edges, "test.pass")
    order = compute_execution_order(definition, {"test.pass": PASS_MANIFEST})
    assert sorted(order) == sorted(node_ids)  # terminates covering every node exactly once
    position = {node_id: i for i, node_id in enumerate(order)}
    for from_node, to_node in edges:
        assert position[from_node] < position[to_node]


@given(shape=dag_shapes())
@settings(max_examples=300)
def test_cyclic_graph_is_rejected_not_walked(shape: DagShape) -> None:
    node_ids, edges = shape
    # A chain guarantees a path first -> last; the back edge closes a cycle.
    chain = [(node_ids[i], node_ids[i + 1]) for i in range(len(node_ids) - 1)]
    cyclic_edges = [*edges, *chain, (node_ids[-1], node_ids[0])]
    definition = _flow(node_ids, cyclic_edges, "test.pass")
    with pytest.raises(FlowValidationError, match="cycle"):
        compute_execution_order(definition, {"test.pass": PASS_MANIFEST})


# -- executed property: no item loss or duplication --------------------------


class GenCollectNode:
    """Emits its own tagged items and passes every input item through, so a
    tag reaching the sink exactly once proves conservation end-to-end."""

    manifest: ClassVar[NodeManifest] = NodeManifest.model_validate(
        {
            "name": "test.gen_collect",
            "display_name": "Generate + collect",
            "description": "emits tagged items and passes inputs through",
            "category": "test",
            "kind": "action",
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [{"name": "tags", "label": "Tags", "type": "json", "default": []}],
        }
    )
    executed: ClassVar[list[str]] = []

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        GenCollectNode.executed.append(ctx.node_id)
        own = [Item.model_validate({"json": {"tag": tag}}) for tag in ctx.param("tags") or []]
        return {"main": ctx.input_items() + own}


@st.composite
def in_trees(draw: st.DrawFn) -> InTree:
    """A random in-tree: every node except the last has exactly one outgoing
    edge to a later node, so every generated item must reach the final node
    exactly once — the conservation oracle stays trivial."""
    count = draw(st.integers(min_value=2, max_value=6))
    node_ids = [f"n{i}" for i in range(count)]
    edges: list[tuple[str, str]] = []
    for i in range(count - 1):
        successor = draw(st.integers(min_value=i + 1, max_value=count - 1))
        edges.append((node_ids[i], node_ids[successor]))
    tags = {
        node_id: [f"{node_id}.{k}" for k in range(draw(st.integers(min_value=1, max_value=3)))]
        for node_id in node_ids
    }
    return node_ids, edges, tags


@pytest.fixture(scope="module")
async def env() -> AsyncIterator[WorkflowEnvironment]:
    environment = await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    )
    try:
        yield environment
    finally:
        await environment.shutdown()


@pytest.fixture
def client(env: WorkflowEnvironment) -> Client:
    return env.client


@given(tree=in_trees())
@settings(
    max_examples=12,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
async def test_executed_dag_never_drops_or_duplicates_items(client: Client, tree: InTree) -> None:
    node_ids, edges, tags = tree
    definition = FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {
                    "id": node_id,
                    "type": "test.gen_collect",
                    "position": (0.0, 0.0),
                    "params": {"tags": tags[node_id]},
                }
                for node_id in node_ids
            ],
            "connections": [{"from_node": a, "to_node": b} for a, b in edges],
            "nodes_in_order": node_ids,
        }
    )
    registry = PluginRegistry()
    registry.register(GROUP_NODES, "test.gen_collect", GenCollectNode(), plugin="test-plugin")
    GenCollectNode.executed = []

    result = await run_flow_locally(client, definition, registry=registry)

    assert result.output.status == "succeeded"  # terminates
    sink = node_ids[-1]
    sink_tags = [item["json"]["tag"] for item in result.node_outputs[sink]["main"]]
    every_tag = [tag for node_id in node_ids for tag in tags[node_id]]
    assert Counter(sink_tags) == Counter(every_tag)  # no loss, no duplication
    # The observed execution order is a topological order of the DAG.
    assert sorted(GenCollectNode.executed) == sorted(node_ids)
    position = {node_id: i for i, node_id in enumerate(GenCollectNode.executed)}
    for from_node, to_node in edges:
        assert position[from_node] < position[to_node]
