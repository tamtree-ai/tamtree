"""P1.2 (D-K10) `KnowledgeRetrievalService` — the one place retrieval happens.

Extracted from `KnowledgeSearchRuntime.execute`, which until now was the only
route to a KB's chunks. That made retrieval reachable *only* by an agent calling
a tool, so the search endpoint, the RAG flow node (P2), agent auto-wiring and
neighbour expansion (P3) each faced the same choice: duplicate the config
resolution, or thread an unrelated ToolRuntime through. Both answers end with
several subtly different definitions of "search this KB", which is precisely the
bug a retrieval system cannot afford.

So the config resolution, the mode dispatch and the post-filter live here, and
`KnowledgeSearchRuntime` becomes a thin adapter from tool arguments to this
call. Later phases widen `search()` rather than forking it: `neighbor_radius`
(P3.2), `rerank` (P5.2) and `graph_expand` (P10.2) all arrive as parameters.

**The chunk_ids capture is BC1-grade.** The groundedness guardrail consumes the
per-step chunk_ids the tool result carries, so `RetrievalResult.chunk_ids` is
part of a live contract rather than a convenience: it is the ids of the ranked
hits, in rank order, after the score floor is applied — exactly the set the
model was shown. `test_knowledge_search.py` pins it and must stay green
unmodified.
"""

import logging
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import ModelResolver
from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk.retrieval import RetrievalPayload as SdkRetrievalPayload
from tamtree_plugin_sdk.retrieval import RetrievalUsed as SdkRetrievalUsed
from tamtree_plugin_sdk.retrieval import RetrievedChunk as SdkRetrievedChunk
from tamtree_plugin_sdk.vectorstore import (
    DEFAULT_DISTANCE_METRIC,
    Chunk,
    ChunkFetchable,
    NeighborSearchable,
    ScoredChunk,
    VectorStoreAdapter,
)

from tamtree_server.vector_store_connections import resolve_kb_adapter
from tamtree_server.vectorstores import resolve_adapter

__all__ = [
    "MAX_K",
    "MAX_NEIGHBOR_RADIUS",
    "MIN_K",
    "EngineRetriever",
    "KnowledgeBaseNotFoundError",
    "KnowledgeRetrievalService",
    "RetrievalResult",
    "RetrievedChunk",
    "UsedConfig",
]

logger = logging.getLogger(__name__)

MIN_K = 1
MAX_K = 50


class KnowledgeBaseNotFoundError(LookupError):
    """No KB with that id in this workspace.

    A distinct type because the two callers must answer it differently: the HTTP
    endpoint owes a 404, while the tool runtime owes a tool-level failure that
    the agent can read and recover from. Neither is a crash.
    """


@dataclass(frozen=True)
class RetrievedChunk:
    """One ranked hit, flattened for transport.

    `dense_rank` / `keyword_rank` are populated only when the call asked to
    explain itself; `None` there means either "not explained" or "absent from
    that candidate list", which the caller disambiguates by whether it asked.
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
    #: P3.2 (D-K4): this chunk was pulled in as surrounding context, not because
    #: it matched. Its `score` is 0 and means nothing — a context chunk was
    #: never ranked, so a UI that renders a match percentage here would be
    #: inventing one.
    is_context: bool = False
    #: P10.2 (D-K13): `"graph"` when this chunk was reached by following the
    #: knowledge graph rather than by sitting beside a hit. Separate from
    #: `is_context` because the two are different claims — "adjacent" is visible
    #: from the ordinal, "related via Acme" is not visible at all unless said.
    via: str = ""
    #: The entity that linked it to the hit. Empty unless `via == "graph"`.
    via_entity: str = ""


@dataclass(frozen=True)
class UsedConfig:
    """What the search actually ran with, after per-call args were merged over
    the KB's defaults. The playground shows this because "why did I get these
    results" is usually answered by a setting the user forgot they had set on
    the KB rather than by the ranking itself."""

    mode: str
    k: int
    alpha: float | None
    distance_metric: str
    embed_profile: str
    vector_store: str
    #: P3.2: how far either side of each hit context was pulled from, 0 = none.
    neighbor_radius: int = 0
    #: P5.2: whether a second pass actually ran. `False` covers "not asked for"
    #: and "asked for but no re-ranker could run" alike, deliberately — the
    #: playground's question is what happened, not what was intended.
    reranked: bool = False
    #: P8.2 (D-K12): set to `"dense-only"` when hybrid was asked for and the
    #: store cannot do lexical scoring. Read from the adapter's declared
    #: capabilities, never from its name, so it holds for adapters that do not
    #: exist yet. `None` means the search ran as configured.
    degraded: str | None = None
    #: P10.2 (D-K13): whether following the graph actually added anything.
    #: `False` covers "not asked for", "this KB has no graph" and "the store
    #: cannot fetch chunks by id" alike, deliberately — the playground's
    #: question is what happened, not what was intended.
    graph_expanded: bool = False


@dataclass(frozen=True)
class RetrievalResult:
    chunks: list[RetrievedChunk]
    chunk_ids: list[str]
    used: UsedConfig


@dataclass(frozen=True)
class _KbConfig:
    """The KB row's retrieval defaults, coerced once."""

    embed_profile: str
    mode: str
    top_k: object
    min_score: object
    filters: dict[str, Any]
    alpha: float | None
    distance_metric: str
    vector_store: str
    #: P8.1 (D-K12): the per-workspace connection this KB's vectors live in, or
    #: `None` for the built-in path — which is every KB until someone brings
    #: their own store, and is the pre-P8 behaviour exactly (BC1).
    vector_store_connection_id: str | None
    neighbor_radius: int
    #: P5.2: the KB's re-ranking defaults. An empty profile name means "no
    #: re-ranking", which is what every KB has until someone turns it on (BC1).
    rerank_profile: str
    rerank_top_n: int | None
    #: P10.2 (D-K13): the KB builds a graph, so following it is the default for
    #: a caller that says nothing. There is deliberately no separate
    #: `retriever_graph_expand` column — a KB that went to the expense of
    #: extracting a graph meant it to be used, and a second switch would give
    #: every user two settings to line up before anything happened.
    graph_enabled: bool = False


