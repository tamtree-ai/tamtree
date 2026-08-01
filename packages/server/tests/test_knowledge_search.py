"""P6.2 managed knowledge.search tool: ingest a KB, then retrieve through the
CompositeToolRuntime native path (dense / keyword / hybrid), and confirm chunk
ids come back for per-step groundedness capture."""

import json
import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_ai.tool_runtime import CompositeToolRuntime
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_sdk import PluginRegistry
from tamtree_sdk.tools import ToolLimits, ToolSpec
from tamtree_sdk.vectorstore import Chunk
from tamtree_server.knowledge_ingest import PostgresKbStore, ServerIngestor
from tamtree_server.knowledge_search import ENTRYPOINT, KnowledgeSearchRuntime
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


async def _seed_labeled_kb(
    admin: AsyncEngine,
    engine_role: AsyncEngine,
    *,
    top_k: int = 5,
    min_score: float | None = None,
    filters: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """A keyword-mode KB (P6.7) with the given retriever config and four chunks
    that all contain `annual`, split `en`/`fr` on a `lang` metadata tag."""
    ws, kb, doc = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    async with admin.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :s, :s)"),
            {"id": ws, "s": f"ws-{ws[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO knowledge_bases (id, workspace_id, name, embed_profile,"
                " retriever_mode, retriever_top_k, retriever_min_score, retriever_filters)"
                " VALUES (:id, :ws, 'KB', 'fake', 'keyword', :k, :min, CAST(:filters AS jsonb))"
            ),
            {
                "id": kb,
                "ws": ws,
                "k": top_k,
                "min": min_score,
                "filters": json.dumps(filters or {}),
            },
        )
        await conn.execute(
            text(
                "INSERT INTO kb_documents (id, workspace_id, kb_id, source_kind, status)"
                " VALUES (:id, :ws, :kb, 'upload', 'ready')"
            ),
            {"id": doc, "ws": ws, "kb": kb},
        )
    adapter = PgVectorAdapter(engine_role)
    await adapter.ensure_collection(ws, kb, 8)
    langs = ["en", "en", "fr", "fr"]
    await adapter.upsert(
        ws,
        kb,
        [
            Chunk(
                id=str(uuid.uuid4()),
                document_id=doc,
                ord=i,
                text=f"annual filing number {i}",
                embedding=None,
                metadata={"lang": lang},
            )
            for i, lang in enumerate(langs)
        ],
    )
    return ws, kb


