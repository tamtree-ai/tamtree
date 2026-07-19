"""P6.2 managed `knowledge.search` tool (§17.6 ToolRuntime path).

A native tool agents call as `knowledge.search(kb_id, query, k, mode, threshold,
filters)`: it reads the KB's embedding profile + retriever config (mode, default
top-k, score floor, metadata filters), embeds the query (dense/hybrid), and
searches through the workspace's `VectorStoreAdapter`. Retrieved chunk ids
travel back in the result so the step record can capture them for the P7.1
groundedness guardrail.

Retriever config (P6.7) is a KB default that each call may override:

- `k` — clamped to 1..50; falls back to the KB's `retriever_top_k`.
- `mode` — `hybrid | dense | keyword`; falls back to the KB's `retriever_mode`.
- `filters` — metadata equality map; **merged over** the KB's default filters
  (per-call keys win) and passed to the adapter's candidate query.
- `threshold` — a minimum score; falls back to the KB's `retriever_min_score`.
  Applied as a post-filter on the returned score (mode-dependent scale).
"""

import time
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import ModelResolver
from tamtree_sdk import PluginRegistry
from tamtree_sdk.tools import BinaryPutter, ToolLimits, ToolResult, ToolSpec
from tamtree_sdk.vectorstore import ScoredChunk, VectorStoreAdapter

from tamtree_server.vectorstores import UnknownVectorStoreError, resolve_adapter

__all__ = ["KnowledgeSearchRuntime"]

ENTRYPOINT = "knowledge.search"
_MIN_K = 1
_MAX_K = 50


class KnowledgeSearchRuntime:
    """`ToolRuntime` for the managed knowledge.search native tool."""

    name = ENTRYPOINT

    def __init__(
        self, *, engine: AsyncEngine, registry: PluginRegistry, models: ModelResolver
    ) -> None:
        self._engine = engine
        self._registry = registry
        self._models = models

    def _adapter(self, vector_store: str) -> VectorStoreAdapter:
        """Resolve the KB's configured vector store (§17.5). An unregistered
        store is surfaced by the caller as a tool-level failure, not a crash."""
        return resolve_adapter(self._registry, vector_store)

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: BinaryPutter | None = None,
    ) -> ToolResult:
        start = time.monotonic()
        kb_id = str(input.get("kb_id") or input.get("kb") or "")
        query = str(input.get("query") or "")
        if not kb_id or not query:
            return self._fail("kb_id and query are required", start)
        requested_mode = str(input.get("mode") or "")

        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT embed_profile, retriever_mode, retriever_top_k,"
                        " retriever_min_score, retriever_filters, vector_store"
                        " FROM knowledge_bases WHERE id = :kb AND workspace_id = :ws"
                    ),
                    {"kb": kb_id, "ws": workspace_id},
                )
            ).first()
        if row is None:
            return self._fail(f"knowledge base {kb_id!r} not found", start)
        mode = requested_mode or str(row.retriever_mode)
        # Per-call k falls back to the KB default, then clamps to [1, 50].
        k = _as_k(input.get("k"), row.retriever_top_k)
        # Per-call filters merge over the KB defaults (call keys win).
        filters = {**_as_filters(row.retriever_filters), **_as_filters(input.get("filters"))}
        threshold = _as_threshold(input.get("threshold"), row.retriever_min_score)

        try:
            adapter = self._adapter(str(row.vector_store))
        except UnknownVectorStoreError as error:
            return self._fail(str(error), start)
        try:
            scored = await self._search(
                adapter,
                workspace_id,
                kb_id,
                query,
                k,
                mode,
                str(row.embed_profile or ""),
                filters or None,
            )
        except Exception as error:  # surface as a tool error, not a crash
            return self._fail(str(error), start)

        if threshold is not None:
            scored = [s for s in scored if s.score >= threshold]

        chunks = [
            {
                "id": s.chunk.id,
                "text": s.chunk.text,
                "score": s.score,
                "document_id": s.chunk.document_id,
                "ord": s.chunk.ord,
            }
            for s in scored
        ]
        output: dict[str, Any] = {
            "chunks": chunks,
            "chunk_ids": [c["id"] for c in chunks],  # per-step capture (P7.1 groundedness)
        }
        return ToolResult(ok=True, output=output, error=None, duration_ms=_elapsed_ms(start))

    async def _search(
        self,
        adapter: VectorStoreAdapter,
        workspace_id: str,
        kb_id: str,
        query: str,
        k: int,
        mode: str,
        embed_profile: str,
        filters: dict[str, Any] | None,
    ) -> list[ScoredChunk]:
        if mode == "keyword":
            return await adapter.keyword_search(workspace_id, kb_id, query, k, filters)
        embedding = await self._embed_query(workspace_id, embed_profile, query)
        if mode == "dense":
            return await adapter.dense_search(workspace_id, kb_id, embedding, k, filters)
        return await adapter.hybrid_search(workspace_id, kb_id, query, embedding, k, filters)

    async def _embed_query(self, workspace_id: str, embed_profile: str, query: str) -> list[float]:
        from tamtree_ai.embeddings import embed_texts

        profile = await self._models.resolve_profile(workspace_id, embed_profile or None)
        if profile is None:
            raise RuntimeError(f"embedding profile {embed_profile!r} not found")
        batch = await embed_texts(profile, [query])
        return batch.vectors[0]

    def _fail(self, message: str, start: float) -> ToolResult:
        return ToolResult(ok=False, output=None, error=message, duration_ms=_elapsed_ms(start))


def _as_k(call_value: object, kb_default: object) -> int:
    """The effective result count: the per-call `k` if numeric, else the KB's
    `retriever_top_k`, clamped to [1, 50]. A non-numeric `k` (a bad tool arg)
    falls back to the default rather than raising."""
    for candidate in (call_value, kb_default):
        if isinstance(candidate, (int, float, str)):
            try:
                return min(max(int(candidate), _MIN_K), _MAX_K)
            except (TypeError, ValueError):
                continue
    return _MIN_K


def _as_filters(value: object) -> dict[str, Any]:
    """A metadata-filter map, defensively coerced. A non-dict (or a jsonb column
    that arrived as a str) yields an empty filter rather than a crash — the tool
    never fails a search over a malformed filter."""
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


def _elapsed_ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)