#: How many candidates to fetch before re-ranking: enough for the re-ranker to
#: have something to reorder, since re-ranking the same `k` the caller asked for
#: can only permute a list retrieval already chose. Floored at 20 because a
#: k of 3 would otherwise over-fetch 9, which is not a candidate pool.
def _overfetch(k: int) -> int:
    return max(k * 3, 20)


#: D-K4 caps the radius at 2. Beyond that a "little surrounding context" becomes
#: most of the document, at which point the KB should have been chunked
#: differently rather than expanded harder at query time.
MAX_NEIGHBOR_RADIUS = 2

#: P10.2 (D-K13): the ceiling on chunks one graph expansion may add, whatever
#: `k` is. A well-connected entity — a company named in every document of a KB
#: about that company — reaches almost the whole corpus in one hop, so the cap
#: is what keeps "follow related topics" from quietly becoming "return
#: everything". Small deliberately: expansion is meant to add the thing the
#: query did not think to ask for, not to double the answer.
MAX_GRAPH_EXTRA = 10


class KnowledgeRetrievalService:
    """Search a knowledge base. The single seam every retrieval path goes
    through — agent tool, HTTP endpoint, flow node, agent wiring."""

    def __init__(
        self, *, engine: AsyncEngine, registry: PluginRegistry, models: ModelResolver
    ) -> None:
        self._engine = engine
        self._registry = registry
        self._models = models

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
    ) -> RetrievalResult:
        """Retrieve `k` chunks for `query`, per-call args overriding KB defaults.

        Raises `KnowledgeBaseNotFoundError` for a KB outside this workspace, and
        lets adapter failures propagate — each caller decides how to surface
        them.
        """
        config = await self._load_config(workspace_id, kb_id)

        effective_mode = mode or config.mode
        effective_k = _as_k(k, config.top_k)
        # Per-call filters merge *over* the KB defaults (call keys win) rather
        # than replacing them — a KB-level filter is a scoping rule, not a
        # suggestion, so a caller narrows it without being able to shed it.
        effective_filters = {**config.filters, **_as_filters(filters)}
        effective_threshold = _as_threshold(threshold, config.min_score)
        effective_alpha = alpha if alpha is not None else config.alpha
        effective_radius = _as_radius(neighbor_radius, config.neighbor_radius)

        # P5.2: re-ranking on means fetching a candidate pool rather than the
        # answer. `rerank=None` inherits the KB's setting, which is off unless a
        # profile was configured — so an untouched KB retrieves exactly as it did
        # (BC1).
        wants_rerank = config.rerank_profile != "" if rerank is None else rerank
        rerank_profile: dict[str, Any] | None = None
        if wants_rerank and config.rerank_profile:
            rerank_profile = await self._models.resolve_profile(workspace_id, config.rerank_profile)
        reranker = self._reranker(rerank_profile) if wants_rerank else None
        fetch_k = _overfetch(effective_k) if reranker is not None else effective_k

        adapter = await self._adapter(workspace_id, config)
        scored = await self._dispatch(
            adapter,
            workspace_id,
            kb_id,
            query,
            k=fetch_k,
            mode=effective_mode,
            embed_profile=config.embed_profile,
            filters=effective_filters or None,
            alpha=effective_alpha,
            metric=config.distance_metric,
            explain=explain,
        )

        # Order matters and is the whole of D-K15's integration note: over-fetch
        # → rerank → cut to k → expand context → apply the floor.
        #
        # Re-ranking *before* the floor because the floor is calibrated against
        # fusion scores, and a re-ranker's scores are on a different scale
        # entirely (0-10 for the LLM one) — applying a 0.02 RRF floor to those
        # would either drop everything or nothing. Context expands after the cut
        # so neighbours are pulled around the hits the caller actually gets.
        reranked = False
        if reranker is not None and scored:
            scored, reranked = await self._rerank(
                reranker,
                workspace_id,
                kb_id,
                query,
                scored,
                top_n=config.rerank_top_n or effective_k,
                profile=rerank_profile,
            )
        if not reranked:
            scored = scored[:effective_k]
        if effective_threshold is not None:
            scored = [s for s in scored if s.score >= effective_threshold]

        # After the score floor, deliberately: context is expanded around the
        # hits the caller is actually getting. Expanding first would pull
        # neighbours around chunks that are then thrown away.
        #
        # P10.2: graph expansion runs *before* neighbour expansion and shares
        # its dedupe, so a chunk that is both adjacent to a hit and related to
        # it through the graph is claimed by the graph. That is the more
        # informative label rather than merely the first one: "adjacent" is
        # already visible from the ordinal, while "related via Acme" is not
        # visible at all unless it is said.
        seen = {s.chunk.id for s in scored}
        wants_graph = config.graph_enabled if graph_expand is None else graph_expand
        related = await self._graph_expand(
            adapter, workspace_id, kb_id, scored, seen, enabled=wants_graph
        )
        context = await self._neighbors(
            adapter, workspace_id, kb_id, scored, effective_radius, seen
        )

        titles = await self._document_titles(
            workspace_id,
            kb_id,
            {s.chunk.document_id for s in scored}
            | {chunk.document_id for group in context.values() for chunk in group}
            | {chunk.document_id for group in related.values() for chunk, _ in group},
        )
        # Each hit is followed by its own context, rather than every hit and
        # then every neighbour: the point of a context chunk is that it sits
        # beside a particular result, and a flat appendix loses which one.
        # Neighbours before graph relations, because a neighbour finishes the
        # sentence the hit started and a related chunk changes the subject.
        chunks: list[RetrievedChunk] = []
        for hit in scored:
            chunks.append(_to_retrieved(hit, titles))
            chunks.extend(_as_context(chunk, titles) for chunk in context.get(hit.chunk.id, []))
            chunks.extend(
                _as_graph_context(chunk, titles, entity)
                for chunk, entity in related.get(hit.chunk.id, [])
            )
        return RetrievalResult(
            chunks=chunks,
            # Rank order, post-threshold, context included. The groundedness
            # guardrail judges against this set, so it has to be everything the
            # model was shown — a context chunk is text the model read, and
            # omitting it would make grounded answers look ungrounded (D-K4).
            chunk_ids=[chunk.id for chunk in chunks],
            used=UsedConfig(
                mode=effective_mode,
                k=effective_k,
                alpha=effective_alpha,
                distance_metric=config.distance_metric,
                embed_profile=config.embed_profile,
                vector_store=config.vector_store,
                neighbor_radius=effective_radius,
                reranked=reranked,
                graph_expanded=bool(related),
                degraded=(
                    "dense-only"
                    if effective_mode == "hybrid" and not adapter.capabilities.native_keyword
                    else None
                ),
            ),
        )

    def _reranker(self, profile: dict[str, Any] | None) -> Any | None:
        """The re-ranker to use, by registry lookup (D-K5: there is no
        `resolve_reranker` helper, so this is the lookup).

        Chosen from the profile's **modality**, not from whether one exists.
        The KB's re-ranking setting deliberately accepts a chat profile — that
        is the fallback tier, and most workspaces have never set up a dedicated
        re-ranking model — so keying on presence would hand a chat model to the
        rerank-endpoint implementation, which would call `arerank` against a
        provider that has no such endpoint and fail every time.

        Either implementation may be absent (a deployment can ship without
        `packages/ai`), and absence means no re-ranking rather than a failed
        search: the results without it were already correct.
        """
        rerankers = self._registry.rerankers()
        wanted = "litellm" if (profile or {}).get("modality") == "rerank" else "llm"
        return rerankers.get(wanted) or rerankers.get("llm")

    async def _rerank(
        self,
        reranker: Any,
        workspace_id: str,
        kb_id: str,
        query: str,
        scored: list[ScoredChunk],
        *,
        top_n: int,
        profile: dict[str, Any] | None,
    ) -> tuple[list[ScoredChunk], bool]:
        """Second pass, and never a reason for the search to fail.

        A re-ranker exists to improve an ordering that was already usable, so
        every failure path — an unresolvable profile, a provider error, a
        reranker that returned nothing — falls back to the retrieval order. The
        boolean says which happened, because "re-ranking was on and did nothing"
        and "re-ranking reordered these" look identical in the results.
        """
        try:
            result = await reranker.rerank(
                workspace_id, query, list(scored), top_n=top_n, profile=profile
            )
        except Exception:
            logger.warning(
                "re-ranking failed for kb %s; keeping the retrieval order", kb_id, exc_info=True
            )
            return scored[:top_n], False
        if not result:
            return scored[:top_n], False
        await self._ledger_rerank(workspace_id, kb_id, profile)
        return list(result)[:top_n], True

    async def _ledger_rerank(
        self, workspace_id: str, kb_id: str, profile: dict[str, Any] | None
    ) -> None:
        """One `usage_ledger` row per re-ranked search (BC's cost rule).

        Tokens are **not** fabricated. `arerank` reports no token usage and the
        chat fallback's usage is not threaded back through the Protocol, so what
        is recorded is that the call happened, priced at zero — which is the same
        rule P3.4 set for zero-token embeddings: ledger what was actually bought,
        never a guess. A row with a provider and no tokens is honest; a row with
        an invented token count is not.

        `run_id` is NULL (0075) and `node_id` is `kb-rerank:{kb_id}`, so repeated
        searches of one KB collapse into one row rather than one per query —
        deliberate: this is an activity marker, not a per-call meter.
        """
        if profile is None:
            return
        try:
            async with self._engine.begin() as conn:
                await conn.execute(
                    text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
                )
                await conn.execute(
                    text(
                        "INSERT INTO usage_ledger (workspace_id, run_id, node_id,"
                        " provider, model, tokens_in, tokens_out, cost_usd)"
                        " SELECT :ws, NULL, :node_id, :provider, :model, 0, 0, 0"
                        " WHERE NOT EXISTS (SELECT 1 FROM usage_ledger"
                        " WHERE run_id IS NULL AND node_id = :node_id AND workspace_id = :ws)"
                    ),
                    {
                        "ws": workspace_id,
                        "node_id": f"kb-rerank:{kb_id}",
                        "provider": str(profile.get("provider") or ""),
                        "model": str(profile.get("model") or ""),
                    },
                )
        except Exception:
            logger.warning("could not ledger rerank spend for kb %s", kb_id, exc_info=True)

    async def _neighbors(
        self,
        adapter: VectorStoreAdapter,
        workspace_id: str,
        kb_id: str,
        scored: list[ScoredChunk],
        radius: int,
        seen: set[str],
    ) -> dict[str, list[Chunk]]:
        """Per hit, the chunks surrounding it — deduped against the hits and
        against context already claimed by an earlier hit.

        Both kinds of overlap are real: two adjacent hits are each other's
        neighbours, and two hits three chunks apart share one. Left alone, the
        same text would appear twice in the answer and be counted twice by the
        groundedness judge. First hit in rank order claims a shared neighbour,
        which keeps the assignment deterministic.

        Sequential rather than gathered: `radius` is at most 2 and `k` at most
        50, so this is a bounded number of small indexed lookups — firing fifty
        concurrent queries at the store to save milliseconds is a good way to
        turn one search into a load spike.

        P10.2: `seen` is now the caller's, shared with graph expansion, and is
        mutated. One dedupe across both kinds of context is the only way the
        same text cannot appear twice in an answer — and be counted twice by the
        groundedness judge, which is the part that actually misleads someone.
        """
        if radius <= 0 or not scored:
            return {}
        if not isinstance(adapter, NeighborSearchable):
            # A store that cannot enumerate by position gives no context rather
            # than wrong context. Not an error: the KB is still searchable, and
            # failing the search over a missing *optional* capability would be
            # the worse trade.
            return {}
        collected: dict[str, list[Chunk]] = {}
        for hit in scored:
            group: list[Chunk] = []
            for chunk in await adapter.get_neighbors(
                workspace_id, kb_id, hit.chunk.document_id, hit.chunk.ord, radius
            ):
                if chunk.id in seen:
                    continue
                seen.add(chunk.id)
                group.append(chunk)
            if group:
                collected[hit.chunk.id] = group
        return collected

    async def _graph_expand(
        self,
        adapter: VectorStoreAdapter,
        workspace_id: str,
        kb_id: str,
        scored: list[ScoredChunk],
        seen: set[str],
        *,
        enabled: bool,
    ) -> dict[str, list[tuple[Chunk, str]]]:
        """Per hit, chunks about things the hit's entities are related to (D-K13).

        One hop, never more. Two hops over a graph a language model built from
        prose reaches almost anything — the classic "Acme → widget → blue →
        every document mentioning colour" — and a result set that wanders is
        worse than a narrow one, because the reader cannot tell which of it was
        actually asked for.

        Structured exactly like `_neighbors` and sharing its dedupe: keyed by the
        seed chunk, so the answer can say which hit each expansion hangs off
        rather than presenting an unattributed appendix.

        Degrades to nothing, never to an error, in three cases: the KB has no
        graph, the store cannot fetch chunks by id (`ChunkFetchable`), or the
        traversal found nothing. All three leave a search that is exactly as
        correct as it was before P10.
        """
        if not enabled or not scored:
            return {}
        if not isinstance(adapter, ChunkFetchable):
            return {}
        seed_ids = [s.chunk.id for s in scored]
        rows = await self._graph_neighbours(workspace_id, kb_id, seed_ids)
        if not rows:
            return {}
        # Fetched in one call rather than per seed: the ids are already known,
        # so the alternative is `k` round trips for one indexed lookup's worth
        # of work.
        by_id = {
            chunk.id: chunk
            for chunk in await adapter.get_chunks(
                workspace_id, kb_id, [row["chunk_id"] for row in rows]
            )
        }
        collected: dict[str, list[tuple[Chunk, str]]] = {}
        for row in rows:
            chunk = by_id.get(row["chunk_id"])
            # Absent means the graph points at a chunk the store no longer has —
            # a stale edge from a reingest, which is a fact about the graph and
            # not a reason to fail a search.
            if chunk is None or chunk.id in seen:
                continue
            seen.add(chunk.id)
            collected.setdefault(row["seed_chunk_id"], []).append((chunk, row["entity_name"]))
        return collected

    async def _graph_neighbours(
        self, workspace_id: str, kb_id: str, seed_ids: list[str]
    ) -> list[dict[str, str]]:
        """seed chunk → its entities → their 1-hop relations → those entities'
        chunks, as `(chunk_id, seed_chunk_id, entity_name)`.

        One statement, because three round trips would each be a full traversal
        of a table that is already indexed for exactly this. Relations are walked
        **in both directions** — "what is related to this" has no direction, and
        an edge stored as Acme→Widget answers a question asked from Widget just
        as well.

        `DISTINCT ON (chunk_id)` picks one explanation per chunk: a chunk reached
        through three entities is still one chunk, and saying "related via Acme,
        and also via Widget, and also via …" is noise where one reason is an
        answer. The outer order is by seed rank, so when the cap bites it keeps
        the expansions of the *best* hits rather than an arbitrary slice.
        """
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            rows = (
                await conn.execute(
                    text(
                        "WITH seed AS ("
                        "  SELECT chunk_id, ord AS seed_rank FROM unnest(CAST(:ids AS uuid[]))"
                        "  WITH ORDINALITY AS t(chunk_id, ord)"
                        "), seed_entity AS ("
                        "  SELECT s.chunk_id, s.seed_rank, ce.entity_id"
                        "  FROM seed s JOIN kb_chunk_entities ce"
                        "    ON ce.chunk_id = s.chunk_id AND ce.kb_id = :kb"
                        "), hop AS ("
                        "  SELECT se.chunk_id AS seed_chunk_id, se.seed_rank,"
                        "         r.target_entity_id AS entity_id"
                        "  FROM seed_entity se JOIN kb_relations r"
                        "    ON r.source_entity_id = se.entity_id AND r.kb_id = :kb"
                        "  UNION"
                        "  SELECT se.chunk_id, se.seed_rank, r.source_entity_id"
                        "  FROM seed_entity se JOIN kb_relations r"
                        "    ON r.target_entity_id = se.entity_id AND r.kb_id = :kb"
                        ")"
                        " SELECT * FROM ("
                        "   SELECT DISTINCT ON (ce.chunk_id) ce.chunk_id, h.seed_chunk_id,"
                        "          h.seed_rank, e.name AS entity_name"
                        "   FROM hop h"
                        "   JOIN kb_chunk_entities ce"
                        "     ON ce.entity_id = h.entity_id AND ce.kb_id = :kb"
                        "   JOIN kb_entities e ON e.id = h.entity_id"
                        "   WHERE ce.chunk_id <> ALL(CAST(:ids AS uuid[]))"
                        "   ORDER BY ce.chunk_id, h.seed_rank"
                        " ) picked ORDER BY seed_rank, chunk_id LIMIT :cap"
                    ),
                    {"ids": seed_ids, "kb": kb_id, "cap": MAX_GRAPH_EXTRA},
                )
            ).all()
        return [
            {
                "chunk_id": str(row.chunk_id),
                "seed_chunk_id": str(row.seed_chunk_id),
                "entity_name": str(row.entity_name),
            }
            for row in rows
        ]

    async def _load_config(self, workspace_id: str, kb_id: str) -> _KbConfig:
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT embed_profile, retriever_mode, retriever_top_k,"
                        " retriever_min_score, retriever_filters, retriever_hybrid_alpha,"
                        " distance_metric, vector_store, vector_store_connection_id,"
                        " retriever_neighbor_radius,"
                        " rerank_profile, rerank_top_n, graph_enabled"
                        " FROM knowledge_bases WHERE id = :kb AND workspace_id = :ws"
                    ),
                    {"kb": kb_id, "ws": workspace_id},
                )
            ).first()
        if row is None:
            raise KnowledgeBaseNotFoundError(f"knowledge base {kb_id!r} not found")
        return _KbConfig(
            embed_profile=str(row.embed_profile or ""),
            mode=str(row.retriever_mode),
            top_k=row.retriever_top_k,
            min_score=row.retriever_min_score,
            filters=_as_filters(row.retriever_filters),
            alpha=(
                float(row.retriever_hybrid_alpha)
                if row.retriever_hybrid_alpha is not None
                else None
            ),
            distance_metric=str(row.distance_metric or DEFAULT_DISTANCE_METRIC),
            vector_store=str(row.vector_store),
            vector_store_connection_id=(
                str(row.vector_store_connection_id)
                if row.vector_store_connection_id is not None
                else None
            ),
            neighbor_radius=_as_radius(None, row.retriever_neighbor_radius),
            rerank_profile=str(row.rerank_profile or ""),
            rerank_top_n=int(row.rerank_top_n) if row.rerank_top_n is not None else None,
            graph_enabled=bool(row.graph_enabled),
        )

    async def _adapter(self, workspace_id: str, config: "_KbConfig") -> VectorStoreAdapter:
        """The KB's store, honouring a per-workspace connection (P8.1, D-K12).

        The common path — no connection — resolves from the registry with no
        database access at all, exactly as it did before P8. Only a KB that has
        brought its own store pays for a row read, and it pays once per search
        rather than per candidate.
        """
        if not config.vector_store_connection_id:
            return resolve_adapter(self._registry, config.vector_store)
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            return await resolve_kb_adapter(
                conn,
                self._registry,
                workspace_id=workspace_id,
                vector_store=config.vector_store,
                connection_id=config.vector_store_connection_id,
            )

    async def _dispatch(
        self,
        adapter: VectorStoreAdapter,
        workspace_id: str,
        kb_id: str,
        query: str,
        *,
        k: int,
        mode: str,
        embed_profile: str,
        filters: dict[str, Any] | None,
        alpha: float | None,
        metric: str,
        explain: bool,
    ) -> list[ScoredChunk]:
        if mode == "keyword":
            # No embedding call at all: keyword-only search must not cost a
            # round trip to an embedding provider, nor fail when one is absent.
            return await adapter.keyword_search(workspace_id, kb_id, query, k, filters)
        embedding = await self._embed_query(workspace_id, embed_profile, query)
        if mode == "dense":
            return await adapter.dense_search(
                workspace_id, kb_id, embedding, k, filters, metric=metric
            )
        return await adapter.hybrid_search(
            workspace_id,
            kb_id,
            query,
            embedding,
            k,
            filters,
            alpha=alpha,
            explain=explain,
            metric=metric,
        )

    async def _embed_query(self, workspace_id: str, embed_profile: str, query: str) -> list[float]:
        from tamtree_ai.embeddings import embed_texts

        profile = (
            await self._models.resolve_profile(workspace_id, embed_profile)
            if embed_profile
            else await self._models.resolve_builtin(workspace_id, "embedding")
        )
        if profile is None:
            raise RuntimeError(
                f"embedding profile {embed_profile!r} not found"
                if embed_profile
                else "no embedding model configured — add one to the Embedding collection"
            )
        # P5.1: the registry is what makes a *registered* embedding provider
        # reachable (D-G7). Without it the in-process branch inside `embed_texts`
        # is dead code in production, and — worse for retrieval — a KB indexed by
        # an in-process provider would have its queries embedded by a different
        # route than its chunks. Both sides must resolve the same way.
        batch = await embed_texts(profile, [query], registry=self._registry)
        return batch.vectors[0]

    async def _document_titles(
        self, workspace_id: str, kb_id: str, document_ids: set[str]
    ) -> dict[str, str]:
        """Display names for the documents behind the hits.

        The document's `title` since P3.3 — extracted at ingest from its first
        heading, or set by the author — falling back to the uri (a filename for
        an upload, a URL for a fetched page) for anything ingested before that
        or with nothing to extract. The fallback lives here rather than in the
        column so `title = ''` keeps meaning "nothing extracted yet" and a later
        reingest can still fill it in.

        Scoped by kb_id as well as workspace so a forged document id cannot name
        a row in another KB (BC3).
        """
        if not document_ids:
            return {}
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            rows = (
                await conn.execute(
                    text(
                        "SELECT id, uri, title FROM kb_documents"
                        " WHERE kb_id = :kb AND workspace_id = :ws AND id = ANY(:ids)"
                    ),
                    {"kb": kb_id, "ws": workspace_id, "ids": list(document_ids)},
                )
            ).all()
        return {str(row.id): str(row.title or "") or str(row.uri or "") for row in rows}


