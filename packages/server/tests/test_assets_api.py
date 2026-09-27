"""P14 Phase 1 — asset library API tests: multipart upload + kind auto-detect,
list filters (kind/source/tags/name), download, metadata patch, dedupe by
content hash, delete (row + object), and RLS cross-tenant isolation."""

import uuid
from collections.abc import AsyncIterator
from typing import cast

import httpx
import pytest
from fastapi import FastAPI, UploadFile
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_kernel import PluginRegistry
from tamtree_server import assets_api
from tamtree_server.app import create_app
from tamtree_server.assets_api import _content_disposition, _read_capped
from tamtree_server.auth import AuthDeps
from tamtree_server.v1 import ApiError, V1Deps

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


# -- R2: download Content-Disposition survives arbitrary Unicode names --------


def test_content_disposition_ascii_unchanged() -> None:
    cd = _content_disposition("report.pdf")
    assert cd == "attachment; filename=\"report.pdf\"; filename*=UTF-8''report.pdf"


def test_content_disposition_strips_control_chars_no_injection() -> None:
    # CR/LF (and the rest of C0) are stripped, so a name can't inject a header.
    cd = _content_disposition('a\r\nSet-Cookie: x="evil".png')
    assert "\r" not in cd and "\n" not in cd
    # The stray quote is dropped from the ASCII fallback (stays a single token).
    assert cd.count('"') == 2


def test_content_disposition_unicode_is_encoded() -> None:
    # A CJK/emoji name has a percent-encoded RFC 5987 form and a safe ASCII
    # fallback, and the whole header is latin-1 encodable (never a 500).
    cd = _content_disposition("年度报告🎉.pdf")
    assert "filename*=UTF-8''" in cd and "%" in cd
    cd.encode("latin-1")  # would raise if any raw non-latin-1 leaked through


async def test_download_unicode_named_asset(api: httpx.AsyncClient) -> None:
    created = await _upload(api, filename="x.pdf", content=b"pdf", content_type="application/pdf")
    asset_id = created.json()["id"]
    patched = await api.patch(
        f"/api/assets/{asset_id}", json={"name": "年度报告🎉.pdf"}, headers=CSRF
    )
    assert patched.status_code == 200
    download = await api.get(f"/api/assets/{asset_id}/content")
    assert download.status_code == 200  # CJK/emoji name no longer 500s
    assert download.content == b"pdf"
    assert "filename*=UTF-8''" in download.headers["content-disposition"]


# -- R3: upload size cap (declared Content-Length + chunked running cap) -------


async def test_upload_rejects_oversize_declared_length(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(assets_api, "MAX_ASSET_BYTES", 8)
    resp = await _upload(api, content=b"way past the tiny cap")
    assert resp.status_code == 413


class _ChunkedUpload:
    """A minimal `UploadFile`-shaped stub whose `read` yields fixed chunks with
    no declared length, to exercise the chunked running cap directly (R3)."""

    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks

    async def read(self, size: int = -1) -> bytes:
        return self._chunks.pop(0) if self._chunks else b""


async def test_read_capped_aborts_over_limit() -> None:
    file = cast(UploadFile, _ChunkedUpload([b"aaaa", b"bbbb"]))
    with pytest.raises(ApiError) as excinfo:
        await _read_capped(file, cap=6)  # 8 bytes total > 6
    assert excinfo.value.status == 413


async def test_read_capped_happy_path() -> None:
    file = cast(UploadFile, _ChunkedUpload([b"aaaa", b"bbbb"]))
    assert await _read_capped(file, cap=100) == b"aaaabbbb"


# -- R5: the row DELETE commits before (and independently of) the object drop --


async def test_delete_row_durable_even_if_object_drop_fails(
    api: httpx.AsyncClient, object_store: InMemoryObjectStore
) -> None:
    asset = (await _upload(api)).json()

    async def boom(prefix: str) -> None:
        raise RuntimeError("store down")

    object_store.delete_prefix = boom  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="store down"):
        await api.delete(f"/api/assets/{asset['id']}", headers=CSRF)
    # The object drop failed, but the row DELETE already committed (R5 ordering).
    assert (await api.get(f"/api/assets/{asset['id']}")).status_code == 404


