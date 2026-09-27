"""P2.1 / P9.1 — the knowledge nodes run end to end through the engine.

The node unit tests (`packages/nodes/tests/test_rag.py`) prove their parameter
handling against a fake context. This proves the *seams*: that `RuntimeContext`
carries a retriever and an indexer, that `run_node` binds both onto the node
context, and that `ctx.knowledge()` / `ctx.indexing()` therefore resolve inside a
real workflow — the joints where a seam like this actually breaks, none of which
a unit test touches.

A downstream Code node consumes the chunks, because "retrieval reaches the next
step" is the claim P2 is making and a node whose output nothing reads has not
demonstrated it. The write side chains chunk → upsert for the same reason.
"""

from collections.abc import AsyncIterator

import pytest
from tamtree_engine.local import LOCAL_WORKSPACE_ID, run_flow_locally
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_plugin_sdk.testing.fakes import FakeIndexer, FakeRetriever
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

# `run_flow_locally` runs as `LOCAL_WORKSPACE_ID`, so a corpus seeded under any
# other id is invisible — the same tenant scoping the real service enforces.
KB = "kb-handbook"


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


def _definition(**search_params: object) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "start", "type": "tamtree.manual_trigger", "position": (0.0, 0.0)},
                {
                    "id": "search",
                    "type": "tamtree.knowledge_search",
                    "position": (0.0, 0.0),
                    "params": {"kb_id": KB, "query": "refunds", **search_params},
                },
                {
                    "id": "consume",
                    "type": "tamtree.code",
                    "position": (0.0, 0.0),
                    "params": {
                        "language": "python",
                        # Reads the retrieved text back out, so the assertion
                        # below is about data that crossed a step boundary.
                        "code": "items = [{'found': items[0]['json']['text']}]",
                    },
                },
            ],
            "connections": [
                {"from_node": "start", "to_node": "search"},
                {"from_node": "search", "to_node": "consume"},
            ],
            "nodes_in_order": ["start", "search", "consume"],
        }
    )


def _registry() -> PluginRegistry:
    registry = PluginRegistry()
    registry.discover()  # the real knowledge_search, manual_trigger and code nodes
    return registry


async def test_local_run_searches_and_feeds_the_next_step(client: Client) -> None:
    retriever = FakeRetriever()
    retriever.seed(
        LOCAL_WORKSPACE_ID,
        KB,
        ["Refunds are issued within 30 days.", "Shipping is free above fifty dollars."],
    )

    result = await run_flow_locally(
        client, _definition(), registry=_registry(), retriever=retriever
    )

    assert result.output.status == "succeeded"
    matched = result.node_outputs["search"]["main"]
    assert len(matched) == 1  # only the refunds chunk
    assert "Refunds" in matched[0]["json"]["text"]
    # The seam carried the workspace through, not a hardcoded id.
    assert retriever.calls[0]["workspace_id"] == LOCAL_WORKSPACE_ID
    # And the chunk reached the downstream step as data.
    assert result.node_outputs["consume"]["main"][0]["json"]["found"].startswith("Refunds")


async def test_single_output_shape_survives_the_round_trip(client: Client) -> None:
    """The `single` shape is what a prompt consumes, so it has to survive
    serialization through the object store like any other node output."""
    retriever = FakeRetriever()
    retriever.seed(LOCAL_WORKSPACE_ID, KB, ["Refunds are issued within 30 days."])

    definition = FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "start", "type": "tamtree.manual_trigger", "position": (0.0, 0.0)},
                {
                    "id": "search",
                    "type": "tamtree.knowledge_search",
                    "position": (0.0, 0.0),
                    "params": {"kb_id": KB, "query": "refunds", "output": "single"},
                },
            ],
            "connections": [{"from_node": "start", "to_node": "search"}],
            "nodes_in_order": ["start", "search"],
        }
    )
    result = await run_flow_locally(client, definition, registry=_registry(), retriever=retriever)

    assert result.output.status == "succeeded"
    items = result.node_outputs["search"]["main"]
    assert len(items) == 1
    payload = items[0]["json"]
    assert len(payload["chunks"]) == 1
    assert payload["chunk_ids"] == [payload["chunks"][0]["chunk_id"]]
    assert payload["used"]["vector_store"] == "fake"


