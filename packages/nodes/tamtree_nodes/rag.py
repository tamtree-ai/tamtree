"""P2.1 (D-K10) `tamtree.knowledge_search` — retrieval as a pipeline step.

Until this node existed, a knowledge base was reachable only by an *agent*
calling the `knowledge.search` tool. That made RAG an agent feature rather than a
platform one: a plain pipeline that wanted to look something up had no way to,
and neither did a workflow that wanted retrieval without a model in the loop at
all (route by what the KB says, enrich an item, check whether a document exists).

Lives in `rag.py` rather than `knowledge.py` because that module is already taken
by the ingest side — `parse_document`, `chunk_text` and the upload/url sources.
Reading is a different concern from writing, and one file doing both would be the
larger of the two mistakes.

The node reaches retrieval only through `ctx.knowledge()` (§17.5), so it holds no
database handle and cannot widen its own access: the service scopes every query
by workspace, which is why a stale or foreign `kb_id` surfaces as a clean node
error rather than another tenant's chunks (BC3).
"""

from typing import Any, ClassVar

from tamtree_sdk import ExecutionContext, Item, NodeManifest

__all__ = ["KnowledgeSearchNode"]

MIN_K = 1
MAX_K = 50

# `0` rather than `null` for "use the KB's setting", because the number control
# renders an empty field as 0 anyway — accepting it as the sentinel means a
# cleared box does the obvious thing instead of failing validation.
KB_DEFAULT_TOP_K = 0
MODE_KB_DEFAULT = "kb_default"
# Same sentinel convention as `mode`, and an `options` field rather than a
# number because the useful values are three and each deserves a name — a
# number box would make "2" look like a tuning dial with a range to explore.
NEIGHBOR_KB_DEFAULT = "kb_default"


def _manifest() -> NodeManifest:
    return NodeManifest.model_validate(
        {
            "name": "tamtree.knowledge_search",
            "display_name": "Knowledge search",
            "description": (
                "Look up your knowledge base and pass the best matches to the next step."
            ),
            # Grouped with the AI nodes: `tamtree.crew` sits in Core, and this is
            # the other half of the same story — one runs a crew, one feeds it.
            "category": "Core",
            "kind": "action",
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [
                {
                    "name": "kb_id",
                    "label": "Knowledge base",
                    "type": "options",
                    "required": True,
                    # First-party lookup against Tamtree's own API, so this is the
                    # frontend registry (G9's `LOAD_OPTIONS_METHODS`), not H5's
                    # declarative `load_options` — that one is for a vendor's API.
                    "load_options_method": "listKnowledgeBases",
                    "description": "Which knowledge base to search.",
                },
                {
                    "name": "query",
                    "label": "Question",
                    "type": "string",
                    "required": True,
                    "default": "{{ $json['query'] }}",
                    "description": "What to look up. Usually an expression over the input item.",
                },
                {
                    "name": "mode",
                    "label": "Search mode",
                    "type": "options",
                    "default": MODE_KB_DEFAULT,
                    "options": [
                        {"value": MODE_KB_DEFAULT, "label": "Use the knowledge base's setting"},
                        {"value": "hybrid", "label": "Hybrid (meaning + keywords)"},
                        {"value": "dense", "label": "Meaning (semantic)"},
                        {"value": "keyword", "label": "Keywords only"},
                    ],
                },
                {
                    "name": "top_k",
                    "label": "Results",
                    "type": "number",
                    "default": KB_DEFAULT_TOP_K,
                    "description": (
                        "How many matches to return. 0 uses the knowledge base's setting."
                    ),
                },
                {
                    "name": "alpha",
                    "label": "Keywords ↔ Meaning",
                    "type": "number",
                    "default": None,
                    # Only hybrid fuses two ranked lists, so the balance has
                    # nowhere to apply in the other modes and is hidden there.
                    "display_options": {"show": {"mode": ["hybrid"]}},
                    "description": (
                        "0 leans on keywords, 1 on meaning. Leave empty to use the"
                        " knowledge base's own balance."
                    ),
                },
                {
                    "name": "min_score",
                    "label": "Relevance floor",
                    "type": "number",
                    "default": None,
                    "description": (
                        "Drop matches scoring below this. Leave empty to use the"
                        " knowledge base's own floor."
                    ),
                },
                {
                    "name": "neighbor_radius",
                    "label": "Include surrounding text",
                    "type": "options",
                    "default": NEIGHBOR_KB_DEFAULT,
                    "options": [
                        {"value": NEIGHBOR_KB_DEFAULT, "label": "Use the knowledge base's setting"},
                        {"value": "0", "label": "Off"},
                        {"value": "1", "label": "One piece either side"},
                        {"value": "2", "label": "Two pieces either side"},
                    ],
                    "description": (
                        "Adds the pieces next to each match, so an answer split across a"
                        " boundary still reads whole."
                    ),
                },
                {
                    "name": "rerank",
                    "label": "Re-rank results",
                    "type": "options",
                    "default": NEIGHBOR_KB_DEFAULT,
                    "options": [
                        {"value": NEIGHBOR_KB_DEFAULT, "label": "Use the knowledge base's setting"},
                        {"value": "on", "label": "On"},
                        {"value": "off", "label": "Off"},
                    ],
                    "description": (
                        "Reads each result against the question and reorders them."
                        " More accurate, and one extra model call per search."
                    ),
                },
                {
                    "name": "filters",
                    "label": "Metadata filters",
                    "type": "json",
                    "default": None,
                    "description": (
                        "Only match chunks with this metadata. Merged over the"
                        " knowledge base's own filters."
                    ),
                },
                {
                    "name": "output",
                    "label": "Output shape",
                    "type": "options",
                    "default": "items",
                    "options": [
                        {"value": "items", "label": "One item per match"},
                        {"value": "single", "label": "One item with all matches"},
                    ],
                    "description": (
                        "Per-match items fan out to the next step; a single item keeps"
                        " the matches together for one prompt."
                    ),
                },
            ],
        }
    )


