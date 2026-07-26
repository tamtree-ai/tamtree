"""P6.3 shared `VectorStoreAdapter` conformance suite (§17.5).

One behavioral suite every adapter must pass, run once per registered store via
the parametrized `harness` fixture. A new adapter (Chroma / OpenSearch at v1.1)
plugs in by subclassing `VectorStoreHarness` — supplying `make_adapter` and a
`make_tenant` that does whatever store-specific seeding the adapter's writes
require — and adding its name to the fixture's `params`.

The load-bearing property is tenant isolation (§7.1): tenant B armed with tenant
A's kb_id must retrieve nothing, through every search mode. Embeddings use a
width outside the HNSW set (exact-scan path); the HNSW-accelerated path is
proved separately in test_pgvector_adapter.py.
"""

import uuid
from abc import ABC, abstractmethod

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk.vectorstore import Chunk, VectorStoreAdapter
from tamtree_server.pgvector_adapter import PgVectorAdapter

# G11 moved this out of `packages/server` into its own distribution. The import
# path is the only line in this file that changed — no assertion did, which is
# the acceptance criterion for the extraction.
from tamtree_vectorstore_qdrant import QdrantAdapter


class VectorStoreHarness(ABC):
    """Per-store fixtures the shared suite needs: an adapter instance and a
    freshly-seeded tenant it may write to."""

    name: str

    @abstractmethod
    def make_adapter(self) -> VectorStoreAdapter: ...

    @abstractmethod
    async def make_tenant(self) -> tuple[str, str, str]:
        """Seed and return a (workspace_id, kb_id, document_id) the adapter can
        write to (satisfying any store-specific referential constraints)."""

    async def established_dim(self, workspace_id: str, kb_id: str) -> int | None:
        """The dim `ensure_collection` recorded, or None when the store keeps no
        separately-observable record (then that assertion is skipped)."""
        return None


async def _seed_pgvector_tenant(admin: AsyncEngine) -> tuple[str, str, str]:
    """Superuser seed (bypasses RLS): workspace + KB + document rows so
    kb_chunks foreign keys are satisfiable — mirrors test_pgvector_adapter.py."""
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
            {"id": kb, "ws": ws, "name": f"Conformance {kb[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO kb_documents (id, workspace_id, kb_id, source_kind, status)"
                " VALUES (:id, :ws, :kb, 'upload', 'ready')"
            ),
            {"id": doc, "ws": ws, "kb": kb},
        )
    return ws, kb, doc


class PgVectorHarness(VectorStoreHarness):
    name = "pgvector"

    def __init__(self, admin: AsyncEngine, engine_role: AsyncEngine) -> None:
        self._admin = admin
        self._adapter = PgVectorAdapter(engine_role)

    def make_adapter(self) -> VectorStoreAdapter:
        return self._adapter

    async def make_tenant(self) -> tuple[str, str, str]:
        return await _seed_pgvector_tenant(self._admin)

    async def established_dim(self, workspace_id: str, kb_id: str) -> int | None:
        async with self._admin.connect() as conn:
            return int(
                (
                    await conn.execute(
                        text("SELECT embed_dim FROM knowledge_bases WHERE id = :id"), {"id": kb_id}
                    )
                ).scalar_one()
            )


class QdrantHarness(VectorStoreHarness):
    name = "qdrant"

    def __init__(self, url: str) -> None:
        self._adapter = QdrantAdapter(url, None)

    def make_adapter(self) -> VectorStoreAdapter:
        return self._adapter

    async def make_tenant(self) -> tuple[str, str, str]:
        # No referential seeding: the per-(workspace, kb) collection namespace
        # IS the tenancy model, so fresh ids are a complete tenant.
        return str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())

    async def established_dim(self, workspace_id: str, kb_id: str) -> int | None:
        info = await self._adapter._client.get_collection(
            QdrantAdapter._collection(workspace_id, kb_id)
        )
        # Single unnamed vector → VectorParams; anything else would be a bug.
        size = getattr(info.config.params.vectors, "size", None)
        return None if size is None else int(size)


