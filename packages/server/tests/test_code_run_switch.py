"""CE15: who may switch `code_run` on — the workspace admin's "Agents may run
code" setting, the agents API's save-time refusal, and the picker's status."""

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_kernel import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.builtin_tools import CODE_RUN_NO_RUNTIME, CODE_RUN_OFF
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}


def _app(app_engine: AsyncEngine) -> FastAPI:
    return create_app(
        V1Deps(
            db=app_engine,
            registry=PluginRegistry(),
            workspace_id=str(uuid.uuid4()),
            object_store=InMemoryObjectStore(),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="code-run-test-secret-0123456789ab"),
    )


@pytest.fixture
async def owner(app_engine: AsyncEngine) -> AsyncIterator[tuple[httpx.AsyncClient, str]]:
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=_app(app_engine)), base_url="http://test"
    )
    register = await client.post(
        "/api/auth/register",
        json={
            "name": "Code Run Owner",
            "email": f"cr-{uuid.uuid4().hex[:10]}@example.com",
            "password": "correct horse ok",
        },
        headers=CSRF,
    )
    assert register.status_code == 201, register.text
    yield client, str(register.json()["workspace_id"])
    await client.aclose()


async def _status(client: httpx.AsyncClient) -> dict[str, object]:
    rows = (await client.get("/api/agents/builtin-tools")).json()
    return next(row for row in rows if row["id"] == "code_run")


_CODE_AGENT = {
    "name": "Analyst",
    "builtin_tools": [{"id": "code_run", "approval": "after_untrusted_content"}],
}


async def test_code_run_is_off_until_an_admin_allows_it(
    owner: tuple[httpx.AsyncClient, str], admin_engine: AsyncEngine
) -> None:
    client, workspace_id = owner
    assert (await client.get("/api/workspaces")).json()["agents_may_run_code"] is False
    assert await _status(client) == {"id": "code_run", "available": False, "hint": CODE_RUN_OFF}
    refused = await client.post("/api/agents", json=_CODE_AGENT, headers=CSRF)
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "code_run_not_allowed"

    allowed = await client.patch(
        "/api/workspaces", json={"agents_may_run_code": True}, headers=CSRF
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["agents_may_run_code"] is True
    assert (await _status(client))["available"] is True
    created = await client.post("/api/agents", json=_CODE_AGENT, headers=CSRF)
    assert created.status_code == 201, created.text
    assert created.json()["builtin_tools"] == [
        {"id": "code_run", "allow_autonomous": False, "approval": "after_untrusted_content"}
    ]

    # Who allowed it is on the audit log.
    async with admin_engine.begin() as conn:
        audited = (
            await conn.execute(
                text(
                    "SELECT metadata FROM audit_log WHERE workspace_id = :ws"
                    " AND action = 'workspace.update' ORDER BY created_at DESC LIMIT 1"
                ),
                {"ws": workspace_id},
            )
        ).scalar_one()
    assert audited == {"agents_may_run_code": True}


async def test_an_agent_with_code_run_stays_saveable_after_the_switch_goes_off(
    owner: tuple[httpx.AsyncClient, str],
) -> None:
    client, _ = owner
    await client.patch("/api/workspaces", json={"agents_may_run_code": True}, headers=CSRF)
    agent = (await client.post("/api/agents", json=_CODE_AGENT, headers=CSRF)).json()
    await client.patch("/api/workspaces", json={"agents_may_run_code": False}, headers=CSRF)
    patched = await client.patch(
        f"/api/agents/{agent['id']}",
        json={"instructions": "Check the sums.", "builtin_tools": _CODE_AGENT["builtin_tools"]},
        headers=CSRF,
    )
    assert patched.status_code == 200, patched.text


async def test_hosted_has_no_code_runtime(
    owner: tuple[httpx.AsyncClient, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _ = owner
    await client.patch("/api/workspaces", json={"agents_may_run_code": True}, headers=CSRF)
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "hosted")
    assert (await _status(client))["hint"] == CODE_RUN_NO_RUNTIME
    refused = await client.post("/api/agents", json=_CODE_AGENT, headers=CSRF)
    assert refused.status_code == 422


async def test_approval_belongs_to_code_run_only(owner: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = owner
    response = await client.post(
        "/api/agents",
        json={"name": "Reader", "builtin_tools": [{"id": "web_fetch", "approval": "never"}]},
        headers=CSRF,
    )
    assert response.status_code == 422
