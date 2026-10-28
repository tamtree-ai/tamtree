"""knowledge-plugins D1-D2: the retrieval engine every search runs through.

A search is a fixed sequence of stages, and the engine owns the order:

    transform → retrieve (fan out) → fuse → rerank → threshold → expand → pack → cite

Each stage that ran appends a `StageTrace` to `used.stages`, so "why did I get
these results" is answered by which stage dropped or reordered what. A stage
that did not run is absent rather than recorded as zero.

**One knowledge base, one query: the source's answer, untouched.** That is every
search before D1, and it keeps exactly its behaviour. The source — a vector
store through `VectorStoreProvider`, or a registered provider — re-ranks,
applies the floor and expands context itself, in the order D-K15 settled, and
the pipeline only labels the result (`kb_id`, citations, the trace).

**Several rankings — knowledge bases (`kb_ids`) or query variants — are fused.**
Every (base, variant) pair is searched in parallel, each inside its own store's
breaker and budget, and the rankings are combined with weighted reciprocal-rank
fusion (`rrf_fuse`, weight = the base's times the variant's). Scores from different
stores are on incomparable scales, which is what RRF exists for: it reads only
rank. Then:

- **rerank, once.** A vector-store base is searched with its re-ranker off and
  over-fetched, and the fused list is re-ranked against the *original* question
  — one re-ranking call, not one per base and variant. Skipped when every source
  is a provider that declares `rerank` (it already did), and when no base asked
  for re-ranking.
- **threshold** stays per source, before fusion: each base's floor is calibrated
  against its own scores, and a fused or re-ranked score is on another scale.
- **expand** stays per source too — a neighbour comes from the store that holds
  the hit — and each context chunk travels through fusion beside its hit.
- **pack** cuts to `k` hits, keeps each hit's context after it, and drops a
  chunk seen twice. (D4 adds the token budget.)
- **cite** gives every chunk a `Citation`, built from its metadata when the
  store did not supply one.

**Partial results are results (B3).** When one base of a federated search is
unreachable, the others still answer and `degraded` names the missing one
(`source_unavailable:<kb_id>`). Only when every base fails does the search fail.
A base that does not exist, or is unbound, fails the search outright: that is a
caller's mistake, not an outage.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import ModelResolver
from tamtree_kernel import PluginRegistry
from tamtree_kernel.breaker import BreakerBoard
from tamtree_plugin_sdk.knowledge_provider import (
    KnowledgeProvider,
    RetrievalRequest,
    StoreUnavailableError,
)
from tamtree_plugin_sdk.pipeline import QueryVariant
from tamtree_plugin_sdk.retrieval import (
    Citation,
    RetrievalPayload,
    RetrievalUsed,
    RetrievedChunk,
    StageTrace,
)
from tamtree_plugin_sdk.vectorstore import Chunk, ScoredChunk, rrf_fuse

from tamtree_server.knowledge_providers import (
    KbRetrievalConfig,
    ledger_rerank,
    pick_reranker,
)
from tamtree_server.retrieval_budget import RetrievalBudget, guarded, is_transient

__all__ = [
    "MAX_FEDERATED_KBS",
    "MAX_K",
    "MIN_K",
    "RetrievalCall",
    "RetrievalPipeline",
    "Source",
]

logger = logging.getLogger(__name__)

MIN_K = 1
MAX_K = 50
#: A federated search fans out one search per base (and per variant); past a
#: handful, more bases is a sign the question was not scoped, not a better one.
MAX_FEDERATED_KBS = 10


@dataclass(frozen=True)
class Source:
    """One knowledge base, resolved: its settings and the provider behind it."""

    kb_id: str
    config: KbRetrievalConfig
    provider: KnowledgeProvider
    #: Relative weight in fusion; 1.0 for an ordinary base.
    weight: float = 1.0

    @property
    def self_reranks(self) -> bool:
        """A provider that re-ranks its own results. A vector-store base never
        does: its re-ranker is the engine's, which the pipeline runs."""
        return self.config.backing == "provider" and bool(
            getattr(self.provider.capabilities, "rerank", False)
        )


#: Loads a KB's settings and binds its provider. Raises for a KB that is not
#: in the workspace or not bound to a store.
SourceResolver = Callable[[str, str], Awaitable[Source]]


@dataclass(frozen=True)
class RetrievalCall:
    """The caller's per-call arguments, before they meet any KB's defaults.
    `None` everywhere means "the knowledge base's own setting"."""

    query: str
    k: int | None = None
    mode: str | None = None
    alpha: float | None = None
    filters: dict[str, Any] = field(default_factory=dict)
    threshold: float | None = None
    neighbor_radius: int | None = None
    rerank: bool | None = None
    explain: bool = False
    #: Extra phrasings from a query transform (D3). The original question is
    #: always searched; these are searched beside it and fused.
    variants: list[QueryVariant] = field(default_factory=list)