@pytest.fixture(params=["pgvector", "qdrant"])
def harness(
    request: pytest.FixtureRequest, admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> VectorStoreHarness:
    if request.param == "pgvector":
        return PgVectorHarness(admin_engine, engine_role_engine)
    if request.param == "qdrant":
        # Lazy lookup: a pgvector-only run (e.g. -k pgvector) never starts Qdrant.
        url: str = request.getfixturevalue("qdrant_container")
        return QdrantHarness(url)
    raise AssertionError(f"no harness for {request.param!r}")


def _chunk(doc: str, ordinal: int, txt: str, embedding: list[float]) -> Chunk:
    return Chunk(
        id=str(uuid.uuid4()),
        document_id=doc,
        ord=ordinal,
        text=txt,
        embedding=embedding,
        metadata={"ord": ordinal},
    )


# A dim-4 corpus (outside the HNSW set → exact scan): distinct one-hot vectors
# and disjoint keyword content so each mode has one unambiguous best hit.
_CAT = "the cat sat on the warm mat"
_DOG = "a dog barked loudly at the moon"
_REV = "quarterly revenue exceeded every forecast"


async def _seed_corpus(
    harness: VectorStoreHarness,
) -> tuple[VectorStoreAdapter, str, str, str, list[Chunk]]:
    adapter = harness.make_adapter()
    ws, kb, doc = await harness.make_tenant()
    await adapter.ensure_collection(ws, kb, 4)
    chunks = [
        _chunk(doc, 0, _CAT, [1.0, 0.0, 0.0, 0.0]),
        _chunk(doc, 1, _DOG, [0.0, 1.0, 0.0, 0.0]),
        _chunk(doc, 2, _REV, [0.0, 0.0, 1.0, 0.0]),
    ]
    await adapter.upsert(ws, kb, chunks)
    return adapter, ws, kb, doc, chunks


async def test_dense_keyword_hybrid_find_the_right_chunk(harness: VectorStoreHarness) -> None:
    adapter, ws, kb, _doc, chunks = await _seed_corpus(harness)

    dense = await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0], 3)
    assert dense and dense[0].chunk.id == chunks[0].id
    assert dense[0].score >= dense[-1].score  # sane descending order

    keyword = await adapter.keyword_search(ws, kb, "revenue forecast", 5)
    assert keyword and keyword[0].chunk.id == chunks[2].id

    hybrid = await adapter.hybrid_search(ws, kb, "cat", [1.0, 0.0, 0.0, 0.0], 3)
    assert hybrid and hybrid[0].chunk.id == chunks[0].id


async def test_ensure_collection_records_dim(harness: VectorStoreHarness) -> None:
    adapter = harness.make_adapter()
    ws, kb, _doc = await harness.make_tenant()
    await adapter.ensure_collection(ws, kb, 4)
    recorded = await harness.established_dim(ws, kb)
    if recorded is not None:
        assert recorded == 4


async def test_upsert_twice_updates_not_duplicates(harness: VectorStoreHarness) -> None:
    adapter = harness.make_adapter()
    ws, kb, doc = await harness.make_tenant()
    await adapter.ensure_collection(ws, kb, 4)
    chunk = _chunk(doc, 0, "original text", [1.0, 0.0, 0.0, 0.0])
    await adapter.upsert(ws, kb, [chunk])
    # Same id, new content — an update, not a second row.
    updated = chunk.model_copy(update={"text": "revised text"})
    await adapter.upsert(ws, kb, [updated])
    results = await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0], 10)
    assert len(results) == 1
    assert results[0].chunk.text == "revised text"


async def test_delete_by_document_id(harness: VectorStoreHarness) -> None:
    adapter, ws, kb, doc, _chunks = await _seed_corpus(harness)
    await adapter.delete(ws, kb, document_id=doc)
    assert await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0], 5) == []


async def test_delete_by_chunk_ids(harness: VectorStoreHarness) -> None:
    adapter, ws, kb, _doc, chunks = await _seed_corpus(harness)
    await adapter.delete(ws, kb, chunk_ids=[chunks[0].id])
    remaining = await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0], 5)
    assert all(r.chunk.id != chunks[0].id for r in remaining)
    assert len(remaining) == 2


