"""P6.2 pgvector `VectorStoreAdapter` (§17.5) — the default, zero-extra-service
vector store. Registered as a first-party plugin via `tamtree.plugins`
(`configure` runs at worker/API boot before `registry.discover()`, mirroring
the envelope credential provider).

Tenant isolation is unbypassable (§7.1): every method sets `app.workspace_id`
so FORCE RLS on `kb_chunks` denies cross-workspace rows even if a caller
forgets the `kb_id` filter. Embeddings cross the wire as pgvector literal
strings (`[a,b,c]::vector`), so the adapter needs no pgvector Python bindings.

- dense: cosine (`<=>`), inner product (`<#>`) or L2 (`<->`) per the KB's
  `distance_metric` (D-K2) — HNSW-accelerated for known embedding widths on
  cosine (P6.3), exact scan otherwise
- keyword: `plainto_tsquery` over the STORED tsvector (GIN-indexed)
- hybrid: weighted reciprocal-rank fusion (k=60) computed in one SQL statement
"""

from collections.abc import Sequence
from typing import ClassVar

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_sdk import PluginRegistry
from tamtree_sdk.extension_manifest import ExtensionManifest
from tamtree_sdk.groups import GROUP_VECTOR_STORES
from tamtree_sdk.vectorstore import (
    DEFAULT_DISTANCE_METRIC,
    RRF_K,
    AdapterCapabilities,
    Chunk,
    ScoredChunk,
    VectorStoreAdapterBase,
)

__all__ = ["PgVectorAdapter", "configure", "register"]

# Embedding widths that migration 0017 gives a partial HNSW expression index
# (`kb_chunks_hnsw_d{D}`). Kept in sync with that migration's HNSW_DIMS by hand.
# 8 is the deterministic fake dev/test profile; the rest are common production
# widths. A dimension outside this set falls back to exact cosine scan.
_HNSW_DIMS: frozenset[int] = frozenset({8, 384, 512, 768, 1024, 1536, 3072})
# pgvector's HNSW index over `vector` caps at 2000 dims; wider embeddings index
# the `halfvec` projection instead (mirrors migration 0017's HNSW_MAX_VECTOR_DIM).
_HNSW_MAX_VECTOR_DIM = 2000

_engine: AsyncEngine | None = None

# D-K2 distance metrics → the pgvector operator that computes them. All three
# are *distance-like* (lower is nearer), including `<#>`, which returns the
# negative inner product precisely so that ascending order means "most similar
# first" for every operator. That uniformity is what lets the ranking SQL below
# stay metric-agnostic and only the score expression vary.
_METRIC_OPERATORS: dict[str, str] = {"cosine": "<=>", "dot": "<#>", "l2": "<->"}


def _normalize_metric(metric: str) -> str:
    """A metric this adapter can compute, defaulting to cosine.

    The API validates the vocabulary against the SDK's `DISTANCE_METRICS`, so a
    value that misses here is a bug rather than user input — and answering it
    with the default beats failing an otherwise valid search.
    """
    return metric if metric in _METRIC_OPERATORS else DEFAULT_DISTANCE_METRIC


def _dense_order_expr(dim: int, metric: str = DEFAULT_DISTANCE_METRIC) -> tuple[str, str]:
    """SQL `(order_expr, extra_predicate)` for a dense ranking under `metric`.

    For a cosine search at a width with an HNSW index (0017) the ordering casts
    the dimensionless column to the indexed projection (`vector({dim})`, or
    `halfvec({dim})` above the 2000-dim `vector` HNSW cap) and the predicate
    restricts to that width — both exactly matching the partial expression index
    so the planner can use it. `{dim}` is interpolated as a literal int (it comes
    from `len(embedding)`, never user input; a bind param cannot parametrize a
    cast's type). Any other width keeps the exact-scan expression over the whole
    column.

    Only cosine takes the indexed path: 0017's partial indexes are built with the
    `vector_cosine_ops` opclass, and pgvector will not answer a `<#>` or `<->`
    ordering from a cosine index. A non-cosine KB therefore runs an exact scan —
    correct, and slower in proportion to the KB. Per-metric indexes are deferred
    (D-K2); adding one here means adding the matching opclass to 0017's set.
    """
    # Normalize first, so an unrecognized metric is treated as cosine *entirely*
    # — same operator and same indexed path. Falling back on the operator alone
    # would quietly cost a KB its HNSW index over a typo.
    metric = _normalize_metric(metric)
    operator = _METRIC_OPERATORS[metric]
    if metric == DEFAULT_DISTANCE_METRIC and dim in _HNSW_DIMS:
        vec_type = "halfvec" if dim > _HNSW_MAX_VECTOR_DIM else "vector"
        expr = f"(embedding::{vec_type}({dim})) {operator} CAST(:q AS {vec_type}({dim}))"
        return expr, f" AND vector_dims(embedding) = {dim}"
    return f"embedding {operator} CAST(:q AS vector)", ""


