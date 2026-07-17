"""P14 Phase 1 — asset library API tests: multipart upload + kind auto-detect,
list filters (kind/source/tags/name), download, metadata patch, dedupe by
content hash, delete (row + object), and RLS cross-tenant isolation."""

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_sdk import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}


@pytest.fixture
def object_store() -> InMemoryObjectStore:
    return InMemoryObjectStore()


@pytest.fixture
def ws_app(app_engine: AsyncEngine, object_store: InMemoryObjectStore) -> FastAPI:
    registry = PluginRegistry()
    registry.discover()
    return create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            object_store=object_store,
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="p14-test-secret-0123456789abcdef"),
    )


async def _register(app: FastAPI) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app)
    client = httpx.AsyncClient(transport=transport, base_url="http://test")
    register = await client.post(
        "/api/auth/register",
        json={
            "name": "Asset Tester",
            "email": f"assets-{uuid.uuid4().hex[:10]}@example.com",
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


async def _upload(
    api: httpx.AsyncClient,
    *,
    filename: str = "logo.png",
    content: bytes = b"\x89PNG\r\n\x1a\npixels",
    content_type: str = "image/png",
    data: dict[str, str] | None = None,
) -> httpx.Response:
    return await api.post(
        "/api/assets",
        files={"file": (filename, content, content_type)},
        data=data or {},
        headers=CSRF,
    )


async def test_upload_roundtrip_and_download(
    api: httpx.AsyncClient, object_store: InMemoryObjectStore
) -> None:
    created = await _upload(api, data={"name": "Brand Logo", "tags": "brand,logo"})
    assert created.status_code == 201, created.text
    asset = created.json()
    assert asset["name"] == "Brand Logo"
    assert asset["kind"] == "image"  # auto-detected from image/png
    assert asset["mime_type"] == "image/png"
    assert asset["size_bytes"] == len(b"\x89PNG\r\n\x1a\npixels")
    assert asset["source"] == "uploaded"  # no creating run
    assert asset["created_by_run_id"] is None
    assert asset["metadata"]["tags"] == ["brand", "logo"]

    # The bytes live one segment below the row's storage_key prefix.
    got = await api.get(f"/api/assets/{asset['id']}")
    assert got.status_code == 200

    download = await api.get(f"/api/assets/{asset['id']}/content")
    assert download.status_code == 200
    assert download.content == b"\x89PNG\r\n\x1a\npixels"
    assert download.headers["content-type"].startswith("image/png")
    assert "attachment" in download.headers["content-disposition"]


async def test_kind_autodetect_and_explicit(api: httpx.AsyncClient) -> None:
    audio = await _upload(api, filename="beat.mp3", content=b"ID3audio", content_type="audio/mpeg")
    assert audio.json()["kind"] == "audio"
    # `logo` is semantic — must be passed explicitly, never auto-detected.
    logo = await _upload(api, data={"kind": "logo"})
    assert logo.json()["kind"] == "logo"
    bad = await _upload(api, data={"kind": "sticker"})
    assert bad.status_code == 422


async def test_dedupe_by_content_hash(api: httpx.AsyncClient) -> None:
    first = await _upload(api, content=b"identical-bytes", data={"name": "one"})
    second = await _upload(api, content=b"identical-bytes", data={"name": "two"})
    assert first.status_code == 201 and second.status_code == 201
    # Same bytes → same asset row is returned, not a duplicate.
    assert first.json()["id"] == second.json()["id"]
    listed = await api.get("/api/assets")
    assert len({a["id"] for a in listed.json()["items"]}) == 1


async def test_list_filters(api: httpx.AsyncClient) -> None:
    await _upload(
        api,
        filename="a.png",
        content=b"img-a",
        content_type="image/png",
        data={"name": "Alpha", "tags": "brand"},
    )
    await _upload(
        api,
        filename="b.mp4",
        content=b"vid-b",
        content_type="video/mp4",
        data={"name": "Beta", "tags": "promo"},
    )

    images = await api.get("/api/assets", params={"kind": "image"})
    assert [a["name"] for a in images.json()["items"]] == ["Alpha"]

    tagged = await api.get("/api/assets", params={"tag": "promo"})
    assert [a["name"] for a in tagged.json()["items"]] == ["Beta"]

    by_name = await api.get("/api/assets", params={"q": "alph"})
    assert [a["name"] for a in by_name.json()["items"]] == ["Alpha"]

    uploaded = await api.get("/api/assets", params={"source": "uploaded"})
    assert len(uploaded.json()["items"]) == 2  # both are uploads
    generated = await api.get("/api/assets", params={"source": "generated"})
    assert generated.json()["items"] == []


async def test_patch_metadata(api: httpx.AsyncClient) -> None:
    asset = (await _upload(api, data={"name": "Draft"})).json()
    patched = await api.patch(
        f"/api/assets/{asset['id']}",
        json={"name": "Final", "metadata": {"language": "en"}},
        headers=CSRF,
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["name"] == "Final"
    assert body["metadata"] == {"language": "en"}


async def test_delete_removes_row_and_object(
    api: httpx.AsyncClient, object_store: InMemoryObjectStore
) -> None:
    asset = (await _upload(api)).json()
    assert any(k.startswith("ws/") and asset["id"] in k for k in object_store._bytes)

    deleted = await api.delete(f"/api/assets/{asset['id']}", headers=CSRF)
    assert deleted.status_code == 204
    assert (await api.get(f"/api/assets/{asset['id']}")).status_code == 404
    assert not any(asset["id"] in k for k in object_store._bytes)


async def test_missing_asset_is_404(api: httpx.AsyncClient) -> None:
    missing = await api.get(f"/api/assets/{uuid.uuid4()}")
    assert missing.status_code == 404
    assert (await api.get(f"/api/assets/{uuid.uuid4()}/content")).status_code == 404


async def test_cross_workspace_isolation(ws_app: FastAPI) -> None:
    a = await _register(ws_app)
    b = await _register(ws_app)
    try:
        created = await a.post(
            "/api/assets",
            files={"file": ("secret.png", b"tenant-a-bytes", "image/png")},
            data={"name": "A Secret"},
            headers=CSRF,
        )
        asset_id = created.json()["id"]
        # Workspace B cannot see, download, or delete A's asset (RLS-scoped).
        assert (await b.get("/api/assets")).json()["items"] == []
        assert (await b.get(f"/api/assets/{asset_id}")).status_code == 404
        assert (await b.get(f"/api/assets/{asset_id}/content")).status_code == 404
        assert (await b.delete(f"/api/assets/{asset_id}", headers=CSRF)).status_code == 404
        # A still sees it.
        assert (await a.get(f"/api/assets/{asset_id}")).status_code == 200
    finally:
        await a.aclose()
        await b.aclose()
