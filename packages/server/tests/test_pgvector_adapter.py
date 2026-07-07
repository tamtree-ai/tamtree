"""P6.2 pgvector adapter: dense cosine, tsvector keyword, RRF-in-SQL hybrid,
delete, ensure_collection, and — the load-bearing property (§7.1) — tenant
leakage is impossible: workspace B can never retrieve workspace A's chunks,
even given A's kb_id, because FORCE RLS on kb_chunks denies the rows."""

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk.vectorstore import Chunk
from tamtree_server.pgvector_adapter import PgVectorAdapter


async def _seed_kb_and_doc(admin: AsyncEngine, name: str) -> tuple[str, str, str]:
    """Superuser seed (bypasses RLS): a workspace + KB + document to satisfy
    kb_chunks foreign keys. Returns (workspace_id, kb_id, document_id)."""
    ws, kb, doc = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    async with admin.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :s, :s)"),
            {"id": ws, "s": f"ws-{ws[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO knowledge_bases (id, workspace_id, name, embed_profile)"
                " VALUES (:id, :ws, :name, 'fake')"
            ),
            {"id": kb, "ws": ws, "name": name},
        )
        await conn.execute(
            text(
                "INSERT INTO kb_documents (id, workspace_id, kb_id, source_kind, status)"
                " VALUES (:id, :ws, :kb, 'upload', 'ready')"
            ),
            {"id": doc, "ws": ws, "kb": kb},
        )
    return ws, kb, doc


def _chunk(doc: str, ordinal: int, txt: str, embedding: list[float]) -> Chunk:
    return Chunk(
        id=str(uuid.uuid4()),
        document_id=doc,
        ord=ordinal,
        text=txt,
        embedding=embedding,
        metadata={"ord": ordinal},
    )


@pytest.fixture
async def adapter(engine_role_engine: AsyncEngine) -> AsyncIterator[PgVectorAdapter]:
    yield PgVectorAdapter(engine_role_engine)


async def test_upsert_dense_keyword_hybrid(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Dense KB")
    await adapter.ensure_collection(ws, kb, dim=4)
    chunks = [
        _chunk(doc, 0, "the cat sat on the warm mat", [1.0, 0.0, 0.0, 0.0]),
        _chunk(doc, 1, "a dog barked at the moon", [0.0, 1.0, 0.0, 0.0]),
        _chunk(doc, 2, "quarterly revenue exceeded forecasts", [0.0, 0.0, 1.0, 0.0]),
    ]
    await adapter.upsert(ws, kb, chunks)

    # ensure_collection recorded the dimension on the KB row.
    async with admin_engine.connect() as conn:
        dim = (
            await conn.execute(
                text("SELECT embed_dim FROM knowledge_bases WHERE id = :id"), {"id": kb}
            )
        ).scalar_one()
    assert dim == 4

    dense = await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0], k=2)
    assert dense[0].chunk.text == "the cat sat on the warm mat"
    assert dense[0].score > dense[1].score

    keyword = await adapter.keyword_search(ws, kb, "revenue forecast", k=5)
    assert [s.chunk.ord for s in keyword] == [2]

    hybrid = await adapter.hybrid_search(ws, kb, "cat", [1.0, 0.0, 0.0, 0.0], k=3)
    assert hybrid[0].chunk.ord == 0  # dense + keyword agree on the cat chunk
    assert len(hybrid) >= 1


async def test_delete_by_document(adapter: PgVectorAdapter, admin_engine: AsyncEngine) -> None:
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Delete KB")
    await adapter.upsert(ws, kb, [_chunk(doc, 0, "temporary content", [1.0, 0.0])])
    assert len(await adapter.dense_search(ws, kb, [1.0, 0.0], k=5)) == 1
    await adapter.delete(ws, kb, document_id=doc)
    assert await adapter.dense_search(ws, kb, [1.0, 0.0], k=5) == []


async def test_tenant_leakage_impossible(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    ws_a, kb_a, doc_a = await _seed_kb_and_doc(admin_engine, "Alice KB")
    ws_b, _, _ = await _seed_kb_and_doc(admin_engine, "Bob KB")
    await adapter.upsert(
        ws_a, kb_a, [_chunk(doc_a, 0, "alice confidential secret", [1.0, 0.0, 0.0, 0.0])]
    )
    # Alice retrieves her own chunk.
    assert len(await adapter.dense_search(ws_a, kb_a, [1.0, 0.0, 0.0, 0.0], k=5)) == 1
    # Bob, even armed with Alice's kb_id, gets nothing — RLS denies the rows.
    assert await adapter.dense_search(ws_b, kb_a, [1.0, 0.0, 0.0, 0.0], k=5) == []
    assert await adapter.keyword_search(ws_b, kb_a, "confidential secret", k=5) == []
    assert await adapter.hybrid_search(ws_b, kb_a, "secret", [1.0, 0.0, 0.0, 0.0], k=5) == []
