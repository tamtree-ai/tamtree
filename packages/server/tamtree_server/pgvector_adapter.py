"""P6.2 pgvector `VectorStoreAdapter` (§17.5) — the default, zero-extra-service
vector store. Registered as a first-party plugin via `tamtree.plugins`
(`configure` runs at worker/API boot before `registry.discover()`, mirroring
the envelope credential provider).

Tenant isolation is unbypassable (§7.1): every method sets `app.workspace_id`
so FORCE RLS on `kb_chunks` denies cross-workspace rows even if a caller
forgets the `kb_id` filter. Embeddings cross the wire as pgvector literal
strings (`[a,b,c]::vector`), so the adapter needs no pgvector Python bindings.

- dense: cosine (`<=>`) — HNSW-accelerated for known embedding widths (P6.3),
  exact scan otherwise
- keyword: `plainto_tsquery` over the STORED tsvector (GIN-indexed)
- hybrid: reciprocal-rank fusion (k=60) computed in one SQL statement
"""

from collections.abc import Sequence
from typing import ClassVar

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_sdk import PluginRegistry
from tamtree_sdk.extension_manifest import ExtensionManifest
from tamtree_sdk.groups import GROUP_VECTOR_STORES
from tamtree_sdk.vectorstore import (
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


def _dense_order_expr(dim: int) -> tuple[str, str]:
    """SQL `(order_expr, extra_predicate)` for a dense cosine ranking.

    For a width with an HNSW index (0017) the ordering casts the dimensionless
    column to the indexed projection (`vector({dim})`, or `halfvec({dim})` above
    the 2000-dim `vector` HNSW cap) and the predicate restricts to that width —
    both exactly matching the partial expression index so the planner can use
    it. `{dim}` is interpolated as a literal int (it comes from `len(embedding)`,
    never user input; a bind param cannot parametrize a cast's type). Any other
    width keeps the original exact-scan expression over the whole column.
    """
    if dim in _HNSW_DIMS:
        vec_type = "halfvec" if dim > _HNSW_MAX_VECTOR_DIM else "vector"
        expr = f"(embedding::{vec_type}({dim})) <=> CAST(:q AS {vec_type}({dim}))"
        return expr, f" AND vector_dims(embedding) = {dim}"
    return "embedding <=> CAST(:q AS vector)", ""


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


def _dense_sql(dim: int, filter_clause: str = "") -> str:
    """The adapter's dense-search statement for an embedding of width `dim`
    (binds `:q`, `:kb`, `:ws`, `:k`, plus `:filter` when `filter_clause` is set).
    Factored out so the HNSW proof test can `EXPLAIN` the exact SQL the adapter
    runs."""
    order_expr, predicate = _dense_order_expr(dim)
    return (
        "SELECT id, document_id, ord, text, metadata,"
        f" 1 - ({order_expr}) AS score"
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
    ) -> list[ScoredChunk]:
        filter_clause, filter_params = _metadata_filter(filters)
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(_dense_sql(len(embedding), filter_clause)),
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

    async def hybrid_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        embedding: list[float],
        k: int,
        filters: dict[str, object] | None = None,
    ) -> list[ScoredChunk]:
        """RRF (k=60) fused in one SQL statement: rank the dense and keyword
        candidate lists, sum 1/(k+rank) per chunk, return the top k."""
        candidates = max(k * 4, 20)
        # HNSW-accelerated dense ranking for known widths; exact scan otherwise.
        dense_expr, dense_predicate = _dense_order_expr(len(embedding))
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
                        "    COALESCE(1.0/(:rrf_k + d.rnk), 0) +"
                        "    COALESCE(1.0/(:rrf_k + kw.rnk), 0) AS score"
                        "  FROM dense d FULL OUTER JOIN kw ON d.id = kw.id"
                        ")"
                        " SELECT c.id, c.document_id, c.ord, c.text, c.metadata, f.score"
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
                        "k": k,
                        **filter_params,
                    },
                )
            ).all()
        return [_scored(row) for row in rows]


def _json(metadata: dict[str, object]) -> str:
    import json

    return json.dumps(metadata or {})


def _scored(row: object) -> ScoredChunk:
    import json

    r = row
    raw_meta = r.metadata  # type: ignore[attr-defined]
    metadata = json.loads(raw_meta) if isinstance(raw_meta, str) else (raw_meta or {})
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
    )
