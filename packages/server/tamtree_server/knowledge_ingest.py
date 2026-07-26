"""P6.1 server-side KB ingest seams: `PostgresKbStore` (document lifecycle) and
`ServerIngestor` (the heavy pipeline). Injected onto `RuntimeContext` at worker
boot so `KbIngestWorkflow` can run them as activities — the engine stays free of
the nodes/AI stacks (§20.2); this module composes them here in the server.
"""

import json
import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.models import IngestPlan, IngestResult
from tamtree_engine.stores import ModelResolver, ObjectStore
from tamtree_sdk import PluginRegistry
from tamtree_sdk.extensions import SourceDocument
from tamtree_sdk.host import HostServices
from tamtree_sdk.http_client import SafeHttpClient
from tamtree_sdk.ids import uuid7
from tamtree_sdk.vectorstore import Chunk, VectorStoreAdapter

from tamtree_server.declarative_extensions import resolve_knowledge_source
from tamtree_server.vectorstores import resolve_adapter

logger = logging.getLogger(__name__)

__all__ = ["PostgresKbStore", "ServerIngestor"]

_MAX_ERROR_LEN = 500
_MAX_STAGE_LEN = 200
# Children carry the parent's bytes by reference; the kind names where they came
# from so a later pass (and the studio) can tell a discovered row from an
# authored one.
_CHILD_SOURCE_KIND = "child"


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
    """`IngestContext` v2 (D-G8) — everything a knowledge source may reach.

    v1 handed a source the object store and nothing else, which is why every
    credential-bearing or discovery-shaped source had to be written inside this
    package, reaching past the contract to the server's own tables. The four
    additions below are that contract instead: credentials through the host
    (BC-D), egress-policed HTTP, stage reporting, and child emission with the
    keying and dedupe owned here rather than by each source.

    `document_id` is the parent being ingested. It is **not** on the Protocol: a
    source has no business knowing its own document id, and `emit_child` /
    `report_stage` are the two things that would have needed it.
    """

    def __init__(
        self,
        object_store: ObjectStore,
        workspace_id: str,
        kb_id: str,
        *,
        document_id: str = "",
        engine: AsyncEngine | None = None,
        host: HostServices | None = None,
        block_private: bool = True,
    ) -> None:
        self.workspace_id = workspace_id
        self.kb_id = kb_id
        self._store = object_store
        self._document_id = document_id
        self._engine = engine
        self._host = host
        self._block_private = block_private

    async def put_object(self, data: bytes, mime_type: str) -> str:
        key = f"kb/{self.workspace_id}/{self.kb_id}/{uuid7()}"
        await self._store.put_bytes(key, data)
        return key

    async def credential(self, credential_id: str) -> dict[str, str]:
        """Decrypt one of *this workspace's* credentials.

        The workspace comes from the context, never from the caller — a source
        cannot ask for someone else's, and `HostServices.credential` enforces the
        scope regardless (BC-D). `KeyError` when the host is absent too: an
        ephemeral registry that cannot decrypt anything must look the same to a
        source as a credential that does not exist, not silently succeed with {}.
        """
        if self._host is None:
            raise KeyError(f"credential {credential_id!r} is not resolvable without a host")
        return await self._host.credential(self.workspace_id, credential_id)

    def http(self) -> SafeHttpClient:
        """The egress-policed client. The workspace's private-range posture
        travels here, so a source gets no exception the declarative tier lacks."""
        return SafeHttpClient(block_private=self._block_private)

    async def report_stage(self, stage: str) -> None:
        """Best-effort progress. Never raises: a source that has already pulled
        gigabytes must not lose them because a progress write lost a race."""
        if self._engine is None or not self._document_id:
            return
        try:
            async with self._engine.begin() as conn:
                await conn.execute(
                    text("SELECT set_config('app.workspace_id', :ws, true)"),
                    {"ws": self.workspace_id},
                )
                await conn.execute(
                    text(
                        "UPDATE kb_documents SET ingest_stage = :stage, updated_at = now()"
                        " WHERE id = :doc AND workspace_id = :ws"
                    ),
                    {
                        "stage": stage[:_MAX_STAGE_LEN],
                        "doc": self._document_id,
                        "ws": self.workspace_id,
                    },
                )
        except Exception:
            logger.warning(
                "ingest stage %r for document %s could not be recorded; the ingest continues",
                stage,
                self._document_id,
                exc_info=True,
            )

    async def emit_child(self, doc: SourceDocument) -> str:
        """Create or update one child document under the parent; returns its id.

        Idempotent on `(parent, uri)` via 0052's partial unique index, so a
        re-fetch that rediscovers the same remote object updates its row instead
        of adding a second one. Children land `status='pending'`: they are
        discovered here, not yet parsed or embedded.
        """
        if self._engine is None or not self._document_id:
            raise RuntimeError("emit_child needs a database and a parent document")
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"),
                {"ws": self.workspace_id},
            )
            child_id = (
                await conn.execute(
                    text(
                        "INSERT INTO kb_documents"
                        " (id, workspace_id, kb_id, parent_document_id, source_kind,"
                        "  source_config, uri, mime_type, status)"
                        " VALUES (:id, :ws, :kb, :parent, :kind,"
                        "  CAST(:config AS jsonb), :uri, :mime, 'pending')"
                        " ON CONFLICT (workspace_id, kb_id, parent_document_id, uri)"
                        " WHERE parent_document_id IS NOT NULL DO UPDATE"
                        " SET mime_type = EXCLUDED.mime_type,"
                        "     source_config = EXCLUDED.source_config,"
                        "     updated_at = now()"
                        " RETURNING id"
                    ),
                    {
                        "id": str(uuid7()),
                        "ws": self.workspace_id,
                        "kb": self.kb_id,
                        "parent": self._document_id,
                        "kind": _CHILD_SOURCE_KIND,
                        # The content the parent already wrote to the object
                        # store; a later pass reads it back by this key.
                        "config": json.dumps(
                            {"content_ref": doc.content_ref, "metadata": doc.metadata}
                        ),
                        "uri": doc.uri,
                        "mime": doc.mime_type,
                    },
                )
            ).scalar_one()
        return str(child_id)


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

    async def _record_source_version(self, plan: IngestPlan, version: int) -> None:
        """Stamp the resolved extension version onto the document (D-H1).

        Best-effort, like `report_stage`: provenance is worth having and never
        worth losing an ingest over.
        """
        try:
            async with self._engine.begin() as conn:
                await conn.execute(
                    text("SELECT set_config('app.workspace_id', :ws, true)"),
                    {"ws": plan.workspace_id},
                )
                await conn.execute(
                    text(
                        "UPDATE kb_documents SET source_version = :version, updated_at = now()"
                        " WHERE id = :doc AND workspace_id = :ws"
                    ),
                    {"version": version, "doc": plan.document_id, "ws": plan.workspace_id},
                )
        except Exception:
            logger.warning(
                "could not record source version for document %s", plan.document_id, exc_info=True
            )

    async def ingest(self, plan: IngestPlan) -> IngestResult:
        from tamtree_ai.embeddings import embed_texts
        from tamtree_nodes.knowledge import chunk_text, parse_document

        # One resolution point, two tiers behind it (D-G5): registry first, then
        # this workspace's declarative rows, returning the same Protocol either
        # way — nothing below here knows which tier it got.
        try:
            resolved = await resolve_knowledge_source(
                self._registry,
                workspace_id=plan.workspace_id,
                kind=plan.source_kind,
                engine=self._engine,
                block_private=self._block_private,
            )
        except KeyError as exc:
            raise RuntimeError(f"no knowledge source for kind {plan.source_kind!r}") from exc
        source = resolved.source
        # D-H1: record the version this run actually resolved, before fetching
        # rather than after, so a *failed* ingest is still attributable to the
        # spec revision that failed it. Recording, not pinning — the next run
        # resolves afresh and may legitimately get a newer version.
        await self._record_source_version(plan, resolved.version)
        adapter = await self._adapter(plan.workspace_id, plan.kb_id)
        # v2 (D-G8): the context carries credentials, HTTP, stage reporting and
        # child emission. `registry.host` is `None` on ephemeral registries, and
        # the context degrades honestly rather than pretending — `credential`
        # raises `KeyError` there, exactly as a missing credential would.
        ctx = _IngestContext(
            self._object_store,
            plan.workspace_id,
            plan.kb_id,
            document_id=plan.document_id,
            engine=self._engine,
            host=self._registry.host,
            block_private=self._block_private,
        )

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
