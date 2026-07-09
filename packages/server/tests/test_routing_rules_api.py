"""P6.6 routing-rules API tests — upsert/list/delete, tier + profile-name
validation, and RLS keeping one workspace's rules invisible to another."""

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_sdk import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}


@pytest.fixture
def ws_app(app_engine: AsyncEngine) -> FastAPI:
    registry = PluginRegistry()
    registry.discover()
    return create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            object_store=InMemoryObjectStore(),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="p6-test-secret-0123456789abcdef"),
    )


async def _register(app: FastAPI) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app)
    client = httpx.AsyncClient(transport=transport, base_url="http://test")
    register = await client.post(
        "/api/auth/register",
        json={
            "name": "Route Tester",
            "email": f"route-{uuid.uuid4().hex[:10]}@example.com",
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


async def _workspace_id(api: httpx.AsyncClient, admin_engine: AsyncEngine) -> str:
    resp = await api.post(
        "/api/end-users",
        json={"channel": "widget", "external_id": f"v-{uuid.uuid4().hex[:8]}"},
        headers=CSRF,
    )
    assert resp.status_code == 201, resp.text
    async with admin_engine.begin() as conn:
        return str(
            (
                await conn.execute(
                    text("SELECT workspace_id FROM end_users WHERE id = :id"),
                    {"id": resp.json()["id"]},
                )
            ).scalar_one()
        )


async def _seed_profile(admin_engine: AsyncEngine, workspace_id: str, name: str) -> None:
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO model_profiles (workspace_id, name, provider, model)"
                " VALUES (:ws, :name, 'fake', 'fakemodel')"
            ),
            {"ws": workspace_id, "name": name},
        )


async def test_upsert_list_and_delete(api: httpx.AsyncClient, admin_engine: AsyncEngine) -> None:
    ws = await _workspace_id(api, admin_engine)
    await _seed_profile(admin_engine, ws, "cheap")
    await _seed_profile(admin_engine, ws, "smart")

    created = await api.put(
        "/api/routing-rules/balanced",
        json={"profile_names": ["cheap", "smart"]},
        headers=CSRF,
    )
    assert created.status_code == 200, created.text
    assert created.json()["profile_names"] == ["cheap", "smart"]

    # Upsert replaces the ordered list for the tier.
    updated = await api.put(
        "/api/routing-rules/balanced",
        json={"profile_names": ["smart", "cheap"]},
        headers=CSRF,
    )
    assert updated.json()["profile_names"] == ["smart", "cheap"]

    listed = await api.get("/api/routing-rules")
    assert [r["tier"] for r in listed.json()["items"]] == ["balanced"]

    assert (await api.delete("/api/routing-rules/balanced", headers=CSRF)).status_code == 204
    assert (await api.delete("/api/routing-rules/balanced", headers=CSRF)).status_code == 404
    assert (await api.get("/api/routing-rules")).json()["items"] == []


async def test_rejects_unknown_tier_and_profile(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    await _workspace_id(api, admin_engine)
    bad_tier = await api.put(
        "/api/routing-rules/turbo", json={"profile_names": []}, headers=CSRF
    )
    assert bad_tier.status_code == 422
    assert bad_tier.json()["error"]["code"] == "invalid_tier"

    bad_profile = await api.put(
        "/api/routing-rules/fast", json={"profile_names": ["ghost"]}, headers=CSRF
    )
    assert bad_profile.status_code == 422
    assert bad_profile.json()["error"]["code"] == "unknown_profile"


async def test_empty_profile_list_is_allowed(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    await _workspace_id(api, admin_engine)
    resp = await api.put("/api/routing-rules/deep", json={"profile_names": []}, headers=CSRF)
    assert resp.status_code == 200
    assert resp.json()["profile_names"] == []


async def test_cross_tenant_isolation(ws_app: FastAPI, admin_engine: AsyncEngine) -> None:
    client_a = await _register(ws_app)
    client_b = await _register(ws_app)
    try:
        ws_a = await _workspace_id(client_a, admin_engine)
        await _seed_profile(admin_engine, ws_a, "cheap")
        created = await client_a.put(
            "/api/routing-rules/fast", json={"profile_names": ["cheap"]}, headers=CSRF
        )
        assert created.status_code == 200
        # B sees none of A's rules and cannot delete them.
        assert (await client_b.get("/api/routing-rules")).json()["items"] == []
        assert (await client_b.delete("/api/routing-rules/fast", headers=CSRF)).status_code == 404
    finally:
        await client_a.aclose()
        await client_b.aclose()
