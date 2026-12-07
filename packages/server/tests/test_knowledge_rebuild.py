"""Rebuilds (knowledge indexing 2.3) and clean deletes (2.4): build a new
index generation while the current one answers, swap when every document is
in, retire the old collection, and remember a drop the store refused.

Documents are written through the workflow index path, which lands in
whatever generation `write_generation` says, so a rebuild's re-reads are
those writes repeated. The ingest workflow and its dispatch are Temporal's
and covered by the engine's own tests.
"""

from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk.indexing import IndexItem
from tamtree_server.knowledge_generations import index_key
from tamtree_server.knowledge_indexing import KnowledgeIndexService
from tamtree_server.knowledge_rebuild import (
    NOT_SEARCHABLE,
    RebuildCoordinator,
    RebuildError,
    begin_rebuild,
    cancel_rebuild,
    needs_rebuild,
    rebuild_progress,
    swap_generation,
)
from tamtree_server.knowledge_retrieval import KnowledgeRetrievalService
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


@pytest.fixture
def coordinator(engine_role_engine: AsyncEngine, registry: PluginRegistry) -> RebuildCoordinator:
    return RebuildCoordinator(engine=engine_role_engine, registry=registry)


async def _begin(admin: AsyncEngine, kb: str) -> None:
    async with admin.begin() as conn:
        await begin_rebuild(conn, kb)


async def _kb(admin: AsyncEngine, kb: str) -> Any:
    async with admin.connect() as conn:
        return (
            await conn.execute(
                text(
                    "SELECT active_generation, embed_model, embed_profile FROM knowledge_bases"
                    " WHERE id = :kb"
                ),
                {"kb": kb},
            )
        ).one()


async def _statuses(admin: AsyncEngine, kb: str) -> dict[str, str]:
    async with admin.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT source_config->>'doc_key' AS key, status FROM kb_documents"
                    " WHERE kb_id = :kb"
                ),
                {"kb": kb},
            )
        ).all()
    return {str(row.key): str(row.status) for row in rows}


def _held(ws: str, key: str) -> list[str]:
    return sorted(chunk.text for chunk in current_memory_store().chunks(ws, key))


async def test_a_rebuild_builds_beside_the_index_then_swaps_and_drops_the_old_one(
    admin_engine: AsyncEngine,
    engine_role_engine: AsyncEngine,
    service: KnowledgeIndexService,
    registry: PluginRegistry,
    coordinator: RebuildCoordinator,
) -> None:
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(
        ws,
        kb,
        [IndexItem(text="banana bread", doc_key="a"), IndexItem(text="apple pie", doc_key="b")],
    )
    await _begin(admin_engine, kb)
    retrieval = KnowledgeRetrievalService(
        engine=engine_role_engine, registry=registry, models=FakeModels()
    )

    # The re-reads land in generation 1; search still answers from 0.
    await service.upsert(ws, kb, [IndexItem(text="banana bread, again", doc_key="a")])
    assert _held(ws, index_key(kb, 1)) == ["banana bread, again"]
    found = await retrieval.search(ws, kb, "banana", mode="keyword")
    assert [chunk.text for chunk in found.chunks] == ["banana bread"]
    async with admin_engine.connect() as conn:
        progress = await rebuild_progress(conn, kb)
    assert progress is not None
    # "b" was written by a workflow, which nothing can read again: until its
    # workflow writes it again it counts as one the rebuild cannot reach.
    assert (progress.total, progress.done, progress.pending + progress.failed) == (2, 1, 1)

    # Not every document is in: nothing swaps.
    assert await coordinator.advance(ws, kb) == []
    assert (await _kb(admin_engine, kb)).active_generation == 0

    await service.upsert(ws, kb, [IndexItem(text="apple pie, again", doc_key="b")])
    assert await coordinator.advance(ws, kb) == []

    assert (await _kb(admin_engine, kb)).active_generation == 1
    found = await retrieval.search(ws, kb, "banana", mode="keyword")
    assert [chunk.text for chunk in found.chunks] == ["banana bread, again"]
    # The old generation's collection is gone, and so is its row.
    assert await current_memory_store().describe(ws, kb) is None
    async with admin_engine.connect() as conn:
        states = (
            await conn.execute(
                text("SELECT generation, state FROM kb_index_generations WHERE kb_id = :kb"),
                {"kb": kb},
            )
        ).all()
    assert [(row.generation, row.state) for row in states] == [(1, "active")]


