"""P10.1 (D-K13) GraphRAG-lite storage — what the graph tables end up holding.

Driven through `KnowledgeIndexService` rather than through `GraphWriter`
directly, because the claim worth pinning is that the graph hangs off the shared
write tail (P9.1): if it did not, a knowledge base could end up with entities for
its uploads and none for its pipeline-written documents, which reads as a
retrieval bug long before anyone suspects the writer.

Against real Postgres and the NOBYPASSRLS `tamtree_engine` role for the reason
`test_knowledge_indexing.py` gives: every property here is database-shaped —
canonical dedupe under a real unique index, cascade, GC, tenant isolation.
Extraction *parsing* is `packages/ai/tests/test_graph_extract.py`'s and is not
duplicated; the `fake` profile makes what comes back deterministic (first word of
each passage, consecutive passages related).
"""

import uuid
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk.indexing import IndexItem
from tamtree_server.knowledge_indexing import KnowledgeIndexService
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


class FakeModels:
    """Resolves everything to the fake profile — including the graph profile, so
    extraction takes `graph_extract`'s deterministic offline path (§13)."""

    def __init__(self, *, missing: str = "") -> None:
        #: One profile name that resolves to nothing, so a test can lose the
        #: *graph* profile while the embedding profile still resolves — which is
        #: the only shape in which this failure reaches the graph step at all.
        self._missing = missing

    async def resolve_profile(
        self, workspace_id: str, name: str | None = None
    ) -> dict[str, Any] | None:
        return None if self._missing and name == self._missing else _FAKE_PROFILE

    async def resolve_builtin(self, workspace_id: str, builtin: str) -> dict[str, Any] | None:
        return await self.resolve_profile(workspace_id, None)

    async def resolve_route(
        self, workspace_id: str, *, tier: str | None = None, profile_name: str | None = None
    ) -> list[dict[str, Any]]:
        return [_FAKE_PROFILE]

    async def test_connection(self, workspace_id: str, profile_id: str) -> dict[str, Any]:
        return {"ok": True, "message": "connected", "latency_ms": 0}

    async def resolve_pricing(self, provider: str, model: str) -> dict[str, Any] | None:
        return {"input_per_1k": Decimal("0.001"), "output_per_1k": Decimal("0.002")}


@pytest.fixture
def registry(engine_role_engine: AsyncEngine) -> PluginRegistry:
    configure_pgvector(engine=engine_role_engine)
    reg = PluginRegistry()
    reg.discover()
    return reg


@pytest.fixture
def service(engine_role_engine: AsyncEngine, registry: PluginRegistry) -> KnowledgeIndexService:
    return KnowledgeIndexService(engine=engine_role_engine, registry=registry, models=FakeModels())


async def _seed_kb(admin: AsyncEngine, *, graph: bool = True) -> tuple[str, str]:
    ws, kb = str(uuid.uuid4()), str(uuid.uuid4())
    async with admin.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :s, :s)"),
            {"id": ws, "s": f"ws-{ws[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO knowledge_bases (id, workspace_id, name, embed_profile,"
                " chunk_target_tokens, chunk_overlap_pct, chunk_strategy, graph_enabled)"
                " VALUES (:id, :ws, 'KB', 'fake', 400, 0, 'fixed', :graph)"
            ),
            {"id": kb, "ws": ws, "graph": graph},
        )
    return ws, kb


async def _entities(admin: AsyncEngine, kb_id: str) -> list[Any]:
    async with admin.connect() as conn:
        return list(
            (
                await conn.execute(
                    text(
                        "SELECT name, canonical, type, description FROM kb_entities"
                        " WHERE kb_id = :kb ORDER BY canonical"
                    ),
                    {"kb": kb_id},
                )
            ).all()
        )


async def _relations(admin: AsyncEngine, kb_id: str) -> list[tuple[str, str, str]]:
    async with admin.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT s.canonical AS source, t.canonical AS target, r.label"
                    " FROM kb_relations r"
                    " JOIN kb_entities s ON s.id = r.source_entity_id"
                    " JOIN kb_entities t ON t.id = r.target_entity_id"
                    " WHERE r.kb_id = :kb ORDER BY s.canonical, t.canonical"
                ),
                {"kb": kb_id},
            )
        ).all()
    return [(row.source, row.target, row.label) for row in rows]


async def _links(admin: AsyncEngine, kb_id: str) -> list[Any]:
    async with admin.connect() as conn:
        return list(
            (
                await conn.execute(
                    text(
                        "SELECT ce.chunk_id, ce.document_id, e.canonical"
                        " FROM kb_chunk_entities ce JOIN kb_entities e ON e.id = ce.entity_id"
                        " WHERE ce.kb_id = :kb ORDER BY e.canonical"
                    ),
                    {"kb": kb_id},
                )
            ).all()
        )


