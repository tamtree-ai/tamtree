"""search-box S2: `GET /api/search` over the trigger-maintained index.

The HTTP tests write through the real API and search as the studio's login,
so they cover the runtime role's grants as well as the query. The access
tests call `run_search` with hand-built grants, because the core policy
grants every member the whole workspace and per-project grants only come
from an enterprise policy.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_kernel import PluginRegistry
from tamtree_kernel.hooks import Grants, WorkspaceContext
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.authz import Authz
from tamtree_server.search_api import RUN_KIND, SearchGroup, run_search
from tamtree_server.search_index import SEARCH_KINDS
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}

DEFINITION: dict[str, Any] = {
    "flow_type": "pipeline",
    "nodes": [{"id": "start", "type": "tamtree.manual_trigger", "position": [0.0, 0.0]}],
    "connections": [],
    "nodes_in_order": ["start"],
}


@pytest.fixture(scope="module")
def registry() -> PluginRegistry:
    reg = PluginRegistry()
    reg.discover()
    return reg


@pytest.fixture
def ws_app(
    engine_role_engine: AsyncEngine, app_engine: AsyncEngine, registry: PluginRegistry
) -> FastAPI:
    return create_app(
        V1Deps(
            db=engine_role_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            object_store=InMemoryObjectStore(),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="search-test-secret-0123456789abcd"),
    )


async def _register(app: FastAPI) -> tuple[httpx.AsyncClient, str]:
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    register = await client.post(
        "/api/auth/register",
        json={
            "name": "Searcher",
            "email": f"search-{uuid.uuid4().hex[:10]}@example.com",
            "password": "correct horse ok",
        },
        headers=CSRF,
    )
    assert register.status_code == 201, register.text
    return client, str(register.json()["workspace_id"])


@pytest.fixture
async def api(ws_app: FastAPI) -> AsyncIterator[tuple[httpx.AsyncClient, str]]:
    client, workspace_id = await _register(ws_app)
    yield client, workspace_id
    await client.aclose()


async def _flow(client: httpx.AsyncClient, name: str, description: str = "") -> str:
    created = await client.post(
        "/api/flows",
        json={"name": name, "description": description, "definition": DEFINITION},
        headers=CSRF,
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


async def _search(client: httpx.AsyncClient, **params: Any) -> dict[str, Any]:
    response = await client.get("/api/search", params=params)
    assert response.status_code == 200, response.text
    return dict(response.json())


def _group(body: dict[str, Any], kind: str) -> dict[str, Any] | None:
    return next((g for g in body["groups"] if g["kind"] == kind), None)


def _titles(body: dict[str, Any], kind: str = "flow") -> list[str]:
    group = _group(body, kind)
    return [] if group is None else [item["title"] for item in group["items"]]


# -- ranking, typos, prefixes, snippets ---------------------------------------


async def test_exact_title_ranks_first_then_prefix_then_body(
    api: tuple[httpx.AsyncClient, str],
) -> None:
    client, _ = api
    await _flow(client, "Weekly report", "Collects every invoice from the inbox")
    await _flow(client, "Invoice triage")
    await _flow(client, "Invoice")

    body = await _search(client, q="invoice")
    titles = _titles(body)
    assert titles[:2] == ["Invoice", "Invoice triage"]
    assert "Weekly report" in titles
    group = _group(body, "flow")
    assert group is not None and group["label"] == "Workflows" and group["total"] == 3
    report = next(i for i in group["items"] if i["title"] == "Weekly report")
    assert "<mark>invoice</mark>" in report["snippet_html"]
    assert isinstance(body["took_ms"], int)


async def test_typo_and_half_typed_words_match(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    await _flow(client, "Invoice triage")
    assert _titles(await _search(client, q="invoce")) == ["Invoice triage"]
    assert _titles(await _search(client, q="invo tri")) == ["Invoice triage"]
    assert _titles(await _search(client, q="payroll")) == []


async def test_stemming_applies_to_the_body(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    await _flow(client, "Finance desk", "Sends the reports to finance")
    assert _titles(await _search(client, q="sending")) == ["Finance desk"]


async def test_snippet_is_escaped_and_only_marks(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    await _flow(client, "Desk", 'Before <img src=x onerror="alert(1)"> the invoices & receipts')
    [item] = _group(await _search(client, q="invoices"), "flow")["items"]  # type: ignore[index]
    snippet = item["snippet_html"]
    assert "<mark>invoices</mark>" in snippet
    assert "<img" not in snippet
    without_marks = snippet.replace("<mark>", "").replace("</mark>", "")
    assert "<" not in without_marks and ">" not in without_marks.replace("&gt;", "")


async def test_per_kind_limit_reports_the_total(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    for n in range(7):
        await _flow(client, f"Report {n}")
    group = _group(await _search(client, q="report"), "flow")
    assert group is not None and group["total"] == 7 and len(group["items"]) == 5
    group = _group(await _search(client, q="report", limit=2), "flow")
    assert group is not None and len(group["items"]) == 2


async def test_query_syntax_never_errors(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    await _flow(client, "Invoice triage")
    for q in ["", "   ", "_", "!!", "a & b | !c", "inv:*", "'\"", "%", "\\", "(((", "the"]:
        body = await _search(client, q=q)
        assert isinstance(body["groups"], list), q
    assert (await _search(client, q=""))["groups"] == []


async def test_kinds_filter_and_unknown_kind(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    await _flow(client, "Invoice triage")
    assert _titles(await _search(client, q="invoice", kinds="agent,skill")) == []
    assert _titles(await _search(client, q="invoice", kinds="flow")) == ["Invoice triage"]
    # Credentials are not an indexed kind, so asking for them is refused rather
    # than silently answered.
    refused = await client.get("/api/search", params={"q": "x", "kinds": "credential"})
    assert refused.status_code == 422


async def test_another_workspace_is_never_returned(ws_app: FastAPI) -> None:
    mine, _ = await _register(ws_app)
    theirs, _ = await _register(ws_app)
    try:
        await _flow(theirs, "Invoice triage")
        assert _titles(await _search(mine, q="invoice")) == []
        assert _titles(await _search(theirs, q="invoice")) == ["Invoice triage"]
    finally:
        await mine.aclose()
        await theirs.aclose()


# -- runs by id ----------------------------------------------------------------


async def _run(admin_engine: AsyncEngine, workspace_id: str, flow_id: str) -> str:
    run_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status, trigger_type,"
                " started_at, completed_at)"
                " VALUES (:id, :ws, :flow, 1, 'failed', 'api', now(), now() + interval '2 s')"
            ),
            {"id": run_id, "ws": workspace_id, "flow": flow_id},
        )
    return run_id


async def test_run_found_by_id_prefix(
    api: tuple[httpx.AsyncClient, str], admin_engine: AsyncEngine
) -> None:
    client, workspace_id = api
    flow_id = await _flow(client, "Invoice triage")
    run_id = await _run(admin_engine, workspace_id, flow_id)

    for q in (run_id[:8], run_id, run_id.upper()):
        group = _group(await _search(client, q=q), RUN_KIND)
        assert group is not None, q
        [hit] = group["items"]
        assert hit["id"] == run_id
        assert hit["url"] == f"/runs/{run_id}"
        assert hit["title"] == f"Invoice triage · run {run_id[:8]}"
        assert hit["meta"]["status"] == "failed"
        assert hit["meta"]["duration_ms"] == 2000

    assert _group(await _search(client, q=run_id[:7]), RUN_KIND) is None  # too short
    assert _group(await _search(client, q=run_id[:8], kinds="flow"), RUN_KIND) is None


# -- access: project-scoped grants --------------------------------------------


def _authz(workspace_id: str, *, workspace: set[str], by_project: dict[str, set[str]]) -> Authz:
    ctx = WorkspaceContext(workspace_id=workspace_id, principal="user:u", role="viewer", scopes=[])
    grants = Grants(
        workspace=frozenset(workspace),
        by_project={p: frozenset(names) for p, names in by_project.items()},
    )
    return Authz(ctx, grants, resource_scoped=True)


async def _in_project(admin_engine: AsyncEngine, workspace_id: str, flow_id: str) -> str:
    """Put the flow in a new folder of a new project; returns the project id."""
    project_id, folder_id = str(uuid.uuid4()), str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO projects (id, workspace_id, name) VALUES (:id, :ws, :name)"),
            {"id": project_id, "ws": workspace_id, "name": f"P {project_id[:4]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO folders (id, workspace_id, name, project_id)"
                " VALUES (:id, :ws, 'F', :project)"
            ),
            {"id": folder_id, "ws": workspace_id, "project": project_id},
        )
        await conn.execute(
            text("UPDATE flows SET folder_id = :folder WHERE id = :flow"),
            {"folder": folder_id, "flow": flow_id},
        )
    return project_id


async def _as(
    admin_engine: AsyncEngine, authz: Authz, q: str, kinds: list[str] | None = None
) -> list[SearchGroup]:
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"),
            {"ws": authz.ctx.workspace_id},
        )
        return await run_search(conn, authz, q, kinds or [*SEARCH_KINDS, RUN_KIND], 5)


def _ids(groups: list[SearchGroup], kind: str) -> set[str]:
    return {hit.id for g in groups if g.kind == kind for hit in g.items}


async def test_project_member_sees_only_their_projects_flows_and_runs(
    api: tuple[httpx.AsyncClient, str], admin_engine: AsyncEngine
) -> None:
    client, workspace_id = api
    mine = await _flow(client, "Invoice mine")
    theirs = await _flow(client, "Invoice theirs")
    loose = await _flow(client, "Invoice unfiled")
    my_project = await _in_project(admin_engine, workspace_id, mine)
    await _in_project(admin_engine, workspace_id, theirs)
    my_run = await _run(admin_engine, workspace_id, mine)
    their_run = await _run(admin_engine, workspace_id, theirs)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO search_documents (workspace_id, kind, entity_id, title, url,"
                " updated_at) VALUES (:ws, 'agent', 'a1', 'Invoice clerk', '/agents/a1', now())"
            ),
            {"ws": workspace_id},
        )

    member = _authz(
        workspace_id,
        workspace=set(),
        by_project={my_project: {"read:workspace", "read:runs"}},
    )
    groups = await _as(admin_engine, member, "invoice")
    assert _ids(groups, "flow") == {mine}
    assert _ids(groups, "agent") == {"a1"}  # shared workspace content
    flow_group = next(g for g in groups if g.kind == "flow")
    assert flow_group.total == 1  # the total does not leak hidden flows either

    assert _ids(await _as(admin_engine, member, my_run[:12]), RUN_KIND) == {my_run}
    assert _ids(await _as(admin_engine, member, their_run[:12]), RUN_KIND) == set()

    # Workspace-wide: everything, including the unfiled flow.
    admin = _authz(workspace_id, workspace={"read:workspace", "read:runs"}, by_project={})
    assert _ids(await _as(admin_engine, admin, "invoice"), "flow") == {mine, theirs, loose}
    assert _ids(await _as(admin_engine, admin, their_run[:12]), RUN_KIND) == {their_run}

    # Content but not runs: no run lookup at all.
    reader = _authz(workspace_id, workspace=set(), by_project={my_project: {"read:workspace"}})
    assert _ids(await _as(admin_engine, reader, my_run[:12]), RUN_KIND) == set()

    # No grants: nothing.
    nobody = _authz(workspace_id, workspace=set(), by_project={})
    assert await _as(admin_engine, nobody, "invoice") == []
