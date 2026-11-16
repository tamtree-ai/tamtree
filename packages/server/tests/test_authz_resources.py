"""authz-framework A5: every path parameter is classified, and under a
resource-scoped policy the route gate decides from the target's project.

The pure half checks the tables against the mounted app: `PATH_PARAMS` and the
path parameters of every `/api` and `/v1` route are in bijection, so a new
route with a new parameter fails here before it can reach the gate
unclassified. The integration half runs `OneProjectPolicy`: a member limited
to project A reaches A's flow, gets 404 for B's (its existence does not leak),
and is refused a listing until A6 adds the project filter.
"""

import re
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_kernel import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.authz import PATH_PARAMS, RESOURCE_TYPES
from tamtree_server.permissions import CATALOGUE
from tamtree_server.v1 import V1Deps

from .authz_fakes import OneProjectPolicy

CSRF = {"X-Tamtree-Client": "studio"}

FLOW_DEFINITION: dict[str, Any] = {
    "flow_type": "pipeline",
    "nodes": [{"id": "start", "type": "tamtree.manual_trigger", "position": [0.0, 0.0]}],
    "connections": [],
    "nodes_in_order": ["start"],
}


def _mounted_routes(app: FastAPI) -> list[APIRoute]:
    routes: list[APIRoute] = []
    for route in app.routes:
        if isinstance(route, APIRoute):
            routes.append(route)
        elif hasattr(route, "original_router"):  # FastAPI _IncludedRouter
            routes.extend(r for r in route.original_router.routes if isinstance(r, APIRoute))
    return [r for r in routes if r.path_format.startswith(("/api", "/v1"))]


def test_path_params_and_mounted_routes_are_in_bijection() -> None:
    mounted = {
        name
        for route in _mounted_routes(create_app())
        for name in re.findall(r"\{(\w+)", route.path_format)
    }
    assert not mounted - PATH_PARAMS.keys(), "unclassified path parameters"
    assert not PATH_PARAMS.keys() - mounted, "stale PATH_PARAMS entries"


def test_every_resource_type_is_registered_and_reads_a_known_permission() -> None:
    named = {t for t in PATH_PARAMS.values() if t is not None}
    assert named == RESOURCE_TYPES.keys()
    for rtype in RESOURCE_TYPES.values():
        assert rtype.read in CATALOGUE, rtype


def test_project_bearing_types_are_flows_and_what_hangs_off_them() -> None:
    # AD2: flows and runs, and every type reached through them.
    assert {n for n, t in RESOURCE_TYPES.items() if t.project_bearing} == {
        "flow",
        "folder",
        "project",
        "run",
        "conversation",
        "change_proposal",
        "widget",
        "trigger",
        "eval_suite",
        "guardrail_event",
        "tool",
        "asset",
    }
    for shared in ("agent", "credential", "knowledge_base"):
        assert not RESOURCE_TYPES[shared].project_bearing


# -- under a resource-scoped policy ---------------------------------------------


@pytest.fixture
def policy() -> OneProjectPolicy:
    return OneProjectPolicy()


@pytest.fixture
def scoped_app(
    engine_role_engine: AsyncEngine, app_engine: AsyncEngine, policy: OneProjectPolicy
) -> FastAPI:
    registry = PluginRegistry()
    registry.discover()
    registry.register_hook("authorization_policy", policy)
    return create_app(
        V1Deps(
            db=engine_role_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            object_store=InMemoryObjectStore(),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="authz-res-secret-0123456789abcdef"),
    )


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _email(tag: str) -> str:
    return f"res-{tag}-{uuid.uuid4().hex[:10]}@example.com"


async def _post(client: httpx.AsyncClient, path: str, body: dict[str, Any]) -> dict[str, Any]:
    response = await client.post(path, json=body, headers=CSRF)
    assert response.status_code == 201, response.text
    out: dict[str, Any] = response.json()
    return out