def _pair(doc_key: str) -> list[IndexItem]:
    """Two pre-split pieces, so one extraction call sees two passages — which is
    what it takes for the fake extractor to produce a relation at all."""
    return [
        IndexItem(text="Acme sells widgets.", doc_key=doc_key, is_chunk=True),
        IndexItem(text="Widget ships weekly.", doc_key=doc_key, is_chunk=True),
    ]


# -- the graph gets built ------------------------------------------------------


async def test_indexing_builds_entities_relations_and_links(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, _pair("handbook"))

    assert [(e.name, e.canonical) for e in await _entities(admin_engine, kb)] == [
        ("Acme", "acme"),
        ("Widget", "widget"),
    ]
    assert await _relations(admin_engine, kb) == [("acme", "widget", "appears with")]
    # One link per (chunk, entity), and each entity is tied to the chunk it was
    # found in rather than to every chunk of the batch — the distinction P10.2's
    # expansion depends on.
    links = await _links(admin_engine, kb)
    assert len(links) == 2
    assert len({link.chunk_id for link in links}) == 2


async def test_a_knowledge_base_with_the_graph_off_builds_nothing(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """BC1: extraction costs a model call per handful of chunks, so it happens
    only because someone asked for it."""
    ws, kb = await _seed_kb(admin_engine, graph=False)
    await service.upsert(ws, kb, _pair("handbook"))

    assert await _entities(admin_engine, kb) == []
    assert await _links(admin_engine, kb) == []


async def test_one_entity_named_by_two_documents_is_one_row(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """Canonical identity is the whole point: "Acme" and "ACME" are one thing,
    and a graph that showed two would be worse than no graph."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="Acme sells widgets.", doc_key="a")])
    await service.upsert(ws, kb, [IndexItem(text="ACME hires people.", doc_key="b")])

    entities = await _entities(admin_engine, kb)
    assert [e.canonical for e in entities] == ["acme"]
    # The first spelling wins: a later passage shouting must not rename the node.
    assert entities[0].name == "Acme"
    # …and both documents' chunks link to it.
    assert len({link.document_id for link in await _links(admin_engine, kb)}) == 2


async def test_the_first_description_wins(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """Letting the last write win would make an entity's blurb depend on chunk
    ordering, which changes whenever the chunking settings do."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="Acme first.", doc_key="a")])
    await service.upsert(ws, kb, [IndexItem(text="Acme second.", doc_key="b")])
    assert (await _entities(admin_engine, kb))[0].description == "mentioned in passage 1"


# -- and torn down again -------------------------------------------------------


async def test_reindexing_a_document_replaces_its_graph_and_collects_the_rest(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """Chunk ids are minted per write, so yesterday's links point at vectors that
    no longer exist. An entity nothing mentions any more goes with them."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="Acme sells widgets.", doc_key="page")])
    assert [e.canonical for e in await _entities(admin_engine, kb)] == ["acme"]

    await service.upsert(ws, kb, [IndexItem(text="Zephyr sells widgets.", doc_key="page")])
    assert [e.canonical for e in await _entities(admin_engine, kb)] == ["zephyr"]
    links = await _links(admin_engine, kb)
    assert [link.canonical for link in links] == ["zephyr"]


async def test_an_entity_two_documents_share_survives_one_of_them_being_reindexed(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """GC is scoped to the knowledge base, not the document — asking per document
    would collect a row another document still links to."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="Acme sells widgets.", doc_key="a")])
    await service.upsert(ws, kb, [IndexItem(text="Acme hires people.", doc_key="b")])
    await service.upsert(ws, kb, [IndexItem(text="Zephyr sells widgets.", doc_key="a")])

    assert sorted(e.canonical for e in await _entities(admin_engine, kb)) == ["acme", "zephyr"]


async def test_turning_the_graph_off_and_reindexing_clears_the_stale_links(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """The clear is unconditional for exactly this case. Left in place, P10.2
    would expand into chunks that were deleted — and the symptom is identical to
    the graph simply being off, so nobody would ever find it."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="Acme sells widgets.", doc_key="page")])
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE knowledge_bases SET graph_enabled = false WHERE id = :kb"), {"kb": kb}
        )

    await service.upsert(ws, kb, [IndexItem(text="Acme sells gadgets.", doc_key="page")])
    assert await _links(admin_engine, kb) == []
    assert await _entities(admin_engine, kb) == []


async def test_deleting_a_document_cascades_its_links(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """The FK is what makes it impossible for a code path to forget."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, [IndexItem(text="Acme sells widgets.", doc_key="page")])
    async with admin_engine.begin() as conn:
        await conn.execute(text("DELETE FROM kb_documents WHERE kb_id = :kb"), {"kb": kb})
    assert await _links(admin_engine, kb) == []


async def test_deleting_an_entity_cascades_its_relations(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """A relation whose endpoint was collected is not a relation, which is why
    the GC needs no statement of its own for `kb_relations`."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, _pair("handbook"))
    assert len(await _relations(admin_engine, kb)) == 1

    async with admin_engine.begin() as conn:
        await conn.execute(
            text("DELETE FROM kb_entities WHERE kb_id = :kb AND canonical = 'widget'"),
            {"kb": kb},
        )
    assert await _relations(admin_engine, kb) == []


# -- cost ----------------------------------------------------------------------


async def test_extraction_spend_is_ledgered_separately_from_the_embedding(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """`kb-graph:` rather than `kb-ingest:`/`kb-upsert:`, so the two costs of one
    write stay separable — and unique per document, which is what makes the
    `IS NOT DISTINCT FROM` dedupe hold across an activity's retries.

    The `fake` provider reports no tokens, so the assertion is the *absence* of a
    row: a zero-token call must not write one. Token accounting itself is pinned
    in `test_graph_extract.py`, where a response can carry usage.
    """
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, _pair("handbook"), run_id=str(uuid.uuid4()))
    async with admin_engine.connect() as conn:
        rows = (
            await conn.execute(
                text("SELECT node_id FROM usage_ledger WHERE workspace_id = :ws"), {"ws": ws}
            )
        ).all()
    assert not [row for row in rows if str(row.node_id).startswith("kb-graph:")]


# -- failure posture -----------------------------------------------------------


async def test_a_missing_graph_profile_leaves_the_document_indexed(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    """The chunks are stored and searchable by the time extraction runs, so
    marking the document `error` would be untrue."""
    service = KnowledgeIndexService(
        engine=engine_role_engine, registry=registry, models=FakeModels(missing="gone")
    )
    ws, kb = await _seed_kb(admin_engine)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE knowledge_bases SET graph_profile = 'gone' WHERE id = :kb"), {"kb": kb}
        )

    result = await service.upsert(ws, kb, [IndexItem(text="Acme sells widgets.", doc_key="page")])
    assert result.chunks == 1
    async with admin_engine.connect() as conn:
        status = (
            await conn.execute(
                text("SELECT status FROM kb_documents WHERE kb_id = :kb"), {"kb": kb}
            )
        ).scalar_one()
    assert status == "ready"
    assert await _entities(admin_engine, kb) == []


# -- tenancy -------------------------------------------------------------------


@pytest.mark.parametrize("table", ["kb_entities", "kb_relations", "kb_chunk_entities"])
async def test_the_graph_tables_are_invisible_to_another_workspace(
    admin_engine: AsyncEngine,
    engine_role_engine: AsyncEngine,
    service: KnowledgeIndexService,
    table: str,
) -> None:
    """§7.1 FORCE RLS on all three: a query that forgot the tenant filter still
    cannot read another workspace's graph, because the policy denies it."""
    ws_a, kb_a = await _seed_kb(admin_engine)
    ws_b, _kb_b = await _seed_kb(admin_engine)
    await service.upsert(ws_a, kb_a, _pair("handbook"))

    async with engine_role_engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": ws_b})
        visible = (await conn.execute(text(f"SELECT count(*) FROM {table}"))).scalar_one()
    assert visible == 0

    async with engine_role_engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": ws_a})
        own = (await conn.execute(text(f"SELECT count(*) FROM {table}"))).scalar_one()
    assert own > 0


async def test_the_workspace_id_on_every_graph_row_is_the_knowledge_bases_own(
    admin_engine: AsyncEngine, service: KnowledgeIndexService
) -> None:
    """The policy is only as good as the column it reads, so the column is
    asserted rather than assumed."""
    ws, kb = await _seed_kb(admin_engine)
    await service.upsert(ws, kb, _pair("handbook"))
    async with admin_engine.connect() as conn:
        for table in ("kb_entities", "kb_relations", "kb_chunk_entities"):
            rows = (
                await conn.execute(
                    text(f"SELECT DISTINCT workspace_id FROM {table} WHERE kb_id = :kb"),
                    {"kb": kb},
                )
            ).all()
            assert [str(row.workspace_id) for row in rows] == [ws], table