@dataclass
class _Hit:
    """A ranked chunk and the context its source pulled in around it."""

    chunk: RetrievedChunk
    context: list[RetrievedChunk] = field(default_factory=list)


@dataclass
class _Ranking:
    source: Source
    variant: QueryVariant
    payload: RetrievalPayload


class RetrievalPipeline:
    """The stages, bound to one deployment's registry, breakers and budget."""

    def __init__(
        self,
        *,
        engine: AsyncEngine,
        registry: PluginRegistry,
        models: ModelResolver,
        breakers: BreakerBoard,
        budget: RetrievalBudget,
        resolve_source: SourceResolver,
    ) -> None:
        self._engine = engine
        self._registry = registry
        self._models = models
        self._breakers = breakers
        self._budget = budget
        self._resolve_source = resolve_source

    async def run(
        self, workspace_id: str, kb_ids: Sequence[str], call: RetrievalCall
    ) -> RetrievalPayload:
        if not kb_ids:
            raise ValueError("a search needs at least one knowledge base")
        if len(kb_ids) > MAX_FEDERATED_KBS:
            raise ValueError(f"a search covers at most {MAX_FEDERATED_KBS} knowledge bases")
        stages: list[StageTrace] = []
        sources = [await self._resolve_source(workspace_id, kb_id) for kb_id in kb_ids]

        original = QueryVariant(text=call.query, kind="original")
        variants = [original] + [v for v in call.variants if v.text.strip() != call.query.strip()]
        if call.variants:
            stages.append(
                StageTrace(
                    name="transform",
                    input_count=1,
                    output_count=len(variants),
                    detail={"kinds": [v.kind for v in variants]},
                )
            )

        if len(sources) == 1 and len(variants) == 1:
            return await self._single(workspace_id, sources[0], call, stages)
        return await self._fused(workspace_id, sources, variants, call, stages)

    # -- one base, one query ---------------------------------------------------------

    async def _single(
        self, workspace_id: str, source: Source, call: RetrievalCall, stages: list[StageTrace]
    ) -> RetrievalPayload:
        started = time.monotonic()
        request = self._request(workspace_id, source, call.query, call)
        payload = await self._search(source, request)
        hits = [c for c in payload.chunks if not c.is_context]
        stages.append(
            _trace(
                "retrieve",
                started,
                1,
                len(hits),
                kb_ids=[source.kb_id],
                reranked=payload.used.reranked,
            )
        )
        if request.threshold is not None:
            stages.append(
                StageTrace(name="threshold", detail={"min": request.threshold, "by": "source"})
            )
        context = len(payload.chunks) - len(hits)
        if context:
            stages.append(StageTrace(name="expand", output_count=context, detail={"by": "source"}))
        chunks = _cite([_label(c, source) for c in payload.chunks])
        stages.append(StageTrace(name="cite", input_count=len(chunks), output_count=len(chunks)))
        used = payload.used
        return RetrievalPayload(
            chunks=chunks,
            chunk_ids=list(payload.chunk_ids),
            used=replace(
                used,
                vector_store=used.vector_store or (source.config.provider or ""),
                stages=[*stages, *used.stages],
                kb_ids=[source.kb_id],
            ),
        )

    # -- several rankings --------------------------------------------------------------

    async def _fused(
        self,
        workspace_id: str,
        sources: list[Source],
        variants: list[QueryVariant],
        call: RetrievalCall,
        stages: list[StageTrace],
    ) -> RetrievalPayload:
        primary = sources[0]
        k = _as_k(call.k, primary.config.top_k)
        wants_rerank = (
            call.rerank
            if call.rerank is not None
            else any(s.config.rerank_profile for s in sources)
        )
        engine_reranks = wants_rerank and not all(s.self_reranks for s in sources)
        fetch_k = max(k * 3, 20) if engine_reranks else k

        # Fan out: every (base, variant), in parallel. The vector-store bases'
        # own re-rankers are off — the fused list is re-ranked once, below.
        started = time.monotonic()
        jobs = [(s, v) for s in sources for v in variants]
        outcomes = await asyncio.gather(
            *(
                self._search(
                    source,
                    self._request(
                        workspace_id,
                        source,
                        variant.text,
                        call,
                        k=fetch_k,
                        rerank=False if not source.self_reranks else None,
                    ),
                )
                for source, variant in jobs
            ),
            return_exceptions=True,
        )
        rankings: list[_Ranking] = []
        failed: dict[str, BaseException] = {}
        for (source, variant), outcome in zip(jobs, outcomes, strict=True):
            if isinstance(outcome, BaseException):
                if not _is_outage(outcome):
                    raise outcome
                failed.setdefault(source.kb_id, outcome)
                continue
            rankings.append(_Ranking(source, variant, outcome))
        answered = {r.source.kb_id for r in rankings}
        if not rankings:
            raise next(iter(failed.values()))
        missing = [kb for kb in failed if kb not in answered]
        for kb in missing:
            logger.warning("federated search: kb %s unavailable", kb, exc_info=failed[kb])
        stages.append(
            _trace(
                "retrieve",
                started,
                len(jobs),
                sum(len(r.payload.chunk_ids) for r in rankings),
                kb_ids=[s.kb_id for s in sources],
                **({"unavailable": missing} if missing else {}),
            )
        )
        if call.threshold is not None or any(s.config.min_score is not None for s in sources):
            stages.append(StageTrace(name="threshold", detail={"by": "source"}))

        # Fuse.
        started = time.monotonic()
        hits_by_key: dict[str, _Hit] = {}
        lists: list[list[ScoredChunk]] = []
        weights: list[float] = []
        for ranking in rankings:
            scored: list[ScoredChunk] = []
            for hit in _hits(ranking.payload, ranking.source):
                key = _key(ranking.source.kb_id, hit.chunk.id)
                kept = hits_by_key.setdefault(key, hit)
                if kept is not hit:
                    kept.context.extend(hit.context)
                scored.append(_scored(key, hit.chunk))
            lists.append(scored)
            weights.append(ranking.source.weight * ranking.variant.weight)
        fused = rrf_fuse(lists, weights=weights)
        stages.append(
            _trace("fuse", started, sum(len(x) for x in lists), len(fused), rankings=len(lists))
        )

        # Rerank, once, against the question as asked.
        reranked = False
        degraded: list[str] = []
        if engine_reranks and fused:
            started = time.monotonic()
            fused, reranked, failed_rerank = await self._rerank(
                workspace_id, sources, call.query, fused, top_n=k
            )
            if failed_rerank:
                degraded.append("rerank_unavailable")
            stages.append(_trace("rerank", started, len(fused), len(fused), reranked=reranked))
        fused = fused[:k]

        # Pack: the hits in rank order, each followed by its own context, every
        # chunk once.
        started = time.monotonic()
        chunks: list[RetrievedChunk] = []
        seen: set[str] = set()
        for ranked in fused:
            hit = hits_by_key[ranked.chunk.id]
            for chunk in [replace(hit.chunk, score=ranked.score), *hit.context]:
                key = _key(chunk.kb_id, chunk.id)
                if key in seen:
                    continue
                seen.add(key)
                chunks.append(chunk)
        context = sum(1 for c in chunks if c.is_context)
        if context:
            stages.append(StageTrace(name="expand", output_count=context, detail={"by": "source"}))
        stages.append(_trace("pack", started, len(fused), len(chunks), k=k))

        chunks = _cite(chunks)
        stages.append(StageTrace(name="cite", input_count=len(chunks), output_count=len(chunks)))

        first = rankings[0].payload.used
        for ranking in rankings:
            degraded.extend(ranking.payload.used.degraded)
        degraded.extend(f"source_unavailable:{kb}" for kb in missing)
        return RetrievalPayload(
            chunks=chunks,
            chunk_ids=[c.id for c in chunks],
            used=RetrievalUsed(
                mode=first.mode,
                k=k,
                alpha=first.alpha,
                distance_metric=first.distance_metric,
                embed_profile=first.embed_profile,
                vector_store=first.vector_store or (primary.config.provider or ""),
                neighbor_radius=first.neighbor_radius,
                reranked=reranked or any(r.payload.used.reranked for r in rankings),
                stages=stages,
                degraded=list(dict.fromkeys(degraded)),
                kb_ids=[s.kb_id for s in sources],
            ),
        )

    async def _rerank(
        self,
        workspace_id: str,
        sources: list[Source],
        query: str,
        fused: list[ScoredChunk],
        *,
        top_n: int,
    ) -> tuple[list[ScoredChunk], bool, bool]:
        """The fused list, re-ranked by the first base that names a re-ranking
        profile (or the workspace's default re-ranker when none does). Like the
        per-base re-ranker, never a reason for the search to fail."""
        owner = next((s for s in sources if s.config.rerank_profile), sources[0])
        profile = (
            await self._models.resolve_profile(workspace_id, owner.config.rerank_profile)
            if owner.config.rerank_profile
            else None
        )
        reranker = pick_reranker(self._registry, profile)
        if reranker is None:
            return fused, False, False
        top_n = owner.config.rerank_top_n or top_n
        try:
            result = await self._budget.run(
                lambda: reranker.rerank(
                    workspace_id, query, list(fused), top_n=top_n, profile=profile
                ),
                retries=0,
            )
        except Exception:
            logger.warning(
                "re-ranking a federated search failed; keeping the fused order", exc_info=True
            )
            return fused, False, True
        if not result:
            return fused, False, False
        await ledger_rerank(self._engine, workspace_id, owner.kb_id, profile)
        return list(result), True, False

    # -- one search against one source -------------------------------------------------

    def _request(
        self,
        workspace_id: str,
        source: Source,
        query: str,
        call: RetrievalCall,
        *,
        k: int | None = None,
        rerank: bool | None = None,
    ) -> RetrievalRequest:
        """The call's arguments merged over this base's defaults.

        Filters merge *over* the KB's (call keys win) rather than replacing
        them — a KB-level filter is a scoping rule, not a suggestion, so a
        caller narrows it without being able to shed it."""
        config = source.config
        return RetrievalRequest(
            workspace_id=workspace_id,
            kb_id=source.kb_id,
            query=query,
            k=k if k is not None else _as_k(call.k, config.top_k),
            filters={**config.filters, **call.filters},
            threshold=_as_threshold(call.threshold, config.min_score),
            provider_options={
                "mode": call.mode,
                "alpha": call.alpha,
                "neighbor_radius": call.neighbor_radius,
                "rerank": call.rerank if rerank is None else rerank,
                "explain": call.explain,
            },
        )

    async def _search(self, source: Source, request: RetrievalRequest) -> RetrievalPayload:
        if source.config.backing == "provider":
            # B1/B2: a provider is the store; it gets the breaker and budget a
            # vector store gets inside `VectorStoreProvider`.
            config = source.config
            return await guarded(
                self._breakers,
                self._budget.with_overrides(config.provider_config.get("budget")),
                workspace_id=request.workspace_id,
                key=f"provider:{config.provider}",
                target=f"knowledge provider {config.provider}",
                call=lambda: source.provider.search(request),
            )
        return await source.provider.search(request)


