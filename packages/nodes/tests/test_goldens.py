"""P1.9 golden-file corpus (§13): every `examples/*.flow.json` parses against
the canonical `FlowDefinition` schema (§17.10), executes end-to-end through
the real engine with the tamtree-nodes plugin discovered via entry points
(D10), and its per-node outputs match the committed golden file.

Regenerate after an intentional behavior change with:

    UPDATE_GOLDENS=1 uv run pytest packages/nodes/tests/test_goldens.py
"""

import json
import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from tamtree_engine.activities.pipeline import APPROVAL_NODE_TYPES
from tamtree_engine.local import run_flow_locally
from tamtree_kernel import FlowDefinition, PluginRegistry
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

EXAMPLES_DIR = Path(__file__).resolve().parents[3] / "examples"
FLOW_PATHS = sorted(EXAMPLES_DIR.glob("*.flow.json"))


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


@pytest.fixture(scope="module")
def registry() -> PluginRegistry:
    reg = PluginRegistry()
    reg.discover()
    return reg


def test_corpus_has_at_least_five_flows() -> None:
    assert len(FLOW_PATHS) >= 5, f"P1.9 requires >= 5 example flows, found {len(FLOW_PATHS)}"


def test_crew_example_parses(registry: PluginRegistry) -> None:
    path = EXAMPLES_DIR / "support-assistant.flow.json"
    definition = FlowDefinition.model_validate_json(path.read_text())
    assert definition.flow_type == "crew"
    assert definition.nodes[0].type == "tamtree.agent"


#: Params that name another flow this one runs — a Loop's body, a Run
#: Sub-workflow's target, a Crew step's crew. All three resolve through
#: `resolve_published` at plan time.
_FLOW_REFERENCE_PARAMS = ("flow_id", "crew_flow_id")


def _references_another_flow(definition: FlowDefinition) -> bool:
    return any(
        str(node.params.get(param) or "").strip()
        for node in definition.nodes
        for param in _FLOW_REFERENCE_PARAMS
    )


#: Node types that need a worker seam this DB-less runner has none of:
#: `Search Knowledge` needs `RuntimeContext.retriever` (the server owns the KB
#: rows, the embedder and the vector store), `Chat` needs a model profile, and
#: `Add to Digest` needs `RuntimeContext.digests` (the digest store is rows).
#: A rule about the runner rather than a list of file names to maintain, like
#: the flow-reference rule above.
_NEEDS_A_WORKER_SEAM = frozenset({"tamtree.retrieve", "tamtree.llm_chat", "tamtree.digest_add"})


def _needs_a_worker_seam(definition: FlowDefinition) -> bool:
    return any(node.type in _NEEDS_A_WORKER_SEAM for node in definition.nodes)


@pytest.mark.parametrize("flow_path", FLOW_PATHS, ids=lambda path: str(path.stem))
async def test_example_flow_matches_golden(
    client: Client, registry: PluginRegistry, flow_path: Path
) -> None:
    definition = FlowDefinition.model_validate_json(flow_path.read_text())
    if definition.flow_type == "crew":
        pytest.skip("crew flows execute via CrewWorkflow — covered by engine crew tests")
    if any(node.type in APPROVAL_NODE_TYPES for node in definition.nodes):
        # Same shape of rule as the one below, about the same runner: this one
        # has nobody in it. A gate parks until a person answers or its deadline
        # passes, so an example carrying one is an authoring fixture — its
        # execution belongs to `packages/engine/tests/test_approval.py`, which
        # can send the signal.
        pytest.skip("flow parks on a person — covered by the engine approval suite")
    if _references_another_flow(definition):
        # This runner is deliberately DB-less: it provides exactly the one flow
        # under test, so a published sibling cannot exist for `resolve_published`
        # to find. Such an example is an authoring fixture — still parsed and
        # schema-validated above — and its execution belongs to the engine
        # suite, which can stand up both flows.
        pytest.skip("flow references another published flow — covered by the engine suite")
    if _needs_a_worker_seam(definition):
        # Same shape of rule again. This runner wires an object store, a flow
        # provider and an in-memory asset store — no retriever, no model
        # resolver. An example needing either is an authoring fixture (still
        # parsed and schema-validated above); its execution lives in
        # `packages/engine/tests/test_rag_check_flow.py`, which can supply both.
        pytest.skip("flow needs a worker seam this runner lacks — covered by the engine suite")
    result = await run_flow_locally(client, definition, registry=registry)
    actual: dict[str, Any] = {
        "status": result.output.status,
        "node_outputs": result.node_outputs,
    }
    golden_path = flow_path.with_name(flow_path.name.replace(".flow.json", ".golden.json"))
    if os.environ.get("UPDATE_GOLDENS") == "1":
        golden_path.write_text(json.dumps(actual, indent=2, sort_keys=True) + "\n")
    assert golden_path.exists(), (
        f"missing golden {golden_path.name} — regenerate with UPDATE_GOLDENS=1"
    )
    assert actual == json.loads(golden_path.read_text())