class KnowledgeSearchNode:
    """Searches a knowledge base once per input item.

    Per *item*, not once per node: the query is normally an expression over the
    item (`{{ $json['query'] }}`), so a batch of ten questions is ten searches.
    That matches how every other item-wise node behaves, and a node that
    searched only for the first item would silently drop the rest.
    """

    name: ClassVar[str] = "tamtree.knowledge_search"
    manifest: ClassVar[NodeManifest] = _manifest()

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        retriever = ctx.knowledge()
        items = ctx.input_items()
        # An editor test-run of a lone node has no upstream item. One empty item
        # keeps the node runnable there — the same accommodation the trigger
        # nodes make — so a literal query can be tried without wiring a flow.
        if not items:
            items = [Item.model_validate({"json": {}})]

        results: list[Item] = []
        for item in items:
            kb_id = str(ctx.param("kb_id", item) or "").strip()
            query = str(ctx.param("query", item) or "").strip()
            if not kb_id:
                raise ValueError("Choose a knowledge base to search.")
            if not query:
                # Distinguished from a missing KB because the fix differs: this
                # one is almost always an expression that resolved to nothing.
                raise ValueError(
                    "The question is empty — check the expression resolves on this item."
                )

            try:
                payload = await retriever.search(
                    ctx.workspace_id,
                    kb_id,
                    query,
                    k=_as_k(ctx.param("top_k", item)),
                    mode=_as_mode(ctx.param("mode", item)),
                    alpha=_as_float(ctx.param("alpha", item)),
                    filters=_as_filters(ctx.param("filters", item)),
                    threshold=_as_float(ctx.param("min_score", item)),
                    neighbor_radius=_as_radius(ctx.param("neighbor_radius", item)),
                    rerank=_as_rerank(ctx.param("rerank", item)),
                )
            except LookupError as error:
                # The service raises this for a KB outside the workspace as well
                # as one that does not exist, and deliberately does not
                # distinguish them (BC3) — so neither does this message.
                raise ValueError(
                    f"Knowledge base {kb_id!r} was not found in this workspace."
                    " It may have been deleted."
                ) from error

            results.extend(_shape(payload, item=item, kb_id=kb_id, query=query, ctx=ctx))
        return {"main": results}