def _is_outage(error: BaseException) -> bool:
    """A store that could not answer, as opposed to a search that was wrong."""
    return isinstance(error, StoreUnavailableError) or (
        isinstance(error, Exception) and is_transient(error)
    )


def _hits(payload: RetrievalPayload, source: Source) -> list[_Hit]:
    """The payload's ranked chunks, each with the context chunks that follow it."""
    hits: list[_Hit] = []
    for chunk in payload.chunks:
        labelled = _label(chunk, source)
        if chunk.is_context and hits:
            hits[-1].context.append(labelled)
        elif not chunk.is_context:
            hits.append(_Hit(labelled))
    return hits


def _label(chunk: RetrievedChunk, source: Source) -> RetrievedChunk:
    return chunk if chunk.kb_id == source.kb_id else replace(chunk, kb_id=source.kb_id)


def _key(kb_id: str, chunk_id: str) -> str:
    # Two stores may well use the same id for different chunks.
    return f"{kb_id}\x1f{chunk_id}"


def _scored(key: str, chunk: RetrievedChunk) -> ScoredChunk:
    """A hit in the shape `rrf_fuse` and the re-rankers read, keyed by base."""
    return ScoredChunk(
        chunk=Chunk(
            id=key,
            document_id=chunk.document_id,
            ord=chunk.ord,
            text=chunk.text,
            embedding=None,
            metadata=dict(chunk.metadata),
        ),
        score=chunk.score,
    )