# -- T9.3: storage EntitlementGate at the upload boundary ---------------------


class _DenyStorageGate:
    """Stub control-plane gate for a SaaS plan at its storage cap: refuses the
    `assets.storage` feature, allows everything else."""

    async def check(self, workspace_id: str, feature: str) -> bool:
        return feature != "assets.storage"


def _app_with_gate(
    app_engine: AsyncEngine, object_store: InMemoryObjectStore, gate: object
) -> FastAPI:
    registry = PluginRegistry()
    registry.discover()
    registry.register_hook("entitlement_gate", gate)
    return create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            object_store=object_store,
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="p14-test-secret-0123456789abcdef"),
    )


async def test_storage_gate_denies_upload(
    app_engine: AsyncEngine, object_store: InMemoryObjectStore
) -> None:
    app = _app_with_gate(app_engine, object_store, _DenyStorageGate())
    client = await _register(app)
    try:
        resp = await _upload(client, data={"name": "Over Quota"})
        assert resp.status_code == 402, resp.text
        assert resp.json()["error"]["code"] == "storage_limit_reached"
        # Denied before any read: no row, no bytes.
        assert (await client.get("/api/assets")).json()["items"] == []
        assert object_store._bytes == {}
    finally:
        await client.aclose()


async def test_oss_default_gate_allows_upload(api: httpx.AsyncClient) -> None:
    # The discover()-default AllowAllEntitlementGate lets uploads through, so
    # single-tenant/OSS sees no behavior change.
    assert (await _upload(api)).status_code == 201


async def test_usage_summary_reports_storage_bytes(api: httpx.AsyncClient) -> None:
    # The storage meter the gate weighs against: a per-workspace SUM(size_bytes)
    # on the usage summary, and a dedupe hit does not double-count.
    assert (await api.get("/api/usage/summary")).json()["storage_bytes"] == 0
    await _upload(api, content=b"12345")  # 5 bytes
    await _upload(api, filename="b.png", content=b"6789")  # 4 bytes, distinct hash
    assert (await api.get("/api/usage/summary")).json()["storage_bytes"] == 9
    await _upload(api, content=b"12345")  # same bytes → dedupes, no double-count
    assert (await api.get("/api/usage/summary")).json()["storage_bytes"] == 9


# -- T9.4: presigned download URLs (setting-gated) ----------------------------


async def test_download_redirects_to_presigned_url_when_enabled(
    ws_app: FastAPI, object_store: InMemoryObjectStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    # With the setting on and a presign-capable store, the endpoint 302s to a
    # short-TTL URL instead of proxying bytes.
    async def fake_presign(key: str, *, expires_s: int, download_name: str) -> str:
        return f"https://s3.example/signed?k={key}&exp={expires_s}"

    monkeypatch.setattr(object_store, "presign_get", fake_presign, raising=False)
    # Lifespan doesn't run under ASGITransport, so app.state.settings is unset
    # and the endpoint falls back to Settings(), which reads this env flag.
    monkeypatch.setenv("TAMTREE_ASSET_PRESIGN", "true")
    client = await _register(ws_app)
    try:
        asset = (await _upload(client)).json()
        resp = await client.get(f"/api/assets/{asset['id']}/content", follow_redirects=False)
        assert resp.status_code == 302
        assert resp.headers["location"].startswith("https://s3.example/signed")
        assert "exp=300" in resp.headers["location"]  # default TTL
    finally:
        await client.aclose()


async def test_download_proxies_when_presign_disabled_by_default(
    api: httpx.AsyncClient,
) -> None:
    # Default (setting off / in-memory store returns None): the current
    # proxy-stream path is unchanged.
    asset = (await _upload(api)).json()
    resp = await api.get(f"/api/assets/{asset['id']}/content", follow_redirects=False)
    assert resp.status_code == 200
    assert resp.content == b"\x89PNG\r\n\x1a\npixels"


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