def _shape(
    payload: Any, *, item: Item, kb_id: str, query: str, ctx: ExecutionContext
) -> list[Item]:
    """Turn one search into output items in the shape the author chose.

    `items` fans out — one item per match, so a Filter or Code step downstream
    works per chunk. `single` keeps them together, which is what a prompt wants:
    one item carrying every chunk beats ten items each carrying one.

    Both shapes carry `used`, so a pipeline records *how* it searched and not
    only what it found. That is the difference between a debuggable run and a
    mysterious one, and it costs one key.
    """
    used = {
        "mode": payload.used.mode,
        "k": payload.used.k,
        "alpha": payload.used.alpha,
        "distance_metric": payload.used.distance_metric,
        "embed_profile": payload.used.embed_profile,
        "vector_store": payload.used.vector_store,
        "neighbor_radius": payload.used.neighbor_radius,
    }
    if str(ctx.param("output", item) or "items") == "single":
        return [
            Item.model_validate(
                {
                    "json": {
                        "query": query,
                        "kb_id": kb_id,
                        "chunks": [_chunk_json(chunk) for chunk in payload.chunks],
                        "chunk_ids": list(payload.chunk_ids),
                        "used": used,
                    },
                    "binary": item.binary,
                }
            )
        ]
    return [
        Item.model_validate(
            {
                "json": {**_chunk_json(chunk), "kb_id": kb_id, "query": query, "used": used},
                "binary": item.binary,
            }
        )
        for chunk in payload.chunks
    ]


def _chunk_json(chunk: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "text": chunk.text,
        "score": chunk.score,
        "metadata": dict(chunk.metadata),
        "document_id": chunk.document_id,
        "document_title": chunk.document_title,
        "chunk_id": chunk.id,
        "ord": chunk.ord,
    }
    # Surrounding text rather than a match (D-K4). Emitted only when true so
    # an unexpanded search produces exactly the item shape it always has, and
    # a downstream Filter can select on it when it is there.
    if chunk.is_context:
        payload["is_context"] = True
    # Only present when a hybrid search was asked to explain itself, so omitted
    # rather than emitted as nulls that every downstream item would carry.
    if chunk.dense_rank is not None or chunk.keyword_rank is not None:
        payload["dense_rank"] = chunk.dense_rank
        payload["keyword_rank"] = chunk.keyword_rank
    return payload


def _as_k(value: object) -> int | None:
    """`None` (use the KB's setting) for 0, empty or unparseable; otherwise the
    value clamped to the supported range. Clamping rather than rejecting: an
    author who typed 500 wants "as many as possible", and failing the run would
    teach them nothing the clamp does not."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    if parsed == KB_DEFAULT_TOP_K:
        return None
    return min(max(parsed, MIN_K), MAX_K)


def _as_radius(value: object) -> int | None:
    """`None` (use the KB's setting) for the sentinel or anything unparseable.

    The manifest offers strings because it is an `options` field, so "0" has
    to survive the round trip as a real 0 — an author who explicitly turned
    context off must not silently get the KB's setting instead."""
    text = str(value if value is not None else "").strip()
    if not text or text == NEIGHBOR_KB_DEFAULT:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _as_rerank(value: object) -> bool | None:
    """`None` (use the KB's setting) for the sentinel, else on/off.

    Three-valued like `neighbor_radius` and for the same reason: an author who
    explicitly turned re-ranking *off* on a KB that has it on must get their
    answer, not the KB's. Anything unrecognised reads as the sentinel — the same
    posture the rest of this node takes toward a value it cannot parse.
    """
    text = str(value if value is not None else "").strip().lower()
    if text == "on":
        return True
    if text == "off":
        return False
    return None


def _as_mode(value: object) -> str | None:
    mode = str(value or "").strip()
    return None if mode in ("", MODE_KB_DEFAULT) else mode


def _as_float(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_filters(value: object) -> dict[str, Any] | None:
    """A `json` param arrives already parsed, or as a string when the author
    typed one. An unparseable filter is dropped rather than failing the run: the
    KB's own filters still apply, so the search stays correctly scoped."""
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        import json

        try:
            value = json.loads(text)
        except ValueError:
            return None
    if isinstance(value, dict) and value:
        return {str(key): item for key, item in value.items()}
    return None
