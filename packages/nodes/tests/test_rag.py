"""P2.1 `tamtree.knowledge_search` node.

Exercised over the in-memory `FakeRetriever` (`ctx.knowledge()`). What is under
test is the *node*: how it resolves its params, what shape it emits, and how it
fails. Ranking quality is not — that is proved against real stores in the
conformance and retrieval-quality suites, and duplicating it here with a
substring matcher would only pin the fake's behaviour.
"""

from typing import Any

import pytest
from tamtree_nodes import KnowledgeSearchNode
from tamtree_sdk import Item
from tamtree_sdk.testing import NodeContract
from tamtree_sdk.testing.fakes import FakeExecutionContext, FakeRetriever

WS = "ws_test"
KB = "kb_handbook"

_CORPUS = [
    "Refunds are issued within 30 days of purchase.",
    "Shipping is free above fifty dollars.",
    "Support answers refunds questions on weekdays.",
]


def _ctx(
    *, params: dict[str, Any] | None = None, items: list[Item] | None = None, seeded: bool = True
) -> tuple[FakeExecutionContext, FakeRetriever]:
    retriever = FakeRetriever()
    if seeded:
        retriever.seed(WS, KB, _CORPUS)
    base: dict[str, Any] = {"kb_id": KB, "query": "refunds"}
    ctx = FakeExecutionContext(
        workspace_id=WS,
        inputs={"main": items if items is not None else []},
        params=base | (params or {}),
        retriever=retriever,
    )
    return ctx, retriever


async def _run(**kwargs: Any) -> tuple[list[Item], FakeRetriever]:
    ctx, retriever = _ctx(**kwargs)
    outputs = await KnowledgeSearchNode().execute(ctx)
    return outputs["main"], retriever


class TestKnowledgeSearchNodeContract(NodeContract):
    def make_node(self) -> KnowledgeSearchNode:
        return KnowledgeSearchNode()

    def make_context(self) -> FakeExecutionContext:
        # The base contract's context has no retriever and no params, and this
        # node needs both to reach its output ports at all — `knowledge()`
        # raising on an unconfigured runtime is deliberate (see the test below).
        ctx, _ = _ctx(items=[Item.model_validate({"json": {"a": 1}})])
        return ctx


async def test_returns_one_item_per_match_by_default() -> None:
    items, _ = await _run()
    assert len(items) == 2  # both refunds chunks, not the shipping one
    first = items[0].json_
    assert set(first) >= {"text", "score", "metadata", "document_id", "kb_id", "query"}
    assert "refunds" in first["text"].lower()
    assert first["kb_id"] == KB
    assert first["query"] == "refunds"


async def test_every_item_carries_metadata_in_both_output_shapes() -> None:
    """P4.3: metadata rides on the node's output the way it does on the agent
    tool's, so a pipeline can filter or branch on where a chunk came from
    without a second lookup. Asserted on *every* item rather than the first,
    because a shape that carries it only sometimes is one a downstream Filter
    node cannot be written against.
    """
    per_item, _ = await _run()
    assert all("metadata" in item.json_ for item in per_item)

    single, _ = await _run(params={"output": "single"})
    assert all("metadata" in chunk for chunk in single[0].json_["chunks"])


async def test_single_output_keeps_matches_together() -> None:
    """What a prompt wants: one item carrying every chunk, rather than N items
    each carrying one, which would fan out into N prompts."""
    items, _ = await _run(params={"output": "single"})
    assert len(items) == 1
    payload = items[0].json_
    assert payload["query"] == "refunds"
    assert payload["kb_id"] == KB
    assert len(payload["chunks"]) == 2
    assert payload["chunk_ids"] == [chunk["chunk_id"] for chunk in payload["chunks"]]


async def test_both_shapes_carry_the_config_that_was_used() -> None:
    """A pipeline that records *how* it searched is debuggable; one that records
    only what it found is not."""
    per_item, _ = await _run()
    single, _ = await _run(params={"output": "single"})
    for payload in (per_item[0].json_, single[0].json_):
        assert set(payload["used"]) == {
            "mode",
            "k",
            "alpha",
            "distance_metric",
            "embed_profile",
            "vector_store",
            "neighbor_radius",
        }


async def test_searches_once_per_input_item() -> None:
    """The query is normally an expression over the item, so a batch of
    questions is a batch of searches — a node that searched only for the first
    item would silently drop the rest."""
    ctx = FakeExecutionContext(
        workspace_id=WS,
        inputs={"main": [Item.model_validate({"json": {"n": 1}}) for _ in range(3)]},
        params={"kb_id": KB, "query": "refunds", "output": "single"},
        retriever=(retriever := FakeRetriever()),
    )
    retriever.seed(WS, KB, _CORPUS)
    outputs = await KnowledgeSearchNode().execute(ctx)
    assert len(retriever.calls) == 3
    assert len(outputs["main"]) == 3


