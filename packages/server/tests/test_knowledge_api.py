"""P6.1 knowledge bases CRUD tests — create/list/get/patch/delete, name
uniqueness, embed-profile change clears embed_dim, and RLS cross-tenant
isolation (a KB in workspace A is invisible to workspace B)."""

import base64
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_sdk import PluginRegistry
from tamtree_sdk.groups import GROUP_VECTOR_STORES
from tamtree_sdk.vectorstore import Chunk, ScoredChunk, VectorStoreAdapterBase
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}


class _FakeStore(VectorStoreAdapterBase):
    """Minimal observable adapter for the two-store repoint test: records the
    (workspace, kb) pairs it is asked to delete so the purge is checkable."""

    def __init__(self) -> None:
        self.deleted: list[tuple[str, str]] = []

    async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None:
        return None

    async def upsert(self, workspace_id: str, kb_id: str, chunks: list[Chunk]) -> None:
        return None

    async def delete(
        self,
        workspace_id: str,
        kb_id: str,
        *,
        document_id: str | None = None,
        chunk_ids: list[str] | None = None,
    ) -> None:
        self.deleted.append((workspace_id, kb_id))

    async def dense_search(
        self,
        workspace_id: str,
        kb_id: str,
        embedding: list[float],
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]:
        return []

    async def keyword_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]:
        return []


@pytest.fixture
def ws_app(app_engine: AsyncEngine) -> FastAPI:
    # Register the pgvector adapter so the vector_store validation (P6.3) accepts
    # the default 'pgvector' on create/patch and DELETE can purge its vectors.
    from tamtree_server.pgvector_adapter import configure as configure_pgvector

    configure_pgvector(engine=app_engine)
    registry = PluginRegistry()
    registry.discover()
    return create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            object_store=InMemoryObjectStore(),
            # temporal_system is None → ingest is not fired; documents stay pending.
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="p6-test-secret-0123456789abcdef"),
    )


async def _register(app: FastAPI) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app)
    client = httpx.AsyncClient(transport=transport, base_url="http://test")
    register = await client.post(
        "/api/auth/register",
        json={
            "name": "KB Tester",
            "email": f"kb-{uuid.uuid4().hex[:10]}@example.com",
            "password": "correct horse ok",
        },
        headers=CSRF,
    )
    assert register.status_code == 201, register.text
    return client


