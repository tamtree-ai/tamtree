"""P6.3 vector-store inventory endpoint (`GET /api/vector-stores`)."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_kernel import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.credentials import configure as configure_credentials
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.pgvector_adapter import configure as configure_pgvector
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}
ROOT_KEY = b"\x01" * 32
PUBLIC_URL = "http://test.local"


@pytest.fixture
def crypto() -> EnvelopeCrypto:
    return EnvelopeCrypto(ROOT_KEY)


@pytest.fixture
def stores_app(
    crypto: EnvelopeCrypto, app_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> FastAPI:
    monkeypatch.setenv("TAMTREE_PUBLIC_URL", PUBLIC_URL)
    configure_credentials(engine=app_engine, crypto=crypto)
    # pgvector registers only when configured before discover() (mirrors boot).
    configure_pgvector(engine=app_engine)
    registry = PluginRegistry()
    registry.discover()
    return create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            crypto=crypto,
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="stores-test-secret-0123456789ab"),
        cors_origin=PUBLIC_URL,
    )


@pytest.fixture
async def api(stores_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=stores_app)
    async with httpx.AsyncClient(transport=transport, base_url=PUBLIC_URL) as http:
        reg = await http.post(
            "/api/auth/register",
            json={
                "name": "Store Tester",
                "email": f"stores-{uuid.uuid4().hex[:10]}@example.com",
                "password": "long-enough-password",
            },
            headers=CSRF,
        )
        reg.raise_for_status()
        stores_app.state.v1.workspace_id = reg.json()["workspace_id"]
        yield http


@pytest.mark.asyncio
async def test_lists_pgvector_with_capabilities(api: httpx.AsyncClient) -> None:
    items = (await api.get("/api/vector-stores")).json()["items"]
    by_name = {item["name"]: item for item in items}
    assert "pgvector" in by_name
    # pgvector fuses hybrid in SQL and has a native tsvector keyword path.
    assert by_name["pgvector"] == {
        "name": "pgvector",
        "native_hybrid": True,
        "native_keyword": True,
    }


@pytest.mark.asyncio
async def test_requires_workspace(stores_app: FastAPI) -> None:
    # A fresh client with no session cookie is unauthenticated (§11.1 401).
    transport = httpx.ASGITransport(app=stores_app)
    async with httpx.AsyncClient(transport=transport, base_url=PUBLIC_URL) as anon:
        assert (await anon.get("/api/vector-stores")).status_code == 401