async def test_run_fails_clearly_when_no_retriever_is_bound(client: Client) -> None:
    """A worker booted without retrieval must fail the step, not return an empty
    result set: silence is indistinguishable from an empty knowledge base, which
    is the single most misleading thing this node could do.

    The failure surfaces as a workflow failure rather than a `failed` status,
    because `run_flow_locally` awaits the workflow result — so the assertion is
    on the message that reaches the author, which is the part that has to be
    intelligible."""
    from temporalio.client import WorkflowFailureError

    with pytest.raises(WorkflowFailureError) as failure:
        await run_flow_locally(client, _definition(), registry=_registry())

    # Temporal wraps the activity error a few layers deep (workflow -> activity
    # -> application), so walk the chain rather than asserting on one level:
    # what matters is that the author's message survives to the top at all.
    chain: list[str] = []
    error: BaseException | None = failure.value
    while error is not None:
        chain.append(str(error))
        error = error.__cause__
    assert any("knowledge is not available" in message for message in chain), chain


# ---------------------------------------------------------------------------
# P9.1 — the write seam.


def _index_definition(text: str) -> FlowDefinition:
    """chunk → upsert, which is the pairing P9.4's templates are built on: the
    split node shapes the pieces and the upsert node stores them, and the
    `is_chunk` flag is what carries the decision between the two."""
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "start", "type": "tamtree.manual_trigger", "position": (0.0, 0.0)},
                {
                    "id": "split",
                    "type": "tamtree.knowledge_chunk",
                    "position": (0.0, 0.0),
                    "params": {"text": text, "strategy": "fixed", "target_tokens": 10},
                },
                {
                    "id": "index",
                    "type": "tamtree.knowledge_upsert",
                    "position": (0.0, 0.0),
                    "params": {"kb_id": KB, "text": "{{ $json['text'] }}", "doc_key": "handbook"},
                },
            ],
            "connections": [
                {"from_node": "start", "to_node": "split"},
                {"from_node": "split", "to_node": "index"},
            ],
            "nodes_in_order": ["start", "split", "index"],
        }
    )


async def test_local_run_chunks_then_indexes(client: Client) -> None:
    indexer = FakeIndexer()
    indexer.seed(LOCAL_WORKSPACE_ID, KB)
    body = ". ".join(f"Sentence number {i}" for i in range(40)) + "."

    result = await run_flow_locally(
        client, _index_definition(body), registry=_registry(), indexer=indexer
    )

    assert result.output.status == "succeeded"
    pieces = result.node_outputs["split"]["main"]
    assert len(pieces) > 1
    assert all(piece["json"]["is_chunk"] is True for piece in pieces)

    # Every piece reached the indexer in one call, pre-split, under one key.
    assert len(indexer.calls) == 1
    sent = indexer.calls[0]["items"]
    assert len(sent) == len(pieces)
    assert all(item.is_chunk for item in sent)
    # The seam carried the workspace and the run through, not a hardcoded id.
    assert indexer.calls[0]["workspace_id"] == LOCAL_WORKSPACE_ID
    assert indexer.calls[0]["run_id"]
    assert indexer.calls[0]["node_id"] == "index"

    # And the upsert's own output names where each item landed, so a later step
    # can act on the document rather than only on the text it sent.
    indexed = result.node_outputs["index"]["main"]
    assert len(indexed) == len(pieces)
    assert {item["json"]["doc_key"] for item in indexed} == {"handbook"}
    assert all(item["json"]["document_id"] for item in indexed)


async def test_run_fails_clearly_when_no_indexer_is_bound(client: Client) -> None:
    """The mirror of the retriever's rule: a worker booted without indexing must
    fail the step rather than report a successful upsert that stored nothing."""
    from temporalio.client import WorkflowFailureError

    with pytest.raises(WorkflowFailureError) as failure:
        await run_flow_locally(client, _index_definition("Body."), registry=_registry())

    chain: list[str] = []
    error: BaseException | None = failure.value
    while error is not None:
        chain.append(str(error))
        error = error.__cause__
    assert any("indexing is not available" in message for message in chain), chain