@pytest.fixture
async def api(ws_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    client = await _register(ws_app)
    yield client
    await client.aclose()


async def test_kb_crud_roundtrip(api: httpx.AsyncClient) -> None:
    created = await api.post(
        "/api/knowledge-bases",
        json={"name": "Handbook", "description": "HR docs", "embed_profile": "fake"},
        headers=CSRF,
    )
    assert created.status_code == 201, created.text
    kb = created.json()
    assert kb["name"] == "Handbook"
    assert kb["embed_profile"] == "fake"
    assert kb["chunk_target_tokens"] == 800
    assert kb["chunk_overlap_pct"] == 15
    assert kb["retriever_mode"] == "hybrid"
    assert kb["vector_store"] == "pgvector"  # P6.3 default store
    assert kb["document_count"] == 0 and kb["chunk_count"] == 0

    listed = await api.get("/api/knowledge-bases")
    assert listed.status_code == 200
    assert any(item["id"] == kb["id"] for item in listed.json()["items"])

    got = await api.get(f"/api/knowledge-bases/{kb['id']}")
    assert got.status_code == 200 and got.json()["id"] == kb["id"]

    deleted = await api.delete(f"/api/knowledge-bases/{kb['id']}", headers=CSRF)
    assert deleted.status_code == 204
    assert (await api.get("/api/knowledge-bases")).json()["items"] == []


async def test_duplicate_name_conflicts(api: httpx.AsyncClient) -> None:
    body = {"name": "Docs", "embed_profile": "fake"}
    first = await api.post("/api/knowledge-bases", json=body, headers=CSRF)
    assert first.status_code == 201, first.text
    second = await api.post("/api/knowledge-bases", json=body, headers=CSRF)
    assert second.status_code == 409, second.text


async def test_patch_updates_config(api: httpx.AsyncClient) -> None:
    kb = (
        await api.post(
            "/api/knowledge-bases",
            json={"name": "Faq", "embed_profile": "fake", "chunk_target_tokens": 500},
            headers=CSRF,
        )
    ).json()
    patched = await api.patch(
        f"/api/knowledge-bases/{kb['id']}",
        json={"description": "Frequently asked", "chunk_overlap_pct": 20},
        headers=CSRF,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["description"] == "Frequently asked"
    assert patched.json()["chunk_overlap_pct"] == 20
    assert patched.json()["chunk_target_tokens"] == 500


async def test_retriever_config_defaults_roundtrip_and_validation(api: httpx.AsyncClient) -> None:
    # Defaults (P6.7): top-k 5, no score floor, no default filters.
    default = (
        await api.post(
            "/api/knowledge-bases", json={"name": "RC", "embed_profile": "fake"}, headers=CSRF
        )
    ).json()
    assert default["retriever_top_k"] == 5
    assert default["retriever_min_score"] is None
    assert default["retriever_filters"] == {}

    created = await api.post(
        "/api/knowledge-bases",
        json={
            "name": "Tuned",
            "embed_profile": "fake",
            "retriever_top_k": 8,
            "retriever_min_score": 0.25,
            "retriever_filters": {"lang": "en", "tier": 1},
        },
        headers=CSRF,
    )
    assert created.status_code == 201, created.text
    kb = created.json()
    assert kb["retriever_top_k"] == 8
    assert kb["retriever_min_score"] == 0.25
    assert kb["retriever_filters"] == {"lang": "en", "tier": 1}

    patched = await api.patch(
        f"/api/knowledge-bases/{kb['id']}",
        json={"retriever_top_k": 3, "retriever_filters": {"lang": "fr"}},
        headers=CSRF,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["retriever_top_k"] == 3
    assert patched.json()["retriever_filters"] == {"lang": "fr"}
    assert patched.json()["retriever_min_score"] == 0.25  # untouched

    # An explicit null clears the score floor back to no-floor.
    cleared = await api.patch(
        f"/api/knowledge-bases/{kb['id']}",
        json={"retriever_min_score": None},
        headers=CSRF,
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["retriever_min_score"] is None
    assert cleared.json()["retriever_top_k"] == 3  # untouched

    # Out-of-range top-k and a non-scalar filter value are clean 422s.
    bad_k = await api.post(
        "/api/knowledge-bases",
        json={"name": "BadK", "embed_profile": "fake", "retriever_top_k": 99},
        headers=CSRF,
    )
    assert bad_k.status_code == 422, bad_k.text
    bad_filter = await api.post(
        "/api/knowledge-bases",
        json={"name": "BadF", "embed_profile": "fake", "retriever_filters": {"x": [1, 2]}},
        headers=CSRF,
    )
    assert bad_filter.status_code == 422, bad_filter.text


async def test_changing_embed_profile_clears_dim(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    kb = (
        await api.post(
            "/api/knowledge-bases",
            json={"name": "Reindex", "embed_profile": "fake"},
            headers=CSRF,
        )
    ).json()
    # Simulate a completed ingest having set embed_dim.
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE knowledge_bases SET embed_dim = 8 WHERE id = :id"),
            {"id": kb["id"]},
        )
    patched = await api.patch(
        f"/api/knowledge-bases/{kb['id']}",
        json={"embed_profile": "openai-small"},
        headers=CSRF,
    )
    assert patched.status_code == 200, patched.text
    # New profile invalidates existing vectors → dim reset for the next ingest.
    assert patched.json()["embed_dim"] == 0


async def test_unknown_vector_store_rejected_on_create(api: httpx.AsyncClient) -> None:
    resp = await api.post(
        "/api/knowledge-bases",
        json={"name": "Bad store", "embed_profile": "fake", "vector_store": "qdrant"},
        headers=CSRF,
    )
    assert resp.status_code == 422, resp.text
    assert "qdrant" in resp.json()["error"]["message"]


async def test_unknown_vector_store_rejected_on_patch(api: httpx.AsyncClient) -> None:
    kb = (
        await api.post(
            "/api/knowledge-bases",
            json={"name": "Repoint", "embed_profile": "fake"},
            headers=CSRF,
        )
    ).json()
    resp = await api.patch(
        f"/api/knowledge-bases/{kb['id']}",
        json={"vector_store": "chroma"},
        headers=CSRF,
    )
    assert resp.status_code == 422, resp.text
    assert "chroma" in resp.json()["error"]["message"]


async def test_changing_vector_store_clears_dim_and_purges_old(
    ws_app: FastAPI, admin_engine: AsyncEngine
) -> None:
    # A second registered store lets us exercise a real repoint: a KB on the
    # observable fake store is moved to pgvector, so we can assert both the
    # reindex semantics (embed_dim cleared) and the best-effort purge of the
    # *old* store.
    fake = _FakeStore()
    ws_app.state.v1.registry.register(GROUP_VECTOR_STORES, "memory", fake, plugin="test-fake")
    client = await _register(ws_app)
    try:
        kb = (
            await client.post(
                "/api/knowledge-bases",
                json={"name": "Repoint OK", "embed_profile": "fake", "vector_store": "memory"},
                headers=CSRF,
            )
        ).json()
        assert kb["vector_store"] == "memory"
        async with admin_engine.begin() as conn:
            await conn.execute(
                text("UPDATE knowledge_bases SET embed_dim = 8 WHERE id = :id"), {"id": kb["id"]}
            )
        patched = await client.patch(
            f"/api/knowledge-bases/{kb['id']}",
            json={"vector_store": "pgvector"},
            headers=CSRF,
        )
        assert patched.status_code == 200, patched.text
        assert patched.json()["vector_store"] == "pgvector"
        assert patched.json()["embed_dim"] == 0  # store changed → reindex
        # The old (fake) store was purged of this KB's vectors, best-effort.
        assert any(kb["id"] == purged_kb for _ws, purged_kb in fake.deleted)
    finally:
        await client.aclose()


async def test_missing_kb_is_404(api: httpx.AsyncClient) -> None:
    missing = await api.get(f"/api/knowledge-bases/{uuid.uuid4()}")
    assert missing.status_code == 404


async def test_rls_isolates_across_workspaces(ws_app: FastAPI) -> None:
    alice = await _register(ws_app)
    bob = await _register(ws_app)
    try:
        kb = (
            await alice.post(
                "/api/knowledge-bases",
                json={"name": "Alice KB", "embed_profile": "fake"},
                headers=CSRF,
            )
        ).json()
        # Bob's workspace cannot see or fetch Alice's KB.
        assert (await bob.get("/api/knowledge-bases")).json()["items"] == []
        assert (await bob.get(f"/api/knowledge-bases/{kb['id']}")).status_code == 404
    finally:
        await alice.aclose()
        await bob.aclose()


async def _create_kb(api: httpx.AsyncClient, name: str = "Docs KB") -> str:
    kb = await api.post(
        "/api/knowledge-bases", json={"name": name, "embed_profile": "fake"}, headers=CSRF
    )
    assert kb.status_code == 201, kb.text
    return str(kb.json()["id"])


async def test_url_document_crud(api: httpx.AsyncClient) -> None:
    kb_id = await _create_kb(api)
    created = await api.post(
        f"/api/knowledge-bases/{kb_id}/documents",
        json={"source_kind": "url", "url": "https://example.com/policy.txt"},
        headers=CSRF,
    )
    assert created.status_code == 201, created.text
    doc = created.json()
    assert doc["source_kind"] == "url"
    assert doc["uri"] == "https://example.com/policy.txt"
    assert doc["status"] == "pending"  # no system Temporal client in tests

    listed = await api.get(f"/api/knowledge-bases/{kb_id}/documents")
    assert [d["id"] for d in listed.json()["items"]] == [doc["id"]]

    reingest = await api.post(
        f"/api/knowledge-bases/{kb_id}/documents/{doc['id']}/reingest", headers=CSRF
    )
    assert reingest.status_code == 200

    deleted = await api.delete(f"/api/knowledge-bases/{kb_id}/documents/{doc['id']}", headers=CSRF)
    assert deleted.status_code == 204
    assert (await api.get(f"/api/knowledge-bases/{kb_id}/documents")).json()["items"] == []


async def test_upload_document_stores_bytes(api: httpx.AsyncClient) -> None:
    kb_id = await _create_kb(api, "Upload KB")
    # inline text
    text_doc = await api.post(
        f"/api/knowledge-bases/{kb_id}/documents",
        json={"source_kind": "upload", "text": "hello handbook", "filename": "handbook.md"},
        headers=CSRF,
    )
    assert text_doc.status_code == 201, text_doc.text
    assert text_doc.json()["uri"] == "handbook.md"

    # base64 binary
    payload = base64.b64encode(b"binary bytes").decode()
    bin_doc = await api.post(
        f"/api/knowledge-bases/{kb_id}/documents",
        json={"source_kind": "upload", "content_base64": payload, "filename": "data.bin"},
        headers=CSRF,
    )
    assert bin_doc.status_code == 201, bin_doc.text


async def test_upload_requires_content(api: httpx.AsyncClient) -> None:
    kb_id = await _create_kb(api, "Empty KB")
    resp = await api.post(
        f"/api/knowledge-bases/{kb_id}/documents",
        json={"source_kind": "upload", "filename": "x.txt"},
        headers=CSRF,
    )
    assert resp.status_code == 422


async def test_reindex_returns_documents(api: httpx.AsyncClient) -> None:
    kb_id = await _create_kb(api, "Reindex KB")
    await api.post(
        f"/api/knowledge-bases/{kb_id}/documents",
        json={"source_kind": "url", "url": "https://example.com/a.txt"},
        headers=CSRF,
    )
    reindex = await api.post(f"/api/knowledge-bases/{kb_id}/reindex", headers=CSRF)
    assert reindex.status_code == 200
    assert len(reindex.json()["items"]) == 1
