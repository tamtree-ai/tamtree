"""P6.1 server-side KB ingest seams: `PostgresKbStore` (document lifecycle) and
`ServerIngestor` (the heavy pipeline). Injected onto `RuntimeContext` at worker
boot so `KbIngestWorkflow` can run them as activities — the engine stays free of
the nodes/AI stacks (§20.2); this module composes them here in the server.
"""

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.models import IngestPlan, IngestResult
from tamtree_engine.stores import ModelResolver, ObjectStore
from tamtree_sdk import PluginRegistry
from tamtree_sdk.ids import uuid7
from tamtree_sdk.vectorstore import Chunk, VectorStoreAdapter

from tamtree_server.declarative_extensions import resolve_knowledge_source
from tamtree_server.vectorstores import resolve_adapter

__all__ = ["PostgresKbStore", "ServerIngestor"]

_MAX_ERROR_LEN = 500


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else {}
    return {}


class PostgresKbStore:
    """`KbStore` seam: owns the kb_documents status machine and reads the KB +
    document config the ingest needs. RLS-scoped per call."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def prepare_ingest(self, workspace_id: str, document_id: str) -> IngestPlan:
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT d.kb_id, d.source_kind, d.source_config,"
                        " k.embed_profile, k.chunk_target_tokens, k.chunk_overlap_pct"
                        " FROM kb_documents d JOIN knowledge_bases k ON k.id = d.kb_id"
                        " WHERE d.id = :doc AND d.workspace_id = :ws"
                    ),
                    {"doc": document_id, "ws": workspace_id},
                )
            ).first()
            if row is None:
                raise KeyError(f"kb document {document_id!r} not found")
            await conn.execute(
                text(
                    "UPDATE kb_documents SET status = 'ingesting', error = '', updated_at = now()"
                    " WHERE id = :doc"
                ),
                {"doc": document_id},
            )
        return IngestPlan(
            workspace_id=workspace_id,
            kb_id=str(row.kb_id),
            document_id=document_id,
            embed_profile=str(row.embed_profile or ""),
            chunk_target_tokens=int(row.chunk_target_tokens),
            chunk_overlap_pct=int(row.chunk_overlap_pct),
            source_kind=str(row.source_kind),
            source_config=_as_dict(row.source_config),
        )

    async def complete_ingest(
        self, workspace_id: str, document_id: str, *, chunk_count: int
    ) -> None:
        await self._set_status(
            workspace_id, document_id, status="ready", chunk_count=chunk_count, error=""
        )

    async def fail_ingest(self, workspace_id: str, document_id: str, *, error: str) -> None:
        await self._set_status(
            workspace_id, document_id, status="error", error=error[:_MAX_ERROR_LEN]
        )

    async def _set_status(
        self,
        workspace_id: str,
        document_id: str,
        *,
        status: str,
        error: str,
        chunk_count: int | None = None,
    ) -> None:
        assignments = "status = :status, error = :error, updated_at = now()"
        params: dict[str, Any] = {
            "status": status,
            "error": error,
            "doc": document_id,
            "ws": workspace_id,
        }
        if chunk_count is not None:
            assignments += ", chunk_count = :chunk_count"
            params["chunk_count"] = chunk_count
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            await conn.execute(
                text(
                    f"UPDATE kb_documents SET {assignments} WHERE id = :doc AND workspace_id = :ws"
                ),
                params,
            )


class _IngestContext:
    """`IngestContext` for a KnowledgeSource: writes fetched bytes to the object
    store under a per-(workspace, kb) key."""

    def __init__(self, object_store: ObjectStore, workspace_id: str, kb_id: str) -> None:
        self.workspace_id = workspace_id
        self.kb_id = kb_id
        self._store = object_store

    async def put_object(self, data: bytes, mime_type: str) -> str:
        key = f"kb/{self.workspace_id}/{self.kb_id}/{uuid7()}"
        await self._store.put_bytes(key, data)
        return key


class ServerIngestor:
    """`Ingestor` seam: fetch (registry KnowledgeSource) → parse/chunk (nodes) →
    embed (AI) → ensure_collection + upsert (registry VectorStoreAdapter). Heavy
    imports (nodes parse/chunk, AI embeddings) are lazy so pipeline-only workers
    never load them."""

    def __init__(
        self,
        *,
        engine: AsyncEngine,
        registry: PluginRegistry,
        object_store: ObjectStore,
        models: ModelResolver,
        block_private: bool = True,
    ) -> None:
        # `engine` is needed only to read the KB's `vector_store` (§17.5): the
        # heavy `IngestPlan` is an engine-package model this batch cannot extend
        # (§20.2), so the store name is looked up here rather than carried on it.
        self._engine = engine
        self._registry = registry
        self._object_store = object_store
        self._models = models
        # Declarative sources fetch through `SafeHttpClient`; the workspace egress
        # posture travels here so the declarative tier gets no private-range
        # exception the code tier would have to be granted explicitly (§17.3).
        self._block_private = block_private

    async def _adapter(self, workspace_id: str, kb_id: str) -> VectorStoreAdapter:
        """Resolve the KB's configured vector store (§17.5). Raises
        `UnknownVectorStoreError` when the store is unregistered, which fails
        the ingest activity (surfaced to the KB as an ingest error)."""
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            store = (
                await conn.execute(
                    text(
                        "SELECT vector_store FROM knowledge_bases"
                        " WHERE id = :kb AND workspace_id = :ws"
                    ),
                    {"kb": kb_id, "ws": workspace_id},
                )
            ).scalar_one()
        return resolve_adapter(self._registry, str(store))

    async def ingest(self, plan: IngestPlan) -> IngestResult:
        from tamtree_ai.embeddings import embed_texts
        from tamtree_nodes.knowledge import chunk_text, parse_document

        # One resolution point, two tiers behind it (D-G5): registry first, then
        # this workspace's declarative rows, returning the same Protocol either
        # way — nothing below here knows which tier it got.
        try:
            source = await resolve_knowledge_source(
                self._registry,
                workspace_id=plan.workspace_id,
                kind=plan.source_kind,
                engine=self._engine,
                block_private=self._block_private,
            )
        except KeyError as exc:
            raise RuntimeError(f"no knowledge source for kind {plan.source_kind!r}") from exc
        adapter = await self._adapter(plan.workspace_id, plan.kb_id)
        ctx = _IngestContext(self._object_store, plan.workspace_id, plan.kb_id)

        texts: list[str] = []
        iterator = await source.fetch(plan.source_config, ctx)
        async for doc in iterator:
            data = await self._object_store.get_bytes(doc.content_ref)
            if data is None:
                raise RuntimeError(f"content {doc.content_ref!r} missing from the object store")
            parsed = parse_document(data, doc.mime_type)
            texts.extend(
                chunk_text(
                    parsed,
                    target_tokens=plan.chunk_target_tokens,
                    overlap_pct=plan.chunk_overlap_pct,
                )
            )

        # Reingest is idempotent: replace this document's chunks wholesale.
        if not texts:
            await adapter.delete(plan.workspace_id, plan.kb_id, document_id=plan.document_id)
            return IngestResult(chunk_count=0, embed_dim=0)

        profile = await self._models.resolve_profile(plan.workspace_id, plan.embed_profile or None)
        if profile is None:
            raise RuntimeError(f"embedding profile {plan.embed_profile!r} not found")
        batch = await embed_texts(profile, texts)

        await adapter.ensure_collection(plan.workspace_id, plan.kb_id, batch.dim)
        await adapter.delete(plan.workspace_id, plan.kb_id, document_id=plan.document_id)
        chunks = [
            Chunk(
                id=str(uuid7()),
                document_id=plan.document_id,
                ord=ordinal,
                text=chunk,
                embedding=vector,
                metadata={},
            )
            for ordinal, (chunk, vector) in enumerate(zip(texts, batch.vectors, strict=True))
        ]
        await adapter.upsert(plan.workspace_id, plan.kb_id, chunks)
        return IngestResult(chunk_count=len(chunks), embed_dim=batch.dim)
