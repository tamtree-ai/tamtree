"""P6.2 managed knowledge.search tool: ingest a KB, then retrieve through the
CompositeToolRuntime native path (dense / keyword / hybrid), and confirm chunk
ids come back for per-step groundedness capture."""

import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_ai.tool_runtime import CompositeToolRuntime
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_sdk import PluginRegistry
from tamtree_sdk.tools import ToolLimits, ToolSpec
from tamtree_server.knowledge_ingest import PostgresKbStore, ServerIngestor
from tamtree_server.knowledge_search import ENTRYPOINT, KnowledgeSearchRuntime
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

    async def resolve_pricing(self, provider: str, model: str) -> dict[str, Any] | None:
        return None


@pytest.fixture
def registry(engine_role_engine: AsyncEngine) -> PluginRegistry:
    configure_pgvector(engine=engine_role_engine)
    reg = PluginRegistry()
    reg.discover()
    return reg


async def _seed_and_ingest(
    admin: AsyncEngine, engine_role: AsyncEngine, registry: PluginRegistry
) -> tuple[str, str]:
    ws, kb, doc = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    async with admin.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :s, :s)"),
            {"id": ws, "s": f"ws-{ws[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO knowledge_bases (id, workspace_id, name, embed_profile,"
                " chunk_target_tokens, chunk_overlap_pct, retriever_mode)"
                " VALUES (:id, :ws, 'KB', 'fake', 20, 0, 'hybrid')"
            ),
            {"id": kb, "ws": ws},
        )
        await conn.execute(
            text(
                "INSERT INTO kb_documents (id, workspace_id, kb_id, source_kind, source_config)"
                " VALUES (:id, :ws, :kb, 'upload', CAST(:cfg AS jsonb))"
            ),
            {"id": doc, "ws": ws, "kb": kb, "cfg": '{"content_ref": "REF"}'},
        )
    store = InMemoryObjectStore()
    await store.put_bytes(
        "REF", b"apple banana cherry date elderberry fig grape honeydew kiwi lemon"
    )
    plan = await PostgresKbStore(engine_role).prepare_ingest(ws, doc)
    await ServerIngestor(
        engine=engine_role, registry=registry, object_store=store, models=FakeModels()
    ).ingest(plan)
    return ws, kb


def _runtime(engine_role: AsyncEngine, registry: PluginRegistry) -> CompositeToolRuntime:
    return CompositeToolRuntime(
        native_runtimes={
            ENTRYPOINT: KnowledgeSearchRuntime(
                engine=engine_role, registry=registry, models=FakeModels()
            )
        }
    )


_SPEC = ToolSpec(id="kb-search", kind="native", entrypoint=ENTRYPOINT)
_LIMITS = ToolLimits()


async def test_hybrid_search_returns_chunks_and_ids(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    ws, kb = await _seed_and_ingest(admin_engine, engine_role_engine, registry)
    runtime = _runtime(engine_role_engine, registry)
    result = await runtime.execute(
        _SPEC,
        {"kb_id": kb, "query": "banana", "k": 3},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert result.ok, result.error
    assert result.output is not None
    assert result.output["chunks"], "hybrid search must retrieve the banana chunk"
    assert result.output["chunk_ids"]  # per-step groundedness capture
    assert result.output["chunk_ids"][0] == result.output["chunks"][0]["id"]


async def test_keyword_and_dense_modes(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    ws, kb = await _seed_and_ingest(admin_engine, engine_role_engine, registry)
    runtime = _runtime(engine_role_engine, registry)
    for mode in ("keyword", "dense"):
        result = await runtime.execute(
            _SPEC,
            {"kb_id": kb, "query": "cherry", "mode": mode, "k": 5},
            workspace_id=ws,
            idempotency_key=None,
            limits=_LIMITS,
        )
        assert result.ok, (mode, result.error)
        assert result.output is not None


async def test_missing_args_and_unknown_kb(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    ws, _kb = await _seed_and_ingest(admin_engine, engine_role_engine, registry)
    runtime = _runtime(engine_role_engine, registry)

    no_query = await runtime.execute(
        _SPEC, {"kb_id": "x"}, workspace_id=ws, idempotency_key=None, limits=_LIMITS
    )
    assert not no_query.ok and no_query.error is not None

    unknown = await runtime.execute(
        _SPEC,
        {"kb_id": str(uuid.uuid4()), "query": "hi"},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert not unknown.ok
    assert unknown.error is not None and "not found" in unknown.error
