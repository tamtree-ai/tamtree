"""P6.2 pgvector `VectorStoreAdapter` (§17.5) — the default, zero-extra-service
vector store. Registered as a first-party plugin via `tamtree.plugins`
(`configure` runs at worker/API boot before `registry.discover()`, mirroring
the envelope credential provider).

Tenant isolation is unbypassable (§7.1): every method sets `app.workspace_id`
so FORCE RLS on `kb_chunks` denies cross-workspace rows even if a caller
forgets the `kb_id` filter. Embeddings cross the wire as pgvector literal
strings (`[a,b,c]::vector`), so the adapter needs no pgvector Python bindings.

- dense: exact cosine (`<=>`) — see migration 0013 on why ANN indexing waits
- keyword: `plainto_tsquery` over the STORED tsvector (GIN-indexed)
- hybrid: reciprocal-rank fusion (k=60) computed in one SQL statement
"""

from collections.abc import Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_sdk import PluginRegistry
from tamtree_sdk.groups import GROUP_VECTOR_STORES
from tamtree_sdk.vectorstore import (
    RRF_K,
    AdapterCapabilities,
    Chunk,
    ScoredChunk,
    VectorStoreAdapterBase,
)

__all__ = ["PgVectorAdapter", "configure", "register"]

_engine: AsyncEngine | None = None


def configure(*, engine: AsyncEngine) -> None:
    """Called from API/worker boot before ``registry.discover()``."""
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
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(
                        "SELECT id, document_id, ord, text, metadata,"
                        " 1 - (embedding <=> CAST(:q AS vector)) AS score"
                        " FROM kb_chunks"
                        " WHERE kb_id = :kb AND workspace_id = :ws AND embedding IS NOT NULL"
                        " ORDER BY embedding <=> CAST(:q AS vector) LIMIT :k"
                    ),
                    {"q": _vector_literal(embedding), "kb": kb_id, "ws": workspace_id, "k": k},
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
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(
                        "SELECT c.id, c.document_id, c.ord, c.text, c.metadata,"
                        " ts_rank_cd(c.text_search, q) AS score"
                        " FROM kb_chunks c, plainto_tsquery('english', :query) q"
                        " WHERE c.kb_id = :kb AND c.workspace_id = :ws AND c.text_search @@ q"
                        " ORDER BY score DESC, c.id LIMIT :k"
                    ),
                    {"query": query, "kb": kb_id, "ws": workspace_id, "k": k},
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
        async with self._engine.begin() as conn:
            await self._scoped(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(
                        "WITH dense AS ("
                        "  SELECT id, row_number() OVER ("
                        "    ORDER BY embedding <=> CAST(:q AS vector)) AS rnk"
                        "  FROM kb_chunks"
                        "  WHERE kb_id = :kb AND workspace_id = :ws AND embedding IS NOT NULL"
                        "  ORDER BY embedding <=> CAST(:q AS vector) LIMIT :cand"
                        "), kw AS ("
                        "  SELECT c.id, row_number() OVER ("
                        "    ORDER BY ts_rank_cd(c.text_search, q) DESC, c.id) AS rnk"
                        "  FROM kb_chunks c, plainto_tsquery('english', :query) q"
                        "  WHERE c.kb_id = :kb AND c.workspace_id = :ws AND c.text_search @@ q"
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