def _cite(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Every chunk with a citation: the store's own, or one from its metadata."""
    return [c if c.citation is not None else replace(c, citation=_citation(c)) for c in chunks]


def _citation(chunk: RetrievedChunk) -> Citation:
    metadata = chunk.metadata
    page = metadata.get("page")
    bbox = metadata.get("bbox")
    return Citation(
        uri=str(metadata.get("uri") or metadata.get("source_uri") or ""),
        title=chunk.document_title or str(metadata.get("title") or ""),
        page=page if isinstance(page, int) and not isinstance(page, bool) else None,
        bbox=(
            (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4
            else None
        ),
    )


def _trace(
    name: str, started: float, input_count: int, output_count: int, **detail: Any
) -> StageTrace:
    return StageTrace(
        name=name,
        duration_ms=round((time.monotonic() - started) * 1000, 2),
        input_count=input_count,
        output_count=output_count,
        detail=detail,
    )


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


def _as_threshold(call_value: object, kb_value: object) -> float | None:
    """The effective score floor: the per-call `threshold` if given, else the
    KB's `retriever_min_score`, else None (no floor). A non-numeric value is
    ignored rather than failing the search."""
    for candidate in (call_value, kb_value):
        if isinstance(candidate, (int, float)) and not isinstance(candidate, bool):
            return float(candidate)
    return None
