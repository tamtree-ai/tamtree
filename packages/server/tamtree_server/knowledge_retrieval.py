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
(P3.2) and `rerank` (P5.2) arrive as parameters.

knowledge-plugins A2 (ADR D1): the search itself now sits behind a
`KnowledgeProvider`, chosen by the KB's `backing`. A vector-store KB is searched
by `VectorStoreProvider` (`knowledge_providers.py`), which holds the pipeline
that used to live here; a provider KB by the registered provider it names. What
stays here is what every backing shares: reading the KB row, merging the
caller's `k`, filters and threshold over its defaults, and flattening the
provider's payload into the shape the HTTP API, the agent tool and the flow node
all read.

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
from tamtree_plugin_sdk.knowledge_provider import (
    KnowledgeProvider,
    ProviderConfigurable,
    RetrievalRequest,
)
from tamtree_plugin_sdk.retrieval import RetrievalPayload as SdkRetrievalPayload
from tamtree_plugin_sdk.retrieval import RetrievalUsed as SdkRetrievalUsed
from tamtree_plugin_sdk.retrieval import RetrievedChunk as SdkRetrievedChunk
from tamtree_plugin_sdk.vectorstore import DEFAULT_DISTANCE_METRIC

from tamtree_server.knowledge_providers import (
    MAX_NEIGHBOR_RADIUS,
    KbRetrievalConfig,
    VectorStoreProvider,
    as_radius,
)

__all__ = [
    "MAX_K",
    "MAX_NEIGHBOR_RADIUS",
    "MIN_K",
    "EngineRetriever",
    "KnowledgeBaseNotFoundError",
    "KnowledgeBaseUnboundError",
    "KnowledgeRetrievalService",
    "RetrievalResult",
    "RetrievedChunk",
    "UnknownKnowledgeProviderError",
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


class KnowledgeBaseUnboundError(RuntimeError):
    """The KB has no backing yet (ADR D1): it arrived from a template, which
    never decides where a customer's data goes. Ingest and search refuse until
    someone chooses a store; the API answers `409 needs_storage`."""


class UnknownKnowledgeProviderError(LookupError):
    """The KB names a provider no installed plugin registers — typically a
    plugin that was uninstalled, or one that failed to load."""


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

        Raises `KnowledgeBaseNotFoundError` for a KB outside this workspace and
        `KnowledgeBaseUnboundError` for one with no backing, and lets store
        failures propagate — each caller decides how to surface them.

        `graph_expand` is accepted and ignored: the built-in graph is gone (ADR
        D1), and the parameter leaves the signature with the SDK's in A6.
        """
        del graph_expand
        config = await self._load_config(workspace_id, kb_id)
        # Per-call filters merge *over* the KB defaults (call keys win) rather
        # than replacing them — a KB-level filter is a scoping rule, not a
        # suggestion, so a caller narrows it without being able to shed it.
        request = RetrievalRequest(
            workspace_id=workspace_id,
            kb_id=kb_id,
            query=query,
            k=_as_k(k, config.top_k),
            filters={**config.filters, **_as_filters(filters)},
            threshold=_as_threshold(threshold, config.min_score),
            provider_options={
                "mode": mode,
                "alpha": alpha,
                "neighbor_radius": neighbor_radius,
                "rerank": rerank,
                "explain": explain,
            },
        )
        provider = self._provider(config)
        payload = await provider.search(request)
        return _to_result(payload, config)

    def _provider(self, config: KbRetrievalConfig) -> KnowledgeProvider:
        """The `KnowledgeProvider` behind this KB's backing."""
        if config.backing is None:
            raise KnowledgeBaseUnboundError("choose where this knowledge lives before searching it")
        if config.backing == "vector_store":
            return VectorStoreProvider(
                engine=self._engine, registry=self._registry, models=self._models, config=config
            )
        name = config.provider or ""
        provider = self._registry.knowledge_providers().get(name)
        if provider is None:
            raise UnknownKnowledgeProviderError(
                f"knowledge provider {name!r} is not installed on this instance"
            )
        if isinstance(provider, ProviderConfigurable):
            # Credential binding arrives with core's `http` provider (A5).
            return provider.for_config(config=dict(config.provider_config), credential={})
        return provider

    async def _load_config(self, workspace_id: str, kb_id: str) -> KbRetrievalConfig:
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT backing, provider, provider_config,"
                        " embed_profile, retriever_mode, retriever_top_k,"
                        " retriever_min_score, retriever_filters, retriever_hybrid_alpha,"
                        " distance_metric, vector_store, vector_store_connection_id,"
                        " retriever_neighbor_radius, rerank_profile, rerank_top_n"
                        " FROM knowledge_bases WHERE id = :kb AND workspace_id = :ws"
                    ),
                    {"kb": kb_id, "ws": workspace_id},
                )
            ).first()
        if row is None:
            raise KnowledgeBaseNotFoundError(f"knowledge base {kb_id!r} not found")
        return KbRetrievalConfig(
            backing=row.backing,
            provider=str(row.provider) if row.provider is not None else None,
            provider_config=_as_filters(row.provider_config),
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
            vector_store=str(row.vector_store or ""),
            vector_store_connection_id=(
                str(row.vector_store_connection_id)
                if row.vector_store_connection_id is not None
                else None
            ),
            neighbor_radius=as_radius(None, row.retriever_neighbor_radius),
            rerank_profile=str(row.rerank_profile or ""),
            rerank_top_n=int(row.rerank_top_n) if row.rerank_top_n is not None else None,
        )


def _to_result(payload: SdkRetrievalPayload, config: KbRetrievalConfig) -> RetrievalResult:
    """A provider's payload, flattened into the service's own shape."""
    used = payload.used
    return RetrievalResult(
        chunks=[
            RetrievedChunk(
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
            )
            for chunk in payload.chunks
        ],
        chunk_ids=list(payload.chunk_ids),
        used=UsedConfig(
            mode=used.mode,
            k=used.k,
            alpha=used.alpha,
            distance_metric=used.distance_metric,
            embed_profile=used.embed_profile,
            vector_store=used.vector_store or (config.provider or ""),
            neighbor_radius=used.neighbor_radius,
            reranked=used.reranked,
            degraded=", ".join(used.degraded) or None,
        ),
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