async def _filed_flow(owner: httpx.AsyncClient, project_id: str, name: str) -> str:
    folder = await _post(owner, "/api/folders", {"name": name, "project_id": project_id})
    flow = await _post(owner, "/api/flows", {"name": name, "definition": FLOW_DEFINITION})
    filed = await owner.put(
        f"/api/flows/{flow['id']}/organization",
        json={"folder_id": folder["id"], "tag_ids": []},
        headers=CSRF,
    )
    assert filed.status_code == 200, filed.text
    return str(flow["id"])


@pytest.fixture
async def scoped(scoped_app: FastAPI, policy: OneProjectPolicy) -> AsyncIterator[dict[str, Any]]:
    async with _client(scoped_app) as owner, _client(scoped_app) as member:
        await _post(
            owner,
            "/api/auth/register",
            {"name": "Owner", "email": _email("owner"), "password": "correct horse ok"},
        )
        project_a = await _post(owner, "/api/projects", {"name": "A"})
        project_b = await _post(owner, "/api/projects", {"name": "B"})
        flow_a = await _filed_flow(owner, project_a["id"], "a")
        flow_b = await _filed_flow(owner, project_b["id"], "b")
        unfiled = await _post(owner, "/api/flows", {"name": "u", "definition": FLOW_DEFINITION})

        email = _email("member")
        invite = await _post(owner, "/api/workspaces/invites", {"email": email, "role": "editor"})
        me = await _post(
            member,
            "/api/auth/register",
            {
                "name": "Member",
                "email": email,
                "password": "correct horse ok",
                "invite_token": invite["token"],
            },
        )
        policy.user_id = me["id"]
        policy.project_id = project_a["id"]
        yield {
            "owner": owner,
            "member": member,
            "member_id": me["id"],
            "flow_a": flow_a,
            "flow_b": flow_b,
            "unfiled": unfiled["id"],
        }


async def test_a_project_member_reaches_their_project_only(scoped: dict[str, Any]) -> None:
    member: httpx.AsyncClient = scoped["member"]
    seen = await member.get(f"/api/flows/{scoped['flow_a']}")
    assert seen.status_code == 200, seen.text
    for hidden in (scoped["flow_b"], scoped["unfiled"], str(uuid.uuid4()), "not-a-uuid"):
        response = await member.get(f"/api/flows/{hidden}")
        assert response.status_code == 404, (hidden, response.text)


async def test_a_project_member_cannot_act_beyond_their_grants(scoped: dict[str, Any]) -> None:
    member: httpx.AsyncClient = scoped["member"]
    # The member holds `write:flows` on A only. B's flow is not even readable
    # to them, so the delete answers 404 (not 403) and changes nothing.
    gone = await member.delete(f"/api/flows/{scoped['flow_b']}", headers=CSRF)
    assert gone.status_code == 404, gone.text
    still = await scoped["owner"].get(f"/api/flows/{scoped['flow_b']}")
    assert still.status_code == 200


async def test_listings_are_refused_until_the_project_filter_lands(
    scoped: dict[str, Any],
) -> None:
    # A6 adds the listing filter; until then a partial holder is refused
    # rather than shown every project's flows.
    listed = await scoped["member"].get("/api/flows")
    assert listed.status_code == 403, listed.text


async def test_the_owner_is_unaffected(scoped: dict[str, Any]) -> None:
    owner: httpx.AsyncClient = scoped["owner"]
    assert (await owner.get("/api/flows")).status_code == 200
    for flow_id in (scoped["flow_a"], scoped["flow_b"], scoped["unfiled"]):
        assert (await owner.get(f"/api/flows/{flow_id}")).status_code == 200


async def test_none_is_accepted_under_a_resource_scoped_policy(scoped: dict[str, Any]) -> None:
    owner: httpx.AsyncClient = scoped["owner"]
    changed = await owner.patch(
        f"/api/workspaces/members/{scoped['member_id']}", json={"role": "none"}, headers=CSRF
    )
    assert changed.status_code == 200, changed.text
    members = (await owner.get("/api/workspaces/members")).json()["items"]
    assert {m["role"] for m in members if m["user_id"] == scoped["member_id"]} == {"none"}