async def test_kb_default_top_k_is_applied(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    ws, kb = await _seed_labeled_kb(admin_engine, engine_role_engine, top_k=2)
    runtime = _runtime(engine_role_engine, registry)
    # No per-call k → the KB's retriever_top_k (2) caps the four matching chunks.
    result = await runtime.execute(
        _SPEC,
        {"kb_id": kb, "query": "annual"},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert result.ok, result.error
    assert result.output is not None
    assert len(result.output["chunks"]) == 2


async def test_min_score_threshold_filters_low_scores(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    # A floor above every attainable keyword score removes all hits.
    ws, kb = await _seed_labeled_kb(admin_engine, engine_role_engine, min_score=999.0)
    runtime = _runtime(engine_role_engine, registry)
    result = await runtime.execute(
        _SPEC,
        {"kb_id": kb, "query": "annual"},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert result.ok, result.error
    assert result.output is not None and result.output["chunks"] == []


async def test_metadata_filters_kb_default_and_per_call_override(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    # KB default filter pins retrieval to en chunks.
    ws, kb = await _seed_labeled_kb(admin_engine, engine_role_engine, filters={"lang": "en"})
    runtime = _runtime(engine_role_engine, registry)
    default = await runtime.execute(
        _SPEC,
        {"kb_id": kb, "query": "annual"},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert default.ok and default.output is not None
    assert default.output["chunks"] and len(default.output["chunks"]) == 2

    # A per-call filter merges over the default (fr wins the lang key) → the
    # en-default KB yields nothing for fr… unless the call re-points it.
    override = await runtime.execute(
        _SPEC,
        {"kb_id": kb, "query": "annual", "filters": {"lang": "fr"}},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert override.ok and override.output is not None
    assert len(override.output["chunks"]) == 2


# -- P2.3 (D-K10): the per-attachment knowledge-base allowlist -----------------


async def test_allowlist_permits_a_listed_base(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    ws, kb = await _seed_and_ingest(admin_engine, engine_role_engine, registry)
    runtime = _runtime(engine_role_engine, registry)
    spec = ToolSpec(
        id="knowledge_search",
        kind="native",
        entrypoint=ENTRYPOINT,
        config={"kb_ids": [kb], "kbs": [{"id": kb, "name": "KB", "description": ""}]},
    )
    result = await runtime.execute(
        spec,
        {"kb_id": kb, "query": "banana"},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert result.ok, result.error
    assert result.output is not None and result.output["chunks"]


async def test_allowlist_refuses_an_unlisted_base_before_retrieving(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    """A base outside the attachment is refused by name, not by leaking whether
    it exists — and refused *before* the search, so the embedding call the
    refusal exists to prevent never happens."""
    ws, kb = await _seed_and_ingest(admin_engine, engine_role_engine, registry)
    runtime = _runtime(engine_role_engine, registry)
    spec = ToolSpec(
        id="knowledge_search",
        kind="native",
        entrypoint=ENTRYPOINT,
        config={
            "kb_ids": [str(uuid.uuid4())],
            "kbs": [{"id": str(uuid.uuid4()), "name": "Support docs", "description": ""}],
        },
    )
    result = await runtime.execute(
        spec,
        {"kb_id": kb, "query": "banana"},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert not result.ok
    assert result.error is not None
    assert "doesn't have access to that knowledge base" in result.error
    assert "Support docs" in result.error  # what it *can* search


async def test_no_allowlist_keeps_the_pre_p23_behaviour(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    """A tool attached straight from the catalog carries no `config`, and has
    always been able to search any base in its workspace. P2.3 narrows the new
    path without quietly narrowing that one."""
    ws, kb = await _seed_and_ingest(admin_engine, engine_role_engine, registry)
    runtime = _runtime(engine_role_engine, registry)
    result = await runtime.execute(
        _SPEC,  # no config at all
        {"kb_id": kb, "query": "banana"},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert result.ok, result.error
    assert result.output is not None and result.output["chunks"]


# -- P4.3: the agent tool returns what a chunk is about ------------------------


async def test_chunks_carry_their_metadata_to_the_agent(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    """A model asked to cite its source has, until P4.3, had only an opaque
    chunk id to cite. The metadata is the citation."""
    ws, kb = await _seed_and_ingest(admin_engine, engine_role_engine, registry)
    result = await _runtime(engine_role_engine, registry).execute(
        _SPEC,
        {"kb_id": kb, "query": "banana", "k": 3},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert result.ok and result.output is not None
    metadata = result.output["chunks"][0]["metadata"]
    # P3.3's document-level facts, which is what an ingested chunk carries.
    assert metadata["source_kind"] == "upload"
    # Rides inside the same chunk dict as the text — not on a side channel that
    # could skip whatever envelope the text gets at prompt entry (SEC-F2).
    assert "text" in result.output["chunks"][0]


async def test_a_chunk_with_no_metadata_returns_the_pre_p43_shape(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    """Omitted when empty, matching how chunk metadata is written (P3.1): a key
    present-but-empty on every chunk is weight in a payload nobody reads."""
    ws, kb = await _seed_and_ingest(admin_engine, engine_role_engine, registry)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE kb_chunks SET metadata = '{}'::jsonb WHERE kb_id = :kb"), {"kb": kb}
        )
    result = await _runtime(engine_role_engine, registry).execute(
        _SPEC,
        {"kb_id": kb, "query": "banana", "k": 3},
        workspace_id=ws,
        idempotency_key=None,
        limits=_LIMITS,
    )
    assert result.ok and result.output is not None
    assert "metadata" not in result.output["chunks"][0]