def _to_retrieved(scored: ScoredChunk, titles: dict[str, str]) -> RetrievedChunk:
    debug = scored.debug or {}
    return RetrievedChunk(
        id=scored.chunk.id,
        document_id=scored.chunk.document_id,
        document_title=titles.get(scored.chunk.document_id, ""),
        ord=scored.chunk.ord,
        text=scored.chunk.text,
        score=scored.score,
        metadata=dict(scored.chunk.metadata),
        dense_rank=_as_rank(debug.get("dense_rank")),
        keyword_rank=_as_rank(debug.get("keyword_rank")),
    )


def _as_context(chunk: Chunk, titles: dict[str, str]) -> RetrievedChunk:
    """A neighbour, flattened into the same shape as a hit.

    Same shape on purpose — a caller that ignores `is_context` gets the
    surrounding text as ordinary chunks, which is exactly what an LLM prompt
    wants. Only a UI drawing a match percentage needs to know the difference,
    and `score=0.0` here is a placeholder for "never ranked", never a bad score.
    """
    return RetrievedChunk(
        id=chunk.id,
        document_id=chunk.document_id,
        document_title=titles.get(chunk.document_id, ""),
        ord=chunk.ord,
        text=chunk.text,
        score=0.0,
        metadata=dict(chunk.metadata),
        is_context=True,
    )