async def test_tenant_leakage_impossible(harness: VectorStoreHarness) -> None:
    adapter, ws_a, kb_a, _doc, _chunks = await _seed_corpus(harness)
    ws_b, _kb_b, _doc_b = await harness.make_tenant()
    # Tenant A retrieves its own chunk.
    assert await adapter.dense_search(ws_a, kb_a, [1.0, 0.0, 0.0, 0.0], 5)
    # Tenant B, armed with A's kb_id, gets nothing through any mode.
    assert await adapter.dense_search(ws_b, kb_a, [1.0, 0.0, 0.0, 0.0], 5) == []
    assert await adapter.keyword_search(ws_b, kb_a, "cat revenue", 5) == []
    assert await adapter.hybrid_search(ws_b, kb_a, "cat", [1.0, 0.0, 0.0, 0.0], 5) == []


async def test_empty_kb_returns_empty(harness: VectorStoreHarness) -> None:
    adapter = harness.make_adapter()
    ws, kb, _doc = await harness.make_tenant()
    await adapter.ensure_collection(ws, kb, 4)
    assert await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0], 5) == []
    assert await adapter.keyword_search(ws, kb, "anything", 5) == []
    assert await adapter.hybrid_search(ws, kb, "anything", [1.0, 0.0, 0.0, 0.0], 5) == []


async def test_hybrid_respects_k(harness: VectorStoreHarness) -> None:
    adapter, ws, kb, _doc, _chunks = await _seed_corpus(harness)
    fused = await adapter.hybrid_search(ws, kb, "cat dog revenue", [1.0, 0.0, 0.0, 0.0], 2)
    assert len(fused) <= 2


async def _seed_labeled_corpus(
    harness: VectorStoreHarness,
) -> tuple[VectorStoreAdapter, str, str]:
    """Four chunks sharing the keyword `annual` (so keyword matches all four),
    split across a `lang` metadata tag — two `en`, two `fr`. Each has a distinct
    one-hot embedding so dense has a defined order."""
    adapter = harness.make_adapter()
    ws, kb, doc = await harness.make_tenant()
    await adapter.ensure_collection(ws, kb, 4)
    labels = [
        ("en", "annual report summary", [1.0, 0.0, 0.0, 0.0]),
        ("en", "annual budget outline", [0.0, 1.0, 0.0, 0.0]),
        ("fr", "annual rapport global", [0.0, 0.0, 1.0, 0.0]),
        ("fr", "annual document final", [0.0, 0.0, 0.0, 1.0]),
    ]
    chunks = [
        Chunk(
            id=str(uuid.uuid4()),
            document_id=doc,
            ord=i,
            text=txt,
            embedding=emb,
            metadata={"lang": lang},
        )
        for i, (lang, txt, emb) in enumerate(labels)
    ]
    await adapter.upsert(ws, kb, chunks)
    return adapter, ws, kb


async def test_metadata_filter_narrows_every_mode(harness: VectorStoreHarness) -> None:
    """A `{lang: en}` filter restricts dense, keyword, and hybrid to en chunks —
    even when the nearest vector / a matching keyword is on an fr chunk."""
    adapter, ws, kb = await _seed_labeled_corpus(harness)
    en = {"lang": "en"}

    # Dense query points straight at an fr chunk; the filter still returns en only.
    dense = await adapter.dense_search(ws, kb, [0.0, 0.0, 1.0, 0.0], 5, en)
    assert dense and all(s.chunk.metadata.get("lang") == "en" for s in dense)

    keyword = await adapter.keyword_search(ws, kb, "annual", 5, en)
    assert len(keyword) == 2 and all(s.chunk.metadata.get("lang") == "en" for s in keyword)

    hybrid = await adapter.hybrid_search(ws, kb, "annual", [0.0, 0.0, 1.0, 0.0], 5, en)
    assert hybrid and all(s.chunk.metadata.get("lang") == "en" for s in hybrid)

    # Sanity: without the filter, fr chunks are reachable (the filter is doing work).
    unfiltered = await adapter.keyword_search(ws, kb, "annual", 5)
    assert any(s.chunk.metadata.get("lang") == "fr" for s in unfiltered)
