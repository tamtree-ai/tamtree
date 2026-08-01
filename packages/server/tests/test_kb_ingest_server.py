"""P6.1b server ingest seams end-to-end: ServerIngestor drives
fetch → parse → chunk → embed → upsert against the real pgvector adapter, and
PostgresKbStore runs the document status machine. Uses the deterministic fake
embedding profile (offline) and the NOBYPASSRLS tamtree_engine role."""

import json
import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_sdk import PluginRegistry
from tamtree_server.knowledge_ingest import PostgresKbStore, ServerIngestor
from tamtree_server.pgvector_adapter import PgVectorAdapter
from tamtree_server.pgvector_adapter import configure as configure_pgvector

_FAKE_PROFILE: dict[str, Any] = {
    "id": "11111111-1111-1111-1111-111111111111",
    "name": "fake",
    "provider": "fake",
    "model": "fakemodel",
    "params": {},
    "api_key": None,
    "is_default": True,
}


def _as_json(value: Any) -> dict[str, Any]:
    """A jsonb column arrives as a str (asyncpg) or an already-parsed dict."""
    return json.loads(value) if isinstance(value, str) else dict(value)


class FakeModels:
    async def resolve_profile(
        self, workspace_id: str, name: str | None = None
    ) -> dict[str, Any] | None:
        return _FAKE_PROFILE

    async def resolve_route(
        self,
        workspace_id: str,
        *,
        tier: str | None = None,
        profile_name: str | None = None,
    ) -> list[dict[str, Any]]:
        profile = await self.resolve_profile(workspace_id, profile_name)
        return [profile] if profile is not None else []

    async def test_connection(self, workspace_id: str, profile_id: str) -> dict[str, Any]:
        return {"ok": True, "message": "connected", "latency_ms": 0}

    async def resolve_pricing(self, provider: str, model: str) -> dict[str, Any] | None:
        return None


async def _seed(admin: AsyncEngine) -> tuple[str, str, str]:
    ws, kb, doc = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    async with admin.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :s, :s)"),
            {"id": ws, "s": f"ws-{ws[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO knowledge_bases (id, workspace_id, name, embed_profile,"
                " chunk_target_tokens, chunk_overlap_pct)"
                " VALUES (:id, :ws, 'KB', 'fake', 40, 25)"
            ),
            {"id": kb, "ws": ws},
        )
        await conn.execute(
            text(
                "INSERT INTO kb_documents (id, workspace_id, kb_id, source_kind, source_config)"
                " VALUES (:id, :ws, :kb, 'upload', CAST(:cfg AS jsonb))"
            ),
            {
                "id": doc,
                "ws": ws,
                "kb": kb,
                "cfg": '{"content_ref": "REF", "mime_type": "text/markdown"}',
            },
        )
    return ws, kb, doc


@pytest.fixture
def registry(engine_role_engine: AsyncEngine) -> PluginRegistry:
    configure_pgvector(engine=engine_role_engine)
    reg = PluginRegistry()
    reg.discover()
    return reg