def _as_graph_context(chunk: Chunk, titles: dict[str, str], entity: str) -> RetrievedChunk:
    """A chunk reached through the graph, flattened into the same shape (P10.2).

    `is_context=True` like a neighbour, so a caller that only wants prompt text
    treats both the same and a UI that draws match strength omits both. `via`
    and `via_entity` are what separates them, and they exist because the
    *reason* is the whole value: a reader shown a chunk from another document
    with no explanation has been handed a non sequitur.
    """
    return RetrievedChunk(
        id=chunk.id,
        document_id=chunk.document_id,
        document_title=titles.get(chunk.document_id, ""),
        ord=chunk.ord,
        text=chunk.text,
        score=0.0,
        metadata=dict(chunk.metadata),
        is_context=True,
        via="graph",
        via_entity=entity,
    )


def _as_radius(call_value: object, kb_default: object) -> int:
    """The effective neighbour radius, clamped to [0, 2].

    Clamped rather than rejected, like `k`: an out-of-range radius is a caller
    asking for more context than the design offers, and failing the search over
    it teaches nothing the clamp does not. Non-numeric falls through to the KB's
    own setting and then to 0 — no expansion, which is the pre-P3.2 behaviour
    and therefore the safe end of the range.
    """
    for candidate in (call_value, kb_default):
        if isinstance(candidate, bool) or not isinstance(candidate, (int, float, str)):
            continue
        try:
            return min(max(int(candidate), 0), MAX_NEIGHBOR_RADIUS)
        except (TypeError, ValueError):
            continue
    return 0


