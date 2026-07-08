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
from tamtree_server.pgvector_adapter import (
    _HNSW_DIMS,
    PgVectorAdapter,
    _dense_sql,
    _vector_literal,
)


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


# -- P6.3 HNSW ANN indexing ---------------------------------------------------

_DIM8 = 8


def _basis8(pos: int) -> list[float]:
    """A dim-8 one-hot unit vector at `pos` (0-7)."""
    return [1.0 if i == pos else 0.0 for i in range(_DIM8)]


async def _seed_dim8_corpus(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine, count: int = 30
) -> tuple[str, str, str]:
    """A dim-8 corpus (a supported HNSW width) with one unambiguous nearest
    neighbour: chunk 0 is e0; every other chunk is orthogonal to it."""
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "HNSW KB")
    await adapter.ensure_collection(ws, kb, dim=_DIM8)
    chunks = [_chunk(doc, 0, "target chunk zero", _basis8(0))]
    chunks += [_chunk(doc, i, f"filler {i}", _basis8((i % 7) + 1)) for i in range(1, count)]
    await adapter.upsert(ws, kb, chunks)
    return ws, kb, chunks[0].id


async def _dense_ids(
    engine: AsyncEngine, ws: str, kb: str, embedding: list[float], k: int, *, path: str
) -> list[str]:
    """Run the adapter's dense SQL forcing either the HNSW index or the exact
    seqscan, so the two paths can be compared on identical SQL."""
    async with engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": ws})
        if path == "hnsw":
            # Leave only the ordered HNSW index able to satisfy ORDER BY ... LIMIT
            # (no seqscan/bitmap paths, no sort-based plan) — otherwise a tiny
            # table is cheaper to scan + sort than to walk the ANN graph.
            await conn.execute(text("SET LOCAL enable_seqscan = off"))
            await conn.execute(text("SET LOCAL enable_bitmapscan = off"))
            await conn.execute(text("SET LOCAL enable_sort = off"))
        else:  # exact
            await conn.execute(text("SET LOCAL enable_indexscan = off"))
            await conn.execute(text("SET LOCAL enable_bitmapscan = off"))
        rows = (
            await conn.execute(
                text(_dense_sql(len(embedding))),
                {"q": _vector_literal(embedding), "kb": kb, "ws": ws, "k": k},
            )
        ).all()
    return [str(row.id) for row in rows]


async def test_supported_dim_uses_hnsw_index(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    assert _DIM8 in _HNSW_DIMS
    ws, kb, _target = await _seed_dim8_corpus(adapter, admin_engine)
    # With seqscan disabled the planner must reach for the dim-8 partial HNSW
    # index — which it can only do because the dense SQL's ORDER BY expression
    # and predicate match the index exactly.
    async with engine_role_engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": ws})
        await conn.execute(text("SET LOCAL enable_seqscan = off"))
        await conn.execute(text("SET LOCAL enable_bitmapscan = off"))
        await conn.execute(text("SET LOCAL enable_sort = off"))
        plan = (
            await conn.execute(
                text("EXPLAIN " + _dense_sql(_DIM8)),
                {"q": _vector_literal(_basis8(0)), "kb": kb, "ws": ws, "k": 5},
            )
        ).all()
    plan_text = "\n".join(str(row[0]) for row in plan)
    assert "kb_chunks_hnsw_d8" in plan_text, plan_text


async def test_hnsw_and_exact_agree_on_top1(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws, kb, target = await _seed_dim8_corpus(adapter, admin_engine)
    query = _basis8(0)
    hnsw = await _dense_ids(engine_role_engine, ws, kb, query, 5, path="hnsw")
    exact = await _dense_ids(engine_role_engine, ws, kb, query, 5, path="exact")
    assert hnsw and exact
    assert hnsw[0] == exact[0] == target  # ANN path returns the true nearest


async def test_unsupported_dim_falls_back_to_exact_scan(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    # Dim 5 has no HNSW index; the adapter keeps the exact-scan SQL and returns
    # correct results.
    assert 5 not in _HNSW_DIMS
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Exact KB")
    await adapter.ensure_collection(ws, kb, dim=5)
    await adapter.upsert(
        ws,
        kb,
        [
            _chunk(doc, 0, "nearest", [1.0, 0.0, 0.0, 0.0, 0.0]),
            _chunk(doc, 1, "farther", [0.0, 1.0, 0.0, 0.0, 0.0]),
        ],
    )
    results = await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0, 0.0], k=2)
    assert results[0].chunk.text == "nearest"