async def test_ingest_upload_end_to_end(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    ws, kb, doc = await _seed(admin_engine)
    store = InMemoryObjectStore()
    # Simulate the document-create API having stored the upload bytes.
    body = " ".join(f"word{i}" for i in range(100))
    await store.put_bytes("REF", body.encode())

    kb_store = PostgresKbStore(engine_role_engine)
    plan = await kb_store.prepare_ingest(ws, doc)
    assert plan.source_kind == "upload"
    assert plan.chunk_target_tokens == 40

    ingestor = ServerIngestor(
        engine=engine_role_engine, registry=registry, object_store=store, models=FakeModels()
    )
    result = await ingestor.ingest(plan)
    assert result.chunk_count > 1  # 100 words at 40/chunk with overlap → several chunks
    assert result.embed_dim == 8  # fake embedding dims

    await kb_store.complete_ingest(ws, doc, chunk_count=result.chunk_count)

    # The chunks are searchable through the same adapter (dense + keyword).
    adapter = PgVectorAdapter(engine_role_engine)
    keyword = await adapter.keyword_search(ws, kb, "word5", k=10)
    assert keyword, "ingested chunks must be keyword-searchable"

    # Document status reflects ready + chunk_count; KB embed_dim recorded.
    async with admin_engine.connect() as conn:
        docrow = (
            await conn.execute(
                text("SELECT status, chunk_count, source_version FROM kb_documents WHERE id = :id"),
                {"id": doc},
            )
        ).first()
        dim = (
            await conn.execute(
                text("SELECT embed_dim FROM knowledge_bases WHERE id = :id"), {"id": kb}
            )
        ).scalar_one()
    assert docrow is not None
    assert docrow.status == "ready"
    assert docrow.chunk_count == result.chunk_count
    assert dim == 8
    # D-H1: the run records the extension version it resolved. `upload` is a code
    # source with no declared manifest, which is version 1 — the point is that
    # *something* is recorded, so a document can be traced to what produced it.
    assert docrow.source_version == 1


async def test_reingest_replaces_chunks(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    ws, _kb, doc = await _seed(admin_engine)
    store = InMemoryObjectStore()
    await store.put_bytes("REF", (" ".join(f"a{i}" for i in range(100))).encode())
    plan = await PostgresKbStore(engine_role_engine).prepare_ingest(ws, doc)
    ingestor = ServerIngestor(
        engine=engine_role_engine, registry=registry, object_store=store, models=FakeModels()
    )
    first = await ingestor.ingest(plan)

    # Re-ingest the same document (idempotent replace) → chunk count unchanged.
    second = await ingestor.ingest(plan)
    assert second.chunk_count == first.chunk_count
    async with admin_engine.connect() as conn:
        total = (
            await conn.execute(
                text("SELECT count(*) FROM kb_chunks WHERE document_id = :d"), {"d": doc}
            )
        ).scalar_one()
    assert total == first.chunk_count  # not doubled


async def test_fail_ingest_records_error(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    ws, _, doc = await _seed(admin_engine)
    kb_store = PostgresKbStore(engine_role_engine)
    await kb_store.prepare_ingest(ws, doc)
    await kb_store.fail_ingest(ws, doc, error="boom")
    async with admin_engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT status, error FROM kb_documents WHERE id = :id"), {"id": doc}
            )
        ).first()
    assert row is not None
    assert row.status == "error"
    assert row.error == "boom"


# -- P3.1 (D-K3): the strategy reaches the chunker and its metadata lands ------


async def _seed_with(admin: AsyncEngine, *, strategy: str, mime: str) -> tuple[str, str, str]:
    ws, kb, doc = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    async with admin.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :s, :s)"),
            {"id": ws, "s": f"ws-{ws[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO knowledge_bases (id, workspace_id, name, embed_profile,"
                " chunk_target_tokens, chunk_overlap_pct, chunk_strategy)"
                " VALUES (:id, :ws, 'KB', 'fake', 800, 15, :strategy)"
            ),
            {"id": kb, "ws": ws, "strategy": strategy},
        )
        await conn.execute(
            text(
                "INSERT INTO kb_documents (id, workspace_id, kb_id, source_kind, source_config)"
                " VALUES (:id, :ws, :kb, 'upload', CAST(:cfg AS jsonb))"
            ),
            {
                "id": doc,
                "ws": ws,
                "kb": kb,
                "cfg": f'{{"content_ref": "REF", "mime_type": "{mime}"}}',
            },
        )
    return ws, kb, doc


_HANDBOOK = b"""# Handbook

The introduction.

## Expenses

Claim within 30 days.

## Travel

Book through the portal.
"""


async def test_heading_chunks_land_with_a_filterable_headings_path(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    """The whole point of P3.1: chunk metadata stops being `{}`, so the filter
    machinery that has existed since 0021 finally has something to filter on."""
    ws, kb, doc = await _seed_with(admin_engine, strategy="heading", mime="text/markdown")
    store = InMemoryObjectStore()
    await store.put_bytes("REF", _HANDBOOK)

    plan = await PostgresKbStore(engine_role_engine).prepare_ingest(ws, doc)
    assert plan.chunk_strategy == "heading"
    result = await ServerIngestor(
        engine=engine_role_engine, registry=registry, object_store=store, models=FakeModels()
    ).ingest(plan)
    # One piece per heading-bounded section — three sections, and no preamble.
    assert result.chunk_count == 3

    async with admin_engine.connect() as conn:
        rows = (
            await conn.execute(
                text("SELECT metadata FROM kb_chunks WHERE kb_id = :kb ORDER BY ord"),
                {"kb": kb},
            )
        ).all()
    paths = [_as_json(row.metadata)["headings_path"] for row in rows]
    assert paths == [["Handbook"], ["Handbook", "Expenses"], ["Handbook", "Travel"]]

    # And it is `@>`-filterable, which is the claim that matters — a metadata
    # column nothing can query is a column nobody should have written.
    adapter = PgVectorAdapter(engine_role_engine)
    hits = await adapter.keyword_search(
        ws, kb, "portal", k=10, filters={"headings_path": ["Handbook", "Travel"]}
    )
    assert [hit.chunk.metadata["headings_path"] for hit in hits] == [["Handbook", "Travel"]]


async def test_whole_strategy_indexes_the_document_unsplit(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    ws, kb, doc = await _seed_with(admin_engine, strategy="whole", mime="text/markdown")
    store = InMemoryObjectStore()
    await store.put_bytes("REF", _HANDBOOK)

    plan = await PostgresKbStore(engine_role_engine).prepare_ingest(ws, doc)
    result = await ServerIngestor(
        engine=engine_role_engine, registry=registry, object_store=store, models=FakeModels()
    ).ingest(plan)
    assert result.chunk_count == 1

    async with admin_engine.connect() as conn:
        body = (
            await conn.execute(text("SELECT text FROM kb_chunks WHERE kb_id = :kb"), {"kb": kb})
        ).scalar_one()
    assert "Expenses" in body and "Travel" in body


async def test_an_untouched_knowledge_base_defaults_to_auto(
    engine_role_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    """BC1's half of migration 0070: the column defaults, so a KB created before
    this existed plans as `auto` rather than as an empty string."""
    ws, _kb, doc = await _seed(admin_engine)
    plan = await PostgresKbStore(engine_role_engine).prepare_ingest(ws, doc)
    assert plan.chunk_strategy == "auto"