def _as_rank(value: object) -> int | None:
    return int(value) if isinstance(value, int) and not isinstance(value, bool) else None


def _as_k(call_value: object, kb_default: object) -> int:
    """The effective result count: the per-call `k` if numeric, else the KB's
    `retriever_top_k`, clamped to [1, 50]. A non-numeric `k` (a bad tool arg)
    falls back to the default rather than raising."""
    for candidate in (call_value, kb_default):
        if isinstance(candidate, (int, float, str)):
            try:
                return min(max(int(candidate), MIN_K), MAX_K)
            except (TypeError, ValueError):
                continue
    return MIN_K


def _as_filters(value: object) -> dict[str, Any]:
    """A metadata-filter map, defensively coerced. A non-dict (or a jsonb column
    that arrived as a str) yields an empty filter rather than a crash — the
    search never fails over a malformed filter."""
    if isinstance(value, dict):
        return {str(key): item for key, item in value.items()}
    return {}


def _as_threshold(call_value: object, kb_value: object) -> float | None:
    """The effective score floor: the per-call `threshold` if given, else the
    KB's `retriever_min_score`, else None (no floor). A non-numeric value is
    ignored rather than failing the search."""
    for candidate in (call_value, kb_value):
        if isinstance(candidate, (int, float)) and not isinstance(candidate, bool):
            return float(candidate)
    return None