def _dense_score_expr(order_expr: str, metric: str = DEFAULT_DISTANCE_METRIC) -> str:
    """Turn a distance ordering into a "higher is better" similarity score.

    Callers threshold on this uniformly (`retriever_min_score`), so every metric
    must agree on the direction even though the scales differ and are documented
    rather than normalized:

    - `cosine` -> `1 - distance`, in [-1, 1]; 1 is identical.
    - `dot` → the inner product itself (negating pgvector's negated operator).
      Unbounded, and magnitude-sensitive — a score floor tuned on cosine means
      nothing here.
    - `l2` → `1 / (1 + distance)`, in (0, 1]; 1 is identical. A reciprocal
      rather than a negation so the value stays bounded and comparable in the
      same direction as the other two.
    """
    metric = _normalize_metric(metric)
    if metric == "dot":
        return f"-({order_expr})"
    if metric == "l2":
        return f"1 / (1 + ({order_expr}))"
    return f"1 - ({order_expr})"


def _metadata_filter(
    filters: dict[str, object] | None, *, col: str = "metadata"
) -> tuple[str, dict[str, object]]:
    """SQL `(clause, params)` for a metadata equality filter (P6.7).

    Jsonb containment (`{col} @> :filter`) matches a chunk whose metadata is a
    superset of the requested `{key: value}` map. Empty/None filter = no clause.
    The bind name is fixed (`:filter`), so the same param is reused across the
    dense and keyword sub-queries of a hybrid search."""
    if not filters:
        return "", {}
    return f" AND {col} @> CAST(:filter AS jsonb)", {"filter": _json(dict(filters))}


def _dense_sql(dim: int, filter_clause: str = "", metric: str = DEFAULT_DISTANCE_METRIC) -> str:
    """The adapter's dense-search statement for an embedding of width `dim`
    (binds `:q`, `:kb`, `:ws`, `:k`, plus `:filter` when `filter_clause` is set).
    Factored out so the HNSW proof test can `EXPLAIN` the exact SQL the adapter
    runs."""
    order_expr, predicate = _dense_order_expr(dim, metric)
    return (
        "SELECT id, document_id, ord, text, metadata,"
        f" {_dense_score_expr(order_expr, metric)} AS score"
        " FROM kb_chunks"
        f" WHERE kb_id = :kb AND workspace_id = :ws AND embedding IS NOT NULL{predicate}"
        f"{filter_clause}"
        f" ORDER BY {order_expr} LIMIT :k"
    )


def configure(*, engine: AsyncEngine) -> None:
    """Called from API/worker boot before ``registry.discover()``.

    Legacy handoff (§20.3, deprecated): a module global set by boot code that can
    import this module directly. Only works because the adapter lives inside
    `tamtree_server`; an out-of-tree distribution has no such hook, which is what
    `registry.host` exists to fix (§17.8, M1). pgvector deliberately stays on
    `configure` — it is core-hosted, owns `kb_chunks` and the migration-0017
    partial HNSW indexes, and is not moving out. A vendor adapter should read
    `registry.host` instead; Qdrant switches when it is extracted.
    """
    global _engine
    _engine = engine


def register(registry: PluginRegistry) -> None:
    if _engine is None:
        return
    registry.register(
        GROUP_VECTOR_STORES,
        "pgvector",
        PgVectorAdapter(_engine),
        plugin="tamtree-server",
    )


def _vector_literal(embedding: Sequence[float]) -> str:
    """pgvector text input: ``[0.1,0.2,...]`` cast to ``vector`` in SQL."""
    return "[" + ",".join(repr(float(value)) for value in embedding) + "]"


