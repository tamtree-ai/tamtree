"""P-AGENTS.3 accept: a crew flow may reference a standalone agent by
`agent_id`, validated at every definition entry point (draft save, publish).

Unknown or foreign-workspace ids reject with 409 (RLS makes a cross-tenant
agent invisible → not-found, never a leak); publish re-checks so an agent
deleted after the draft was saved cannot slip through. The app runs on the
`tamtree_engine` role, proving the migration-0014 SELECT grant that lets the
flow path read `agents`.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Any, ClassVar

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import NodeManifest, PluginRegistry
from tamtree_sdk.groups import GROUP_NODES
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}


class AgentRootNode:
    # Registered under the real `tamtree.agent` type so §17.10 crew validation
    # recognizes the crew lead (Task 1.2) — a minimal Agent stand-in.
    manifest: ClassVar[NodeManifest] = NodeManifest.model_validate(
        {
            "name": "tamtree.agent",
            "display_name": "Agent",
            "description": "crew root",
            "category": "AI",
            "kind": "ai_root",
            "inputs": [],
            "outputs": [{"name": "main"}],
            "params": [{"name": "agent_id", "label": "Agent", "type": "string", "default": ""}],
        }
    )

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        raise NotImplementedError


def _crew_definition(agent_id: str) -> dict[str, Any]:
    return {
        "flow_type": "crew",
        "nodes": [
            {
                "id": "lead",
                "type": "tamtree.agent",
                "position": [0.0, 0.0],
                "params": {"agent_id": agent_id},
            }
        ],
        "connections": [],
        "nodes_in_order": ["lead"],
    }


@pytest.fixture
def ws_app(engine_role_engine: AsyncEngine, app_engine: AsyncEngine) -> FastAPI:
    registry = PluginRegistry()
    root = AgentRootNode()
    registry.register(GROUP_NODES, root.manifest.name, root, plugin="test-plugin")
    return create_app(
        V1Deps(db=engine_role_engine, registry=registry, workspace_id=str(uuid.uuid4())),
        auth=AuthDeps(db=app_engine, jwt_secret="pagents-test-secret-0123456789ab"),
    )


@pytest.fixture
async def api(ws_app: FastAPI) -> AsyncIterator[tuple[httpx.AsyncClient, str]]:
    transport = httpx.ASGITransport(app=ws_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        register = await client.post(
            "/api/auth/register",
            json={
                "name": "Attach Tester",
                "email": f"pa-{uuid.uuid4().hex[:10]}@example.com",
                "password": "correct horse ok",
            },
            headers=CSRF,
        )
        assert register.status_code == 201, register.text
        yield client, str(register.json()["workspace_id"])


async def _seed_agent(
    admin_engine: AsyncEngine, workspace_id: str, *, name: str = "Support Lead"
) -> str:
    """Insert an agent + active version directly; returns the agent id."""
    agent_id, version_id = str(uuid.uuid4()), str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO agents (id, workspace_id, name) VALUES (:id, :ws, :name)"),
            {"id": agent_id, "ws": workspace_id, "name": name},
        )
        await conn.execute(
            text(
                "INSERT INTO agent_versions (id, workspace_id, agent_id, version, instructions)"
                " VALUES (:id, :ws, :aid, 1, 'Help customers.')"
            ),
            {"id": version_id, "ws": workspace_id, "aid": agent_id},
        )
        await conn.execute(
            text("UPDATE agents SET active_version_id = :vid WHERE id = :id"),
            {"vid": version_id, "id": agent_id},
        )
    return agent_id


async def _post_flow(client: httpx.AsyncClient, name: str, agent_id: str) -> httpx.Response:
    return await client.post(
        "/api/flows",
        json={"name": name, "flow_type": "crew", "definition": _crew_definition(agent_id)},
        headers=CSRF,
    )


async def test_valid_agent_reference_saves(
    api: tuple[httpx.AsyncClient, str], admin_engine: AsyncEngine
) -> None:
    client, workspace_id = api
    agent_id = await _seed_agent(admin_engine, workspace_id)
    created = await _post_flow(client, "crew with agent", agent_id)
    assert created.status_code == 201, created.text


async def test_unknown_agent_rejected(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    created = await _post_flow(client, "crew missing agent", str(uuid.uuid4()))
    assert created.status_code == 409, created.text
    assert "not found" in created.json()["error"]["message"]


async def test_foreign_workspace_agent_is_invisible(
    api: tuple[httpx.AsyncClient, str], admin_engine: AsyncEngine
) -> None:
    client, _ = api
    foreign_ws = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, 'other', :slug)"),
            {"id": foreign_ws, "slug": f"other-{foreign_ws[:8]}"},
        )
    agent_id = await _seed_agent(admin_engine, foreign_ws, name="Foreign Lead")
    created = await _post_flow(client, "crew with foreign agent", agent_id)
    assert created.status_code == 409, created.text
    assert "not found" in created.json()["error"]["message"]


async def test_publish_recheck_catches_deleted_agent(
    api: tuple[httpx.AsyncClient, str], admin_engine: AsyncEngine
) -> None:
    """An agent that existed at draft save but was deleted afterwards must
    not publish (the gate re-runs at publish time)."""
    client, workspace_id = api
    agent_id = await _seed_agent(admin_engine, workspace_id)
    created = await _post_flow(client, "crew that loses its agent", agent_id)
    assert created.status_code == 201, created.text
    flow_id = created.json()["id"]

    async with admin_engine.begin() as conn:
        await conn.execute(text("DELETE FROM agents WHERE id = :id"), {"id": agent_id})

    published = await client.post(f"/api/flows/{flow_id}/publish", headers=CSRF)
    assert published.status_code == 409, published.text
    assert "not found" in published.json()["error"]["message"]