async def test_runs_with_no_input_item() -> None:
    """An editor test-run of a lone node has no upstream item; the node still
    runs so a literal query can be tried before a flow is wired."""
    items, retriever = await _run(items=[])
    assert len(retriever.calls) == 1
    assert items


async def test_tuning_params_reach_the_retriever() -> None:
    _, retriever = await _run(
        params={
            "mode": "dense",
            "top_k": 3,
            "alpha": 0.8,
            "min_score": 0.2,
            "filters": {"lang": "en"},
        }
    )
    call = retriever.calls[0]
    assert call["mode"] == "dense"
    assert call["k"] == 3
    assert call["alpha"] == pytest.approx(0.8)
    assert call["threshold"] == pytest.approx(0.2)
    assert call["filters"] == {"lang": "en"}


@pytest.mark.parametrize("mode", ["kb_default", "", None])
async def test_kb_default_mode_sends_no_mode(mode: object) -> None:
    """`kb_default` is the node's way of saying "don't override" — it must reach
    the service as absent, not as the literal string, or the service would try
    to dispatch a mode that does not exist."""
    _, retriever = await _run(params={"mode": mode})
    assert retriever.calls[0]["mode"] is None


@pytest.mark.parametrize(("top_k", "expected"), [(0, None), ("", None), (500, 50), (-4, 1)])
async def test_top_k_sentinel_and_clamp(top_k: object, expected: int | None) -> None:
    """0 means "use the KB's setting" because a cleared number box reads as 0;
    out-of-range values clamp rather than fail, since an author who typed 500
    wants as many as possible and a failed run teaches them nothing."""
    _, retriever = await _run(params={"top_k": top_k})
    assert retriever.calls[0]["k"] == expected


@pytest.mark.parametrize("filters", ['{"lang": "en"}', '{"lang":"en"}  '])
async def test_json_filters_accept_a_typed_string(filters: str) -> None:
    _, retriever = await _run(params={"filters": filters})
    assert retriever.calls[0]["filters"] == {"lang": "en"}


async def test_unusable_filters_are_dropped_not_fatal() -> None:
    """The KB's own filters still apply, so the search stays correctly scoped —
    failing the run over a malformed optional filter would be worse."""
    values: list[object] = ["not json", "", "[1,2]", None, {}]
    for value in values:
        _, retriever = await _run(params={"filters": value})
        assert retriever.calls[0]["filters"] is None


async def test_missing_kb_id_is_a_clear_error() -> None:
    ctx, _ = _ctx(params={"kb_id": ""})
    with pytest.raises(ValueError, match="Choose a knowledge base"):
        await KnowledgeSearchNode().execute(ctx)


async def test_empty_query_names_the_likely_cause() -> None:
    """Almost always an expression that resolved to nothing, so the message says
    so rather than only reporting the symptom."""
    ctx, _ = _ctx(params={"query": "  "})
    with pytest.raises(ValueError, match="expression resolves"):
        await KnowledgeSearchNode().execute(ctx)


async def test_unknown_kb_surfaces_as_a_node_error_not_data() -> None:
    """A foreign or deleted `kb_id` must fail loudly. The service does not
    distinguish "deleted" from "another workspace's" (BC3), so neither does
    this message."""
    ctx, _ = _ctx(seeded=False)
    with pytest.raises(ValueError, match="was not found in this workspace"):
        await KnowledgeSearchNode().execute(ctx)


async def test_no_retriever_configured_raises_rather_than_returning_nothing() -> None:
    """The most misleading failure this node could have is looking like an empty
    knowledge base, so an unconfigured runtime raises instead."""
    ctx = FakeExecutionContext(workspace_id=WS, params={"kb_id": KB, "query": "refunds"})
    with pytest.raises(RuntimeError, match="knowledge is not available"):
        await KnowledgeSearchNode().execute(ctx)


async def test_explain_ranks_are_omitted_unless_present() -> None:
    """Absent rather than emitted as nulls that every downstream item carries."""
    items, _ = await _run()
    assert "dense_rank" not in items[0].json_


def test_manifest_shape() -> None:
    manifest = KnowledgeSearchNode.manifest
    assert manifest.name == "tamtree.knowledge_search"
    params = {param.name: param for param in manifest.params}
    assert params["kb_id"].load_options_method == "listKnowledgeBases"
    assert params["query"].default == "{{ $json['query'] }}"
    # The balance only applies where two ranked lists are fused.
    assert params["alpha"].display_options == {"show": {"mode": ["hybrid"]}}
    mode_options = params["mode"].options or []
    assert [option.value for option in mode_options] == [
        "kb_default",
        "hybrid",
        "dense",
        "keyword",
    ]
