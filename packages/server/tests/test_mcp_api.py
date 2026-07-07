"""P5.5 MCP studio API + idempotency store tests."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import PluginRegistry
from tamtree_sdk.ids import uuid7
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.credentials import configure as configure_credentials
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.idempotency import PostgresIdempotencyStore
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}
ROOT_KEY = b"\x01" * 32
PUBLIC_URL = "http://test.local"


@pytest.fixture
def crypto() -> EnvelopeCrypto:
    return EnvelopeCrypto(ROOT_KEY)


@pytest.fixture
def tools_app(
    crypto: EnvelopeCrypto, app_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> FastAPI:
    monkeypatch.setenv("TAMTREE_PUBLIC_URL", PUBLIC_URL)
    configure_credentials(engine=app_engine, crypto=crypto)
    registry = PluginRegistry()
    registry.discover()
    return create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            crypto=crypto,
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="mcp-test-secret-0123456789abcd"),
        cors_origin=PUBLIC_URL,
    )


async def _seed_echo_tool(conn: Any, *, workspace_id: str, server_id: str, url: str) -> None:
    await conn.execute(
        text(
            "INSERT INTO tools ("
            " id, workspace_id, name, description, kind, mcp_server_id,"
            " mcp_tool_name, side_effecting, endpoint, entrypoint, review_status"
            ") VALUES ("
            " :id, :workspace_id, 'echo', 'Echo tool', 'mcp_external', :server_id,"
            " 'echo', false, :url, 'echo', 'approved'"
            ")"
        ),
        {"id": str(uuid7()), "workspace_id": workspace_id, "server_id": server_id, "url": url},
    )


@pytest.fixture
async def api(
    tools_app: FastAPI, app_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[httpx.AsyncClient, str]]:
    import tamtree_server.tools_api as tools_api

    async def _sync(
        conn: Any,
        *,
        workspace_id: str,
        server_id: str,
        url: str,
        **kwargs: Any,
    ) -> dict[str, int]:
        del kwargs
        await _seed_echo_tool(conn, workspace_id=workspace_id, server_id=server_id, url=url)
        await conn.execute(
            text(
                "UPDATE mcp_servers SET status = 'healthy',"
                " last_sync_at = now(), updated_at = now()"
                " WHERE id = :id"
            ),
            {"id": server_id},
        )
        return {"created": 1, "updated": 0, "pending_review": 0, "total": 1}

    monkeypatch.setattr(tools_api, "sync_mcp_server", _sync)
    transport = httpx.ASGITransport(app=tools_app)
    async with httpx.AsyncClient(transport=transport, base_url=PUBLIC_URL) as http:
        reg = await http.post(
            "/api/auth/register",
            json={
                "name": "MCP Tester",
                "email": f"mcp-{uuid.uuid4().hex[:10]}@example.com",
                "password": "long-enough-password",
            },
            headers=CSRF,
        )
        reg.raise_for_status()
        workspace_id = reg.json()["workspace_id"]
        tools_app.state.v1.workspace_id = workspace_id
        yield http, workspace_id


@pytest.mark.asyncio
async def test_register_mcp_server_rejects_http(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    response = await client.post(
        "/api/mcp-servers",
        json={"name": "Bad", "url": "http://insecure.test/mcp"},
        headers=CSRF,
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_and_list_mcp_tools(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    created = await client.post(
        "/api/mcp-servers",
        json={"name": "Fixture", "url": "https://fixture.test/mcp"},
        headers=CSRF,
    )
    created.raise_for_status()
    body = created.json()
    assert body["status"] == "healthy"
    tools = (await client.get("/api/tools")).json()["items"]
    assert any(item["name"] == "echo" for item in tools)


@pytest.mark.asyncio
async def test_postgres_idempotency_store(app_engine: AsyncEngine) -> None:
    workspace_id = str(uuid.uuid4())
    async with app_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, 'MCP test', :slug)"),
            {"id": workspace_id, "slug": f"mcp-{workspace_id[:8]}"},
        )
    store = PostgresIdempotencyStore(app_engine, workspace_id=workspace_id)
    assert await store.get("missing") is None
    await store.put("run1:t1", {"status": "sent"}, 3600)
    assert await store.get("run1:t1") == {"status": "sent"}
