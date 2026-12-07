"""Index generations (knowledge indexing 2.1, 2.2): a knowledge base's index
is versioned, every adapter call is addressed by its generation's index key,
writes land where a rebuild would want them, deletes reach every generation,
and search reads the active one with the model that made it.

Over the in-memory store and the NOBYPASSRLS engine role, like the rest of the
indexing suites. A rebuild is staged by inserting its `building` row directly:
the flow that creates one is 2.3.
"""

import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk.indexing import IndexItem
from tamtree_server.knowledge_api import _delete_from_store
from tamtree_server.knowledge_generations import index_key, reset_generations
from tamtree_server.knowledge_indexing import EmbeddingDriftError, KnowledgeIndexService
from tamtree_server.knowledge_retrieval import KnowledgeRetrievalService
from tamtree_server.privacy_api import _erase_kb_documents
from tamtree_testkit.vectorstore import current_memory_store, install_memory_store

from .test_knowledge_indexing import FakeModels, _seed_kb


@pytest.fixture
def registry(engine_role_engine: AsyncEngine) -> PluginRegistry:
    reg = PluginRegistry()
    reg.discover()
    install_memory_store(reg)
    return reg


@pytest.fixture
def service(engine_role_engine: AsyncEngine, registry: PluginRegistry) -> KnowledgeIndexService:
    return KnowledgeIndexService(engine=engine_role_engine, registry=registry, models=FakeModels())


async def _generations(admin: AsyncEngine, kb: str) -> list[Any]:
    async with admin.connect() as conn:
        return list(
            (
                await conn.execute(
                    text(
                        "SELECT id, generation, state, connection_id, embed_profile,"
                        " embed_model, dim, metric FROM kb_index_generations"
                        " WHERE kb_id = :kb ORDER BY generation"
                    ),
                    {"kb": kb},
                )
            ).all()
        )


async def _document(admin: AsyncEngine, kb: str, doc_key: str) -> Any:
    async with admin.connect() as conn:
        return (
            await conn.execute(
                text(
                    "SELECT id, generation_id FROM kb_documents"
                    " WHERE kb_id = :kb AND source_config->>'doc_key' = :key"
                ),
                {"kb": kb, "key": doc_key},
            )
        ).one()


async def _stage_rebuild(admin: AsyncEngine, ws: str, kb: str, *, model: str = "") -> str:
    """What 2.3's Save & rebuild will do: a `building` generation 1 beside
    the active one, in the same connection."""
    async with admin.begin() as conn:
        return str(
            (
                await conn.execute(
                    text(
                        "INSERT INTO kb_index_generations (workspace_id, kb_id, generation,"
                        " connection_id, embed_profile, embed_model, dim, metric, state)"
                        " SELECT workspace_id, id, 1, vector_store_connection_id,"
                        " embed_profile, :model, 0, distance_metric, 'building'"
                        " FROM knowledge_bases WHERE id = :kb RETURNING id"
                    ),
                    {"kb": kb, "model": model},
                )
            ).scalar_one()
        )


def _held(ws: str, key: str) -> list[str]:
    return [chunk.text for chunk in current_memory_store().chunks(ws, key)]


def test_generation_zero_keeps_the_kbs_own_name() -> None:
    kb = str(uuid.uuid4())
    assert index_key(kb, 0) == kb
    assert index_key(kb, 3) == f"{kb}-g3"


async def test_the_first_write_records_generation_zero_and_who_holds_the_document(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """A KB seeded without a row (as the previous release creates them) has
    an implicit generation 0; its first write makes it a row, with the model
    and width that write established, and the document points at it."""
    ws, kb = await _seed_kb(admin_engine)
    assert await _generations(admin_engine, kb) == []

    await service.upsert(ws, kb, [IndexItem(text="Leave is 25 days.", doc_key="leave")])

    (generation,) = await _generations(admin_engine, kb)
    assert (generation.generation, generation.state) == (0, "active")
    assert generation.embed_model == "fake/fakemodel"
    assert generation.dim > 0
    assert (await _document(admin_engine, kb, "leave")).generation_id == generation.id
    assert _held(ws, kb) == ["Leave is 25 days."]


async def test_during_a_rebuild_writes_go_to_the_building_generation(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """The active generation keeps answering with what it had; a document
    added now lands in the one being built, which records its own model and
    leaves the KB row (the active generation's record) alone."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="Old leave policy.", doc_key="leave")])
    building = await _stage_rebuild(admin_engine, ws, kb)

    await service.upsert(ws, kb, [IndexItem(text="New expenses policy.", doc_key="expenses")])

    assert _held(ws, kb) == ["Old leave policy."]
    assert _held(ws, index_key(kb, 1)) == ["New expenses policy."]
    assert str((await _document(admin_engine, kb, "expenses")).generation_id) == building
    rows = {row.generation: row for row in await _generations(admin_engine, kb)}
    assert rows[1].embed_model == "fake/fakemodel"
    assert rows[1].dim == rows[0].dim


async def test_the_building_generation_guards_with_its_own_model(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="First.", doc_key="a")])
    await _stage_rebuild(admin_engine, ws, kb, model="other/model")

    with pytest.raises(EmbeddingDriftError):
        await service.upsert(ws, kb, [IndexItem(text="Second.", doc_key="b")])


async def test_a_delete_reaches_every_generation(
    admin_engine: AsyncEngine, service: KnowledgeIndexService, registry: PluginRegistry
) -> None:
    """A document in both the active and the building generation: deleting
    it from one would bring it back at the swap."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="In both.", doc_key="both")])
    await _stage_rebuild(admin_engine, ws, kb)
    await service.upsert(ws, kb, [IndexItem(text="In both, rebuilt.", doc_key="both")])
    doc = str((await _document(admin_engine, kb, "both")).id)
    assert _held(ws, kb) and _held(ws, index_key(kb, 1))

    async with admin_engine.begin() as conn:
        await _delete_from_store(
            SimpleNamespace(registry=registry),  # type: ignore[arg-type]
            conn,
            ws,
            kb,
            document_ids=[doc],
        )

    assert _held(ws, kb) == []
    assert _held(ws, index_key(kb, 1)) == []


async def test_a_privacy_erase_reaches_every_generation(
    admin_engine: AsyncEngine, service: KnowledgeIndexService, registry: PluginRegistry
) -> None:
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="Personal data.", doc_key="subject")])
    await _stage_rebuild(admin_engine, ws, kb)
    await service.upsert(ws, kb, [IndexItem(text="Personal data, rebuilt.", doc_key="subject")])
    doc = str((await _document(admin_engine, kb, "subject")).id)

    deps = SimpleNamespace(registry=registry, object_store=None)
    async with admin_engine.begin() as conn:
        deleted, pending = await _erase_kb_documents(deps, conn, ws, [doc])  # type: ignore[arg-type]

    assert (deleted, pending) == (1, [])
    assert _held(ws, kb) == []
    assert _held(ws, index_key(kb, 1)) == []


