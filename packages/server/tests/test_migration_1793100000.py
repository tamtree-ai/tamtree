"""knowledge-plugins A3 (ADR D1): Tamtree's database holds no knowledge content.

The migration's claims, each checked against the migrated schema: the chunk and
graph tables are gone, the KB names where its knowledge lives, the CHECK refuses
a backing without the thing it needs, and pgvector is still there for memory.
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

pytestmark = pytest.mark.asyncio


async def _seed_workspace(admin_engine: AsyncEngine) -> str:
    ws_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ws_id, "slug": f"ws-{ws_id[:8]}"},
        )
    return ws_id


async def _columns(admin_engine: AsyncEngine, table: str) -> dict[str, tuple[str, str | None]]:
    async with admin_engine.begin() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT column_name, is_nullable, column_default"
                    " FROM information_schema.columns WHERE table_name = :t"
                ),
                {"t": table},
            )
        ).all()
    return {row.column_name: (row.is_nullable, row.column_default) for row in rows}


async def _insert_kb(admin_engine: AsyncEngine, ws: str, **columns: object) -> None:
    names = ", ".join(["id", "workspace_id", "name", *columns])
    values = ", ".join([":id", ":ws", "'KB'", *(f":{key}" for key in columns)])
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(f"INSERT INTO knowledge_bases ({names}) VALUES ({values})"),
            {"id": str(uuid.uuid4()), "ws": ws, **columns},
        )


@pytest.mark.parametrize("table", ["kb_chunks", "kb_entities", "kb_relations", "kb_chunk_entities"])
async def test_no_table_holds_knowledge_content(admin_engine: AsyncEngine, table: str) -> None:
    async with admin_engine.begin() as conn:
        found = (await conn.execute(text("SELECT to_regclass(:t)"), {"t": table})).scalar()
    assert found is None


async def test_the_graph_settings_are_gone_and_no_store_is_assumed(
    admin_engine: AsyncEngine,
) -> None:
    columns = await _columns(admin_engine, "knowledge_bases")
    assert "graph_enabled" not in columns and "graph_profile" not in columns
    # No default and nullable: a KB backed by a provider, or still unbound, has
    # no vector store, and nothing decides one for it.
    assert columns["vector_store"] == ("YES", None)
    assert columns["backing"][0] == "YES", "a template-carried KB arrives unbound"
    assert columns["provider_config"][0] == "NO"


async def test_documents_carry_what_studio_used_to_read_off_chunks(
    admin_engine: AsyncEngine,
) -> None:
    columns = await _columns(admin_engine, "kb_documents")
    assert columns["token_count"][0] == "NO"
    assert columns["metadata_keys"][0] == "NO"


async def test_an_unbound_kb_is_allowed(admin_engine: AsyncEngine) -> None:
    await _insert_kb(admin_engine, await _seed_workspace(admin_engine))


async def test_a_provider_kb_names_its_provider(admin_engine: AsyncEngine) -> None:
    ws = await _seed_workspace(admin_engine)
    await _insert_kb(admin_engine, ws, backing="provider", provider="http")
    with pytest.raises(IntegrityError, match="knowledge_bases_backing_complete"):
        await _insert_kb(admin_engine, ws, backing="provider")


async def test_a_vector_store_kb_names_its_connection(admin_engine: AsyncEngine) -> None:
    ws = await _seed_workspace(admin_engine)
    with pytest.raises(IntegrityError, match="knowledge_bases_backing_complete"):
        await _insert_kb(admin_engine, ws, backing="vector_store", vector_store="qdrant")

    connection = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO vector_store_connections (id, workspace_id, name, provider)"
                " VALUES (:id, :ws, 'q', 'qdrant')"
            ),
            {"id": connection, "ws": ws},
        )
    await _insert_kb(
        admin_engine,
        ws,
        backing="vector_store",
        vector_store="qdrant",
        vector_store_connection_id=connection,
    )


async def test_an_unknown_backing_is_refused(admin_engine: AsyncEngine) -> None:
    with pytest.raises(IntegrityError, match="knowledge_bases_backing_known"):
        await _insert_kb(admin_engine, await _seed_workspace(admin_engine), backing="pgvector")


async def test_pgvector_stays_for_agent_memory(admin_engine: AsyncEngine) -> None:
    async with admin_engine.begin() as conn:
        extension = (
            await conn.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'"))
        ).scalar()
        embedding = (
            await conn.execute(
                text(
                    "SELECT udt_name FROM information_schema.columns"
                    " WHERE table_name = 'agent_memories' AND column_name = 'embedding'"
                )
            )
        ).scalar()
    assert extension == 1
    assert embedding == "vector"