class PgVectorAdapter(VectorStoreAdapterBase):
    """Postgres + pgvector adapter over the shared `kb_chunks` table."""

    name = "pgvector"
    # Keyword is native (tsvector); hybrid is fused natively in SQL (overridden
    # below) rather than through the base class's Python RRF fallback.
    capabilities = AdapterCapabilities(native_hybrid=True, native_keyword=True)
    # §17.8: what the KB storage picker renders. `params=[]` is the point —
    # pgvector is the zero-config default, hosted in the database the install
    # already has, so there is no connection to configure and nothing to probe.
    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="pgvector",
        display_name="Postgres (pgvector)",
        description=(
            "The built-in vector store. Chunks live in your own database "
            "alongside everything else, with hybrid search fused in SQL."
        ),
        tier="code",
        group_label="Built-in",
        badges=["local hybrid", "in your database"],
        supports_probe=False,
    )

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def _scoped(self, conn: AsyncConnection, workspace_id: str) -> None:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"),
            {"ws": workspace_id},
        )

    async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None:
        """Record the KB's embedding dimension (the shared table holds every
        collection; there is no per-collection DDL). RLS + the id filter scope
        the write to the caller's workspace."""
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            await conn.execute(
                text(
                    "UPDATE knowledge_bases SET embed_dim = :dim, updated_at = now()"
                    " WHERE id = :kb AND workspace_id = :ws"
                ),
                {"dim": dim, "kb": kb_id, "ws": workspace_id},
            )

    async def upsert(self, workspace_id: str, kb_id: str, chunks: list[Chunk]) -> None:
        if not chunks:
            return
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            for chunk in chunks:
                await conn.execute(
                    text(
                        "INSERT INTO kb_chunks"
                        " (id, workspace_id, kb_id, document_id, ord, text, embedding, metadata)"
                        " VALUES (:id, :ws, :kb, :doc, :ord, :text,"
                        " CAST(:embedding AS vector), CAST(:metadata AS jsonb))"
                        " ON CONFLICT (id) DO UPDATE SET"
                        " ord = EXCLUDED.ord, text = EXCLUDED.text,"
                        " embedding = EXCLUDED.embedding, metadata = EXCLUDED.metadata"
                    ),
                    {
                        "id": chunk.id,
                        "ws": workspace_id,
                        "kb": kb_id,
                        "doc": chunk.document_id,
                        "ord": chunk.ord,
                        "text": chunk.text,
                        "embedding": (
                            _vector_literal(chunk.embedding)
                            if chunk.embedding is not None
                            else None
                        ),
                        "metadata": _json(chunk.metadata),
                    },
                )

    async def delete(
        self,
        workspace_id: str,
        kb_id: str,
        *,
        document_id: str | None = None,
        chunk_ids: list[str] | None = None,
    ) -> None:
        clauses = ["kb_id = :kb", "workspace_id = :ws"]
        params: dict[str, object] = {"kb": kb_id, "ws": workspace_id}
        if document_id is not None:
            clauses.append("document_id = :doc")
            params["doc"] = document_id
        if chunk_ids is not None:
            clauses.append("id = ANY(:ids)")
            params["ids"] = chunk_ids
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            await conn.execute(text(f"DELETE FROM kb_chunks WHERE {' AND '.join(clauses)}"), params)

    async def dense_search(
        self,
        workspace_id: str,
        kb_id: str,
        embedding: list[float],
        k: int,
        filters: dict[str, object] | None = None,
        *,
        metric: str = DEFAULT_DISTANCE_METRIC,
    ) -> list[ScoredChunk]:
        filter_clause, filter_params = _metadata_filter(filters)
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(_dense_sql(len(embedding), filter_clause, metric)),
                    {
                        "q": _vector_literal(embedding),
                        "kb": kb_id,
                        "ws": workspace_id,
                        "k": k,
                        **filter_params,
                    },
                )
            ).all()
        return [_scored(row) for row in rows]

    async def keyword_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        k: int,
        filters: dict[str, object] | None = None,
    ) -> list[ScoredChunk]:
        filter_clause, filter_params = _metadata_filter(filters, col="c.metadata")
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(
                        "SELECT c.id, c.document_id, c.ord, c.text, c.metadata,"
                        " ts_rank_cd(c.text_search, q) AS score"
                        " FROM kb_chunks c, plainto_tsquery('english', :query) q"
                        " WHERE c.kb_id = :kb AND c.workspace_id = :ws AND c.text_search @@ q"
                        f"{filter_clause}"
                        " ORDER BY score DESC, c.id LIMIT :k"
                    ),
                    {"query": query, "kb": kb_id, "ws": workspace_id, "k": k, **filter_params},
                )
            ).all()
        return [_scored(row) for row in rows]

    async def get_neighbors(
        self,
        workspace_id: str,
        kb_id: str,
        document_id: str,
        ord: int,
        radius: int,
    ) -> list[Chunk]:
        """The chunks either side of a hit, within the same document (D-K4).

        One range scan over `(kb_id, document_id, ord)`. The `workspace_id` and
        `kb_id` predicates are not redundant with RLS: `document_id` arrives
        from a chunk that a *filter* selected, so scoping here makes "neighbours
        never cross a KB" a property of the query rather than of a policy
        somewhere else (BC3).

        `ord` itself is excluded — the caller already has that chunk, as the hit.
        """
        if radius <= 0:
            return []
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(
                        "SELECT id, document_id, ord, text, metadata FROM kb_chunks"
                        " WHERE kb_id = :kb AND workspace_id = :ws AND document_id = :doc"
                        " AND ord BETWEEN :low AND :high AND ord <> :ord"
                        " ORDER BY ord"
                    ),
                    {
                        "kb": kb_id,
                        "ws": workspace_id,
                        "doc": document_id,
                        "low": ord - radius,
                        "high": ord + radius,
                        "ord": ord,
                    },
                )
            ).all()
        return [_chunk(row) for row in rows]

    async def get_chunks(
        self, workspace_id: str, kb_id: str, chunk_ids: Sequence[str]
    ) -> list[Chunk]:
        """The named chunks, for graph expansion (D-K13, P10.2).

        The `workspace_id`/`kb_id` predicates are not redundant with RLS for the
        reason `get_neighbors` gives, and more sharply here: these ids arrive
        from `kb_chunk_entities`, a *different* table, so scoping makes "an
        expansion never leaves this KB" a property of the query (BC3).

        Ids matching nothing are silently absent rather than an error — a chunk
        deleted since the graph was built is a stale edge, and failing a search
        over one would make an ordinary reingest look like an outage.
        """
        if not chunk_ids:
            return []
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(
                        "SELECT id, document_id, ord, text, metadata FROM kb_chunks"
                        " WHERE kb_id = :kb AND workspace_id = :ws AND id = ANY(:ids)"
                    ),
                    {"kb": kb_id, "ws": workspace_id, "ids": list(chunk_ids)},
                )
            ).all()
        return [_chunk(row) for row in rows]

    async def hybrid_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        embedding: list[float],
        k: int,
        filters: dict[str, object] | None = None,
        *,
        alpha: float | None = None,
        explain: bool = False,
        metric: str = DEFAULT_DISTANCE_METRIC,
    ) -> list[ScoredChunk]:
        """Weighted RRF (k=60) fused in one SQL statement: rank the dense and
        keyword candidate lists, sum w/(k+rank) per chunk, return the top k.

        `alpha` is the neural weight (D-K1): dense contributes alpha and
        keyword contributes 1-alpha.
        `alpha=None` binds 0.5/0.5, which scales every fused score by the same
        factor and so is **ranking-identical** to the unweighted fusion this
        method computed before — that equality is BC1 for every existing KB.
        """
        w_dense = 0.5 if alpha is None else float(alpha)
        w_keyword = 1.0 - w_dense
        candidates = max(k * 4, 20)
        # HNSW-accelerated dense ranking for known widths on cosine; exact scan
        # otherwise (see `_dense_order_expr`).
        dense_expr, dense_predicate = _dense_order_expr(len(embedding), metric)
        # Same metadata filter narrows both candidate lists before fusion (:filter
        # bound once, reused in both CTEs).
        dense_filter, filter_params = _metadata_filter(filters)
        kw_filter, _ = _metadata_filter(filters, col="c.metadata")
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(
                        "WITH dense AS ("
                        "  SELECT id, row_number() OVER ("
                        f"    ORDER BY {dense_expr}, id) AS rnk"
                        "  FROM kb_chunks"
                        "  WHERE kb_id = :kb AND workspace_id = :ws AND embedding IS NOT NULL"
                        f"{dense_predicate}{dense_filter}"
                        f"  ORDER BY {dense_expr}, id LIMIT :cand"
                        "), kw AS ("
                        "  SELECT c.id, row_number() OVER ("
                        "    ORDER BY ts_rank_cd(c.text_search, q) DESC, c.id) AS rnk"
                        "  FROM kb_chunks c, plainto_tsquery('english', :query) q"
                        "  WHERE c.kb_id = :kb AND c.workspace_id = :ws AND c.text_search @@ q"
                        f"{kw_filter}"
                        "  ORDER BY ts_rank_cd(c.text_search, q) DESC, c.id LIMIT :cand"
                        "), fused AS ("
                        "  SELECT COALESCE(d.id, kw.id) AS id,"
                        "    d.rnk AS dense_rank, kw.rnk AS keyword_rank,"
                        "    :w_dense * COALESCE(1.0/(:rrf_k + d.rnk), 0) +"
                        "    :w_keyword * COALESCE(1.0/(:rrf_k + kw.rnk), 0) AS score"
                        "  FROM dense d FULL OUTER JOIN kw ON d.id = kw.id"
                        ")"
                        " SELECT c.id, c.document_id, c.ord, c.text, c.metadata, f.score,"
                        " f.dense_rank, f.keyword_rank"
                        " FROM fused f JOIN kb_chunks c ON c.id = f.id"
                        " ORDER BY f.score DESC, c.id LIMIT :k"
                    ),
                    {
                        "q": _vector_literal(embedding),
                        "query": query,
                        "kb": kb_id,
                        "ws": workspace_id,
                        "cand": candidates,
                        "rrf_k": RRF_K,
                        "w_dense": w_dense,
                        "w_keyword": w_keyword,
                        "k": k,
                        **filter_params,
                    },
                )
            ).all()
        # The ranks are already computed by the CTE, so `explain` costs nothing
        # to produce — it only decides whether to carry them back to the caller.
        return [_scored(row, explain=explain) for row in rows]