async def test_a_whole_kb_purge_drops_every_generation_and_reset_starts_one_empty(
    admin_engine: AsyncEngine, service: KnowledgeIndexService, registry: PluginRegistry
) -> None:
    """What a re-index does until 2.3 makes it build and swap: every
    collection dropped (so the next write may build it at a new width), one
    empty active generation on the KB's current settings, no document held."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="Kept until purged.", doc_key="a")])
    await _stage_rebuild(admin_engine, ws, kb)

    async with admin_engine.begin() as conn:
        await _delete_from_store(SimpleNamespace(registry=registry), conn, ws, kb)  # type: ignore[arg-type]
        await reset_generations(conn, kb)

    store = current_memory_store()
    assert await store.describe(ws, kb) is None
    assert await store.describe(ws, index_key(kb, 1)) is None
    (generation,) = await _generations(admin_engine, kb)
    assert (generation.generation, generation.state, generation.dim) == (0, "active", 0)
    assert generation.embed_model == ""
    assert (await _document(admin_engine, kb, "a")).generation_id is None


async def test_search_reads_the_active_generation(
    admin_engine: AsyncEngine,
    engine_role_engine: AsyncEngine,
    service: KnowledgeIndexService,
    registry: PluginRegistry,
) -> None:
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="banana bread recipe", doc_key="old")])
    await _stage_rebuild(admin_engine, ws, kb)
    await service.upsert(ws, kb, [IndexItem(text="banana split recipe", doc_key="new")])
    retrieval = KnowledgeRetrievalService(
        engine=engine_role_engine, registry=registry, models=FakeModels()
    )

    before = await retrieval.search(ws, kb, "banana", mode="keyword")
    assert [chunk.text for chunk in before.chunks] == ["banana bread recipe"]

    # The swap (2.3): generation 1 becomes the one search reads.
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE kb_index_generations SET state = 'retiring'"
                " WHERE kb_id = :kb AND generation = 0"
            ),
            {"kb": kb},
        )
        await conn.execute(
            text(
                "UPDATE kb_index_generations SET state = 'active'"
                " WHERE kb_id = :kb AND generation = 1"
            ),
            {"kb": kb},
        )
        await conn.execute(
            text("UPDATE knowledge_bases SET active_generation = 1 WHERE id = :kb"), {"kb": kb}
        )

    after = await retrieval.search(ws, kb, "banana", mode="keyword")
    assert [chunk.text for chunk in after.chunks] == ["banana split recipe"]


async def test_search_refuses_a_question_embedded_by_another_model(
    admin_engine: AsyncEngine,
    engine_role_engine: AsyncEngine,
    service: KnowledgeIndexService,
    registry: PluginRegistry,
) -> None:
    """The KB's vectors came from one model and its profile now resolves to
    another (the workspace default changed, say). Comparing the two returns
    noise without an error, so search says so instead."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="banana bread recipe", doc_key="a")])
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE knowledge_bases SET embed_model = 'openai/old-model' WHERE id = :kb"),
            {"kb": kb},
        )
    retrieval = KnowledgeRetrievalService(
        engine=engine_role_engine, registry=registry, models=FakeModels()
    )

    with pytest.raises(EmbeddingDriftError, match="indexed with openai/old-model"):
        await retrieval.search(ws, kb, "banana", mode="dense")
    # Keyword search embeds nothing, so it still answers.
    assert (await retrieval.search(ws, kb, "banana", mode="keyword")).chunks


async def test_a_collection_built_before_metrics_were_honoured_records_its_real_metric(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """A KB that chose `dot` while its store built every collection for
    cosine (before 2.17.0) keeps working; its generation says what the
    collection really is rather than refusing every write over it."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="First.", doc_key="a")])
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE kb_index_generations SET metric = 'dot' WHERE kb_id = :kb"), {"kb": kb}
        )

    await service.upsert(ws, kb, [IndexItem(text="Second.", doc_key="b")])

    (generation,) = await _generations(admin_engine, kb)
    assert generation.metric == "cosine"
    assert sorted(_held(ws, kb)) == ["First.", "Second."]