async def test_saved_settings_await_a_rebuild_and_the_index_keeps_its_own(
    admin_engine: AsyncEngine, service: KnowledgeIndexService, coordinator: RebuildCoordinator
) -> None:
    """A populated KB whose profile changed keeps serving the vectors it has,
    made with the profile they were made with, until a rebuild swaps."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="banana bread", doc_key="a")])
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE knowledge_bases SET embed_profile = 'newer' WHERE id = :kb"), {"kb": kb}
        )
        assert await needs_rebuild(conn, kb)

    await _begin(admin_engine, kb)
    async with admin_engine.connect() as conn:
        progress = await rebuild_progress(conn, kb)
    assert progress is not None and progress.embed_profile == "newer"
    await service.upsert(ws, kb, [IndexItem(text="banana bread", doc_key="a")])
    await coordinator.advance(ws, kb)

    async with admin_engine.connect() as conn:
        assert not await needs_rebuild(conn, kb)


async def test_swapping_with_documents_missing_marks_them_not_searchable(
    admin_engine: AsyncEngine, service: KnowledgeIndexService, coordinator: RebuildCoordinator
) -> None:
    """A document a workflow wrote cannot be read again; if its workflow does
    not run during the rebuild, the rebuild cannot finish by itself. Swapping
    anyway says what it left out rather than calling it a failure."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(
        ws, kb, [IndexItem(text="kept", doc_key="kept"), IndexItem(text="stale", doc_key="stale")]
    )
    await _begin(admin_engine, kb)
    await service.upsert(ws, kb, [IndexItem(text="kept", doc_key="kept")])
    await coordinator.advance(ws, kb)
    assert (await _kb(admin_engine, kb)).active_generation == 0  # "stale" holds it

    async with admin_engine.begin() as conn:
        assert await swap_generation(conn, kb, allow_missing=True)
    await coordinator.retire(ws, kb)

    assert (await _kb(admin_engine, kb)).active_generation == 1
    assert await _statuses(admin_engine, kb) == {"kept": "ready", "stale": NOT_SEARCHABLE}


async def test_cancel_keeps_the_index_and_reads_new_documents_back_into_it(
    admin_engine: AsyncEngine, service: KnowledgeIndexService, coordinator: RebuildCoordinator
) -> None:
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="old", doc_key="old")])
    await _begin(admin_engine, kb)
    await service.upsert(ws, kb, [IndexItem(text="old, rebuilt", doc_key="old")])
    await service.upsert(ws, kb, [IndexItem(text="added mid-rebuild", doc_key="new")])

    async with admin_engine.begin() as conn:
        building, again = await cancel_rebuild(conn, kb)
    await coordinator.drop(
        ws,
        connection_id=building.connection_id,
        vector_store="memory",
        key=building.key,
        kb_id=kb,
        reason="cancelled",
    )

    assert await current_memory_store().describe(ws, index_key(kb, 1)) is None
    assert _held(ws, kb) == ["old"]
    assert len(again) == 1
    statuses = await _statuses(admin_engine, kb)
    assert statuses["new"] == "pending"  # queued back into the current generation
    async with admin_engine.connect() as conn:
        assert await rebuild_progress(conn, kb) is None
        with pytest.raises(RebuildError):
            await cancel_rebuild(conn, kb)


async def test_an_ingest_that_finished_into_the_old_index_is_read_again(
    admin_engine: AsyncEngine, service: KnowledgeIndexService, coordinator: RebuildCoordinator
) -> None:
    """The catch-up: an ingest that began just before the rebuild wrote the
    newest version into the generation about to be retired."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="v1", doc_key="a")])
    await _begin(admin_engine, kb)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE kb_documents SET ingest_progress = jsonb_build_object("
                "'finished_at', now()) WHERE kb_id = :kb"
            ),
            {"kb": kb},
        )

    again = await coordinator.advance(ws, kb)

    assert len(again) == 1
    assert (await _statuses(admin_engine, kb))["a"] == "pending"
    assert (await _kb(admin_engine, kb)).active_generation == 0


async def test_a_drop_the_store_refuses_is_remembered_and_retried(
    admin_engine: AsyncEngine,
    service: KnowledgeIndexService,
    coordinator: RebuildCoordinator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_testkit.vectorstore import InMemoryVectorStore

    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="held", doc_key="a")])
    async with admin_engine.connect() as conn:
        connection = (
            await conn.execute(
                text("SELECT vector_store_connection_id FROM knowledge_bases WHERE id = :kb"),
                {"kb": kb},
            )
        ).scalar()

    async def refuse(self: Any, workspace_id: str, key: str) -> None:
        raise ConnectionError("store down")

    with monkeypatch.context() as patch:
        patch.setattr(InMemoryVectorStore, "drop", refuse)
        dropped = await coordinator.drop(
            ws,
            connection_id=str(connection),
            vector_store="memory",
            key=kb,
            kb_id=kb,
            reason="kb_deleted",
        )
    assert not dropped
    async with admin_engine.connect() as conn:
        (tombstone,) = (
            await conn.execute(
                text(
                    "SELECT index_key, reason, last_error FROM kb_store_tombstones"
                    " WHERE workspace_id = :ws"
                ),
                {"ws": ws},
            )
        ).all()
    assert (tombstone.index_key, tombstone.reason, tombstone.last_error) == (
        kb,
        "kb_deleted",
        "ConnectionError",
    )

    assert await coordinator.retry_tombstones(ws) == 1
    assert await current_memory_store().describe(ws, kb) is None
    async with admin_engine.connect() as conn:
        left = (
            await conn.execute(
                text("SELECT count(*) FROM kb_store_tombstones WHERE workspace_id = :ws"),
                {"ws": ws},
            )
        ).scalar()
    assert left == 0