def _json(metadata: dict[str, object]) -> str:
    import json

    return json.dumps(metadata or {})


def _chunk(row: object) -> Chunk:
    """A `kb_chunks` row without a score — what `get_neighbors` returns.

    No embedding: a neighbour is fetched to be *read*, by a model or a person,
    and shipping the vector would be several kilobytes per chunk that nothing
    downstream looks at.
    """
    import json

    r = row
    raw_meta = r.metadata  # type: ignore[attr-defined]
    return Chunk(
        id=str(r.id),  # type: ignore[attr-defined]
        document_id=str(r.document_id),  # type: ignore[attr-defined]
        ord=int(r.ord),  # type: ignore[attr-defined]
        text=str(r.text),  # type: ignore[attr-defined]
        embedding=None,
        metadata=json.loads(raw_meta) if isinstance(raw_meta, str) else (raw_meta or {}),
    )


def _scored(row: object, *, explain: bool = False) -> ScoredChunk:
    import json

    r = row
    raw_meta = r.metadata  # type: ignore[attr-defined]
    metadata = json.loads(raw_meta) if isinstance(raw_meta, str) else (raw_meta or {})
    debug: dict[str, object] | None = None
    if explain:
        # A NULL rank means the chunk was outside that candidate list entirely,
        # which the UI renders as "not matched" — distinct from a poor rank.
        dense_rank = r.dense_rank  # type: ignore[attr-defined]
        keyword_rank = r.keyword_rank  # type: ignore[attr-defined]
        debug = {
            "dense_rank": int(dense_rank) if dense_rank is not None else None,
            "keyword_rank": int(keyword_rank) if keyword_rank is not None else None,
        }
    return ScoredChunk(
        chunk=Chunk(
            id=str(r.id),  # type: ignore[attr-defined]
            document_id=str(r.document_id),  # type: ignore[attr-defined]
            ord=int(r.ord),  # type: ignore[attr-defined]
            text=str(r.text),  # type: ignore[attr-defined]
            embedding=None,
            metadata=metadata,
        ),
        score=float(r.score),  # type: ignore[attr-defined]
        debug=debug,
    )
