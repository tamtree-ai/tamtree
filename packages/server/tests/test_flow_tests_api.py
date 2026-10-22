"""Step Workbench 2.1-2.6: a flow's own tests through the API.

The flow's `flow_tests` suite is created the first time it saves a case; its
cases carry a `FlowFixture` (required), report stale steps on read, and can be
seeded from a run or from a bench attempt. Draft eval runs and the gateway
are covered in `test_eval_gateway.py`.
"""

import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import draft_definition_key, step_output_key
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_kernel import PluginRegistry
from tamtree_kernel.ids import uuid7
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}

DEFINITION: dict[str, Any] = {
    "flow_type": "pipeline",
    "nodes": [
        {"id": "start", "type": "tamtree.manual_trigger", "position": [0.0, 0.0]},
        {
            "id": "greet",
            "type": "tamtree.set",
            "position": [1.0, 0.0],
            "params": {"fields": {"greeting": "hello"}},
        },
        {
            "id": "post",
            "type": "tamtree.http_request",
            "position": [2.0, 0.0],
            "params": {"method": "POST", "url": "https://x.invalid/a"},
        },
    ],
    "connections": [
        {"from_node": "start", "to_node": "greet"},
        {"from_node": "greet", "to_node": "post"},
    ],
    "nodes_in_order": ["start", "greet", "post"],
}

FLOW_FIXTURE = {
    "v": 1,
    "scope": {"kind": "flow"},
    "trigger": {"items": [{"json": {"order": 42}}]},
    "mocks": {"greet": {"port": "main", "items": [{"json": {"greeting": "hi"}}]}},
}


@pytest.fixture
def object_store() -> InMemoryObjectStore:
    return InMemoryObjectStore()


@pytest.fixture
async def api(
    app_engine: AsyncEngine, object_store: InMemoryObjectStore
) -> AsyncIterator[httpx.AsyncClient]:
    registry = PluginRegistry()
    registry.discover()
    app: FastAPI = create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            object_store=object_store,
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="flow-tests-secret-0123456789abcdef"),
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        registered = await client.post(
            "/api/auth/register",
            json={
                "name": "Flow Tester",
                "email": f"ft-{uuid.uuid4().hex[:10]}@example.com",
                "password": "correct horse ok",
            },
            headers=CSRF,
        )
        assert registered.status_code == 201, registered.text
        yield client


async def _flow(api: httpx.AsyncClient, name: str = "Invoice reminders") -> dict[str, Any]:
    created = await api.post(
        "/api/flows", json={"name": name, "definition": DEFINITION}, headers=CSRF
    )
    assert created.status_code == 201, created.text
    body: dict[str, Any] = created.json()
    return body


async def test_the_flow_suite_is_created_with_its_first_case(api: httpx.AsyncClient) -> None:
    flow = await _flow(api)
    assert (await api.get(f"/api/flows/{flow['id']}/eval-suites")).json()["own"] is None

    no_fixture = await api.post(
        f"/api/flows/{flow['id']}/test-cases", json={"name": "x"}, headers=CSRF
    )
    assert no_fixture.status_code == 422
    assert no_fixture.json()["error"]["code"] == "fixture_required"

    saved = await api.post(
        f"/api/flows/{flow['id']}/test-cases",
        json={
            "name": "happy path",
            "fixture": FLOW_FIXTURE,
            "assertions": [{"type": "step_status", "step": "post", "status": "succeeded"}],
        },
        headers=CSRF,
    )
    assert saved.status_code == 201, saved.text
    assert saved.json()["fixture"]["mocks"]["greet"]["port"] == "main"

    suites = (await api.get(f"/api/flows/{flow['id']}/eval-suites")).json()
    assert suites["own"]["suite"]["name"] == "Tests · Invoice reminders"
    assert suites["own"]["suite"]["kind"] == "flow_tests"
    assert [case["name"] for case in suites["own"]["cases"]] == ["happy path"]

    # A shared suite may carry the same name: the name rule covers shared
    # suites only, and a flow's own suite is unique per flow.
    other = await _flow(api, name="Other flow")
    shared = await api.post("/api/eval-suites", json={"name": "Tests · Other flow"}, headers=CSRF)
    assert shared.status_code == 201, shared.text
    again = await api.post(
        f"/api/flows/{other['id']}/test-cases", json={"fixture": FLOW_FIXTURE}, headers=CSRF
    )
    assert again.status_code == 201, again.text


async def test_a_case_naming_a_deleted_step_reads_as_stale(api: httpx.AsyncClient) -> None:
    flow = await _flow(api)
    saved = await api.post(
        f"/api/flows/{flow['id']}/test-cases",
        json={"fixture": {**FLOW_FIXTURE, "mocks": {"gone": {"items": []}}}},
        headers=CSRF,
    )
    assert saved.status_code == 201, saved.text
    assert saved.json()["stale"] == ["gone"]
    bad = await api.patch(
        f"/api/eval-suites/{saved.json()['suite_id']}/cases/{saved.json()['id']}",
        json={"fixture": {"v": 1, "scope": {"kind": "flow"}}},
        headers=CSRF,
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "invalid_fixture"


async def _seed_draft_run(
    api: httpx.AsyncClient,
    admin_engine: AsyncEngine,
    store: InMemoryObjectStore,
    flow: dict[str, Any],
) -> str:
    """A finished draft run of `flow`: its snapshot and two recorded steps."""
    async with admin_engine.begin() as conn:
        ws = str(
            (
                await conn.execute(
                    text("SELECT workspace_id FROM flows WHERE id = :id"), {"id": flow["id"]}
                )
            ).scalar_one()
        )
        run_id = str(uuid7())
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status, trigger_type)"
                " VALUES (:id, :ws, :flow, 0, 'succeeded', 'api')"
            ),
            {"id": run_id, "ws": ws, "flow": flow["id"]},
        )
        for index, (node, doc) in enumerate(
            [
                ("start", {"main": [{"json": {"order": 42}}]}),
                ("greet", {"main": [{"json": {"greeting": "hello"}}]}),
            ]
        ):
            ref = step_output_key(ws, run_id, node)
            await store.put_json(ref, doc)
            await conn.execute(
                text(
                    "INSERT INTO run_steps (run_id, workspace_id, step_index, node_id,"
                    " node_type, status, output_ref, variables)"
                    " VALUES (:run, :ws, :i, :node, 't', 'succeeded', :ref,"
                    " CAST(:vars AS jsonb))"
                ),
                {
                    "run": run_id,
                    "ws": ws,
                    "i": index,
                    "node": node,
                    "ref": ref,
                    "vars": json.dumps({"tier": "gold"}),
                },
            )
    await store.put_json(draft_definition_key(ws, run_id), DEFINITION)
    return run_id


