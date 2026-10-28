"""§17.5 knowledge-retrieval seam — the node-facing `Retriever` (P2.1, D-K10).

`ctx.knowledge()` is how a node reaches a knowledge base: the
`tamtree.knowledge_search` node asks a question and gets ranked chunks back. The
server binds a concrete retriever per run (an adapter over
`KnowledgeRetrievalService`), so nodes never import the engine or the server —
they reach retrieval only through this Protocol, and the payload types below are
plain frozen data rather than DB or server objects.

**Why this lives in the SDK rather than in the engine's `stores.py`**, where the
phase spec first sketched it: the seam has to be nameable by
`ExecutionContext.knowledge()`, and the SDK may not import any other Tamtree
package (import-linter Rule 5). This is exactly where `AssetStore` lives for the
same reason, so "mirror the assets pattern" and "put it in the engine" were in
conflict and the assets pattern won. The engine re-exports both names from
`stores.py`, so engine-side code still reads as though they were declared there.

The shapes deliberately mirror `KnowledgeRetrievalService`'s return without
importing it — one is the server's, one is the contract, and the service is free
to grow fields the node never sees.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

__all__ = [
    "Citation",
    "RetrievalPayload",
    "RetrievalUsed",
    "RetrievedChunk",
    "Retriever",
    "StageTrace",
]


@dataclass(frozen=True)
class Citation:
    """Where a chunk came from, precisely enough to open it (2.12.0).

    `RetrievedChunk.document_title` names a document; a citation names the
    *place*: the page, the region on the page, the provider's own id for the
    document. Every field is optional because stores know different amounts — a
    plain vector store knows only the uri it was given, a parsing provider knows
    the page and the box the text came out of.

    `provider_doc_id` is the store's identity for the document, which is not
    Tamtree's `document_id` when a provider owns ingestion (a Bedrock data
    source, a Vectara corpus). Opening a citation goes through it.
    """

    uri: str = ""
    title: str = ""
    page: int | None = None
    #: `[x0, y0, x1, y1]` in the page's own coordinate space, top-left origin.
    bbox: tuple[float, float, float, float] | None = None
    provider_doc_id: str = ""
    #: A figure or page image the chunk was read from, as a uri the store serves.
    image_ref: str = ""


@dataclass(frozen=True)
class StageTrace:
    """One stage of a retrieval pipeline, as it actually ran (2.12.0).

    A search is several stages now — rewrite, retrieve, fuse, rerank, expand —
    and "why did I get these results" is answered by which stage dropped or
    reordered what. `RetrievalUsed.stages` carries one entry per stage that ran,
    in order; a stage that was skipped is absent rather than recorded as zero.
    """

    name: str
    duration_ms: float = 0.0
    input_count: int = 0
    output_count: int = 0
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievedChunk:
    """One ranked hit as plain data.

    `dense_rank` / `keyword_rank` are the chunk's position in each candidate
    list before fusion, and only populated when the caller asked a hybrid search
    to explain itself. `None` means either "not explained" or "absent from that
    list" — a distinction the caller resolves by knowing what it asked for.
    """

    id: str
    document_id: str
    document_title: str
    ord: int
    text: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)
    dense_rank: int | None = None
    keyword_rank: int | None = None
    #: P3.2 (D-K4): pulled in as surrounding context rather than because it
    #: matched. `score` is 0 and means nothing here — the chunk was never
    #: ranked. A node consuming chunks as prompt text can ignore this; a UI
    #: showing a match strength must not.
    is_context: bool = False
    #: P10.2 (D-K13): how a context chunk got here — `"graph"` for one reached
    #: by following the knowledge graph, `""` for a hit and for an ordinary
    #: neighbour. Separate from `is_context` because "beside the match" and
    #: "about something the match mentions" are different claims, and only the
    #: second one needs explaining to whoever reads the answer.
    via: str = ""
    #: The entity that linked this chunk to the hit — what "related via Acme"
    #: names. Empty unless `via == "graph"`.
    via_entity: str = ""
    #: 2.12.0: where the chunk came from, when the store knows more than the
    #: document's title. `None` from a store that records nothing beyond it.
    citation: Citation | None = None


@dataclass(frozen=True)
class RetrievalUsed:
    """The configuration a search actually ran with, after per-call arguments
    were merged over the knowledge base's own defaults. Carried back so a node's
    output records *how* it searched, not only what it found — the difference
    between a debuggable pipeline and a mysterious one."""

    mode: str
    k: int
    alpha: float | None
    #: Defaulted in 2.12.0, which is additive: these three describe a vector
    #: store, and a `KnowledgeProvider` that owns its own retrieval has no
    #: metric, embedding profile or store name to report.
    distance_metric: str = ""
    embed_profile: str = ""
    vector_store: str = ""
    #: How far either side of each hit context was pulled from; 0 = none.
    neighbor_radius: int = 0
    #: P5.2: whether a re-ranking pass actually reordered these. `False` covers
    #: "not asked for" and "asked for and could not run" alike — the question a
    #: pipeline's record answers is what happened, not what was intended.
    reranked: bool = False
    #: P10.2 (D-K13): whether following the knowledge graph actually added
    #: anything. `False` covers "not asked for", "the KB has no graph" and "the
    #: store cannot fetch chunks by id" alike, for the reason `reranked` does.
    graph_expanded: bool = False
    #: 2.12.0: each pipeline stage that ran, in order (see `StageTrace`).
    stages: list[StageTrace] = field(default_factory=list)
    #: 2.12.0: what ran short of what was asked, one short tag each —
    #: `"dense-only"` for hybrid on a store with no lexical scoring,
    #: `"no-rerank"` when the re-ranker could not run. Empty means the search
    #: ran as configured. A list because a search can fall short twice.
    degraded: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RetrievalPayload:
    chunks: list[RetrievedChunk]
    chunk_ids: list[str]
    used: RetrievalUsed


@runtime_checkable
class Retriever(Protocol):
    """Search a knowledge base from inside a run.

    Every argument past `query` is optional and defaults to the KB's own
    setting, so a node that names none of them retrieves exactly the way the KB
    is configured to — which is what makes the node's defaults match the agent
    tool's (BC1).

    Tenant scoping is not the node's responsibility and not negotiable: the
    implementation scopes every query by `workspace_id`, so a stale or forged
    `kb_id` yields a "not found" error rather than another tenant's data (BC3).
    """

    async def search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        *,
        k: int | None = None,
        mode: str | None = None,
        alpha: float | None = None,
        filters: dict[str, Any] | None = None,
        threshold: float | None = None,
        neighbor_radius: int | None = None,
        rerank: bool | None = None,
        graph_expand: bool | None = None,
        explain: bool = False,
    ) -> RetrievalPayload: ...