class EngineRetriever:
    """Adapts `KnowledgeRetrievalService` to the SDK's `Retriever` seam (P2.1).

    Two things this thin class buys, which is why it exists rather than making
    the service satisfy the Protocol directly:

    - **The engine and nodes never see server types.** `RetrievalResult` grows
      fields as later phases land (neighbour context, rerank provenance, graph
      expansion); the node-facing `RetrievalPayload` grows only when a node
      actually needs one. Translating here keeps that choice available instead
      of exporting the service's shape by accident.
    - **`KnowledgeBaseNotFoundError` becomes a plain `LookupError`.** A node
      cannot import the server (§20.2), so it cannot catch the specific type —
      but it can catch `LookupError`, which the error already is a subclass of.
      Re-raising as the base type makes that contract explicit rather than
      leaving the node to depend on an inheritance detail.
    """

    def __init__(self, service: KnowledgeRetrievalService) -> None:
        self._service = service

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
    ) -> SdkRetrievalPayload:
        try:
            result = await self._service.search(
                workspace_id,
                kb_id,
                query,
                k=k,
                mode=mode,
                alpha=alpha,
                filters=filters,
                threshold=threshold,
                neighbor_radius=neighbor_radius,
                rerank=rerank,
                graph_expand=graph_expand,
                explain=explain,
            )
        except KnowledgeBaseNotFoundError as error:
            raise LookupError(str(error)) from error
        return SdkRetrievalPayload(
            chunks=[
                SdkRetrievedChunk(
                    id=chunk.id,
                    document_id=chunk.document_id,
                    document_title=chunk.document_title,
                    ord=chunk.ord,
                    text=chunk.text,
                    score=chunk.score,
                    metadata=dict(chunk.metadata),
                    dense_rank=chunk.dense_rank,
                    keyword_rank=chunk.keyword_rank,
                    is_context=chunk.is_context,
                    via=chunk.via,
                    via_entity=chunk.via_entity,
                )
                for chunk in result.chunks
            ],
            chunk_ids=list(result.chunk_ids),
            used=SdkRetrievalUsed(
                mode=result.used.mode,
                k=result.used.k,
                alpha=result.used.alpha,
                distance_metric=result.used.distance_metric,
                embed_profile=result.used.embed_profile,
                vector_store=result.used.vector_store,
                neighbor_radius=result.used.neighbor_radius,
                reranked=result.used.reranked,
                graph_expanded=result.used.graph_expanded,
            ),
        )