async def test_a_case_tests_the_whole_flow(api: httpx.AsyncClient) -> None:
    """flow-test-management R3: a case scoped to one step, or starting
    mid-flow, is refused on every write."""
    flow = await _flow(api)
    for scope in ({"kind": "step", "node": "post"}, {"kind": "from", "node": "greet"}):
        refused = await api.post(
            f"/api/flows/{flow['id']}/test-cases",
            json={"fixture": {**FLOW_FIXTURE, "scope": scope}},
            headers=CSRF,
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "invalid_fixture"
        assert "whole flow" in refused.json()["error"]["message"]
    saved = await api.post(
        f"/api/flows/{flow['id']}/test-cases", json={"fixture": FLOW_FIXTURE}, headers=CSRF
    )
    assert saved.status_code == 201, saved.text
    gone = await api.post(
        f"/api/flows/{flow['id']}/test-cases/from-attempt", json={"node_id": "post"}, headers=CSRF
    )
    assert gone.status_code in (404, 405)


async def test_seed_a_flow_case_from_a_run(
    api: httpx.AsyncClient, admin_engine: AsyncEngine, object_store: InMemoryObjectStore
) -> None:
    """Save as test case from a run: the whole flow, its trigger payload, and
    suggested checks on the final output, field by field."""
    flow = await _flow(api)
    run_id = await _seed_draft_run(api, admin_engine, object_store, flow)

    refused = await api.post(
        f"/api/flows/{flow['id']}/test-cases/from-run/{run_id}",
        json={"scope": {"kind": "step", "node": "greet"}},
        headers=CSRF,
    )
    assert refused.status_code == 422, refused.text

    seeded = await api.post(
        f"/api/flows/{flow['id']}/test-cases/from-run/{run_id}",
        json={"name": "Order 42", "suggest_checks": True},
        headers=CSRF,
    )
    assert seeded.status_code == 201, seeded.text
    body = seeded.json()
    assert body["source"] == "run"
    assert body["name"] == "Order 42"
    assert body["fixture"]["scope"] == {"kind": "flow", "node": None}
    # The run's last output is `greet`'s: one check per field.
    assert body["suggested_checks"] == [{"type": "equals", "path": "greeting", "value": "hello"}]
    assert body["assertions"] == []

    # Update the case from the run again: its final-output checks are
    # replaced, a check on a step stays.
    step_check = {"type": "step_status", "step": "greet", "status": "succeeded"}
    patched = await api.patch(
        f"/api/eval-suites/{body['suite_id']}/cases/{body['id']}",
        json={"assertions": [step_check, {"type": "contains", "value": "old"}]},
        headers=CSRF,
    )
    assert patched.status_code == 200, patched.text
    updated = await api.post(
        f"/api/flows/{flow['id']}/test-cases/from-run/{run_id}",
        json={
            "case_id": body["id"],
            "assertions": [{"type": "equals", "path": "greeting", "value": "hello"}],
        },
        headers=CSRF,
    )
    assert updated.status_code == 201, updated.text
    assert [a["type"] for a in updated.json()["assertions"]] == ["step_status", "equals"]


async def test_draft_pins_become_the_default_case_and_merge_after(api: httpx.AsyncClient) -> None:
    """6.2 (D12): pins move into the flow's Default case — the trigger's pin
    is its trigger items, every other pin a mock on its port."""
    flow = await _flow(api, name="Pinned flow")
    body = {
        "pins": {
            "start": [{"json": {"order": 1}}],
            "greet": [{"json": {"greeting": "hi"}}],
        },
        "triggers": ["start"],
    }
    first = await api.post(
        f"/api/flows/{flow['id']}/test-cases/default-from-pins", json=body, headers=CSRF
    )
    assert first.status_code == 200, first.text
    fixture = first.json()["fixture"]
    assert first.json()["name"] == "Default"
    assert fixture["trigger"]["items"] == [{"json": {"order": 1}}]
    # O14: the trigger the items belong to is recorded with them.
    assert fixture["trigger"]["node"] == "start"
    assert fixture["mocks"] == {"greet": {"port": "main", "items": [{"json": {"greeting": "hi"}}]}}

    again = await api.post(
        f"/api/flows/{flow['id']}/test-cases/default-from-pins",
        json={"pins": {"post": [{"json": {"status": 201}}]}, "ports": {"post": "main"}},
        headers=CSRF,
    )
    assert again.json()["id"] == first.json()["id"]
    assert set(again.json()["fixture"]["mocks"]) == {"greet", "post"}
    assert again.json()["fixture"]["trigger"]["items"] == [{"json": {"order": 1}}]
