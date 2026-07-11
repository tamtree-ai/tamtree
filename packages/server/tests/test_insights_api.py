"""P9.5 insights dashboard API tests: `GET /api/insights/summary` aggregates
runs/usage_ledger/quality_rollups into totals, per-day activity, top flows and
quality rollups — RLS-scoped so a second workspace never leaks, and `days`
clamped to 1..90 by the query schema."""

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}


@pytest.fixture
def insights_app(app_engine: AsyncEngine) -> FastAPI:
    return create_app(
        V1Deps(
            db=app_engine,
            registry=PluginRegistry(),
            workspace_id=str(uuid.uuid4()),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="insights-test-secret-0123456789ab"),
    )


async def _register(app: FastAPI) -> tuple[httpx.AsyncClient, str]:
    transport = httpx.ASGITransport(app=app)
    client = httpx.AsyncClient(transport=transport, base_url="http://test")
    register = await client.post(
        "/api/auth/register",
        json={
            "name": "Insights Tester",
            "email": f"insights-{uuid.uuid4().hex[:10]}@example.com",
            "password": "correct horse ok",
        },
        headers=CSRF,
    )
    assert register.status_code == 201, register.text
    return client, register.json()["workspace_id"]


@pytest.fixture
async def api(insights_app: FastAPI) -> AsyncIterator[tuple[httpx.AsyncClient, str]]:
    client, workspace_id = await _register(insights_app)
    yield client, workspace_id
    await client.aclose()


async def _seed_flow(
    admin_engine: AsyncEngine, workspace_id: str, name: str, *, active: bool = False
) -> str:
    flow_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, :name)"),
            {"id": flow_id, "ws": workspace_id, "name": name},
        )
        if active:
            version_id = str(uuid.uuid4())
            await conn.execute(
                text(
                    "INSERT INTO flow_versions (id, workspace_id, flow_id, version, definition)"
                    " VALUES (:id, :ws, :flow, 1, '{}'::jsonb)"
                ),
                {"id": version_id, "ws": workspace_id, "flow": flow_id},
            )
            await conn.execute(
                text("UPDATE flows SET active_version_id = :v WHERE id = :id"),
                {"v": version_id, "id": flow_id},
            )
    return flow_id


async def _seed_run(
    admin_engine: AsyncEngine,
    workspace_id: str,
    flow_id: str,
    *,
    status: str,
    duration_ms: int | None = None,
    cost_usd: str | None = None,
) -> str:
    """Seed one run (with matching started_at/completed_at when a duration is
    given) plus an optional usage_ledger row, straight past RLS as admin."""
    run_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        if duration_ms is None:
            await conn.execute(
                text(
                    "INSERT INTO runs (id, workspace_id, flow_id, status, trigger_type)"
                    " VALUES (:id, :ws, :flow, :status, 'api')"
                ),
                {"id": run_id, "ws": workspace_id, "flow": flow_id, "status": status},
            )
        else:
            await conn.execute(
                text(
                    "INSERT INTO runs"
                    " (id, workspace_id, flow_id, status, trigger_type,"
                    " started_at, completed_at)"
                    " VALUES (:id, :ws, :flow, :status, 'api',"
                    " now(), now() + make_interval(secs => :secs))"
                ),
                {
                    "id": run_id,
                    "ws": workspace_id,
                    "flow": flow_id,
                    "status": status,
                    "secs": duration_ms / 1000.0,
                },
            )
        if cost_usd is not None:
            await conn.execute(
                text(
                    "INSERT INTO usage_ledger"
                    " (workspace_id, run_id, node_id, provider, model,"
                    " tokens_in, tokens_out, cost_usd)"
                    " VALUES (:ws, :run, 'node-1', 'openai', 'gpt-test',"
                    " 100, 50, :cost)"
                ),
                {"ws": workspace_id, "run": run_id, "cost": cost_usd},
            )
    return run_id


async def _seed_rollup(
    admin_engine: AsyncEngine,
    workspace_id: str,
    flow_id: str,
    *,
    avg_score: float,
    sample_count: int,
    drift_alert: bool,
    days_ago: int = 0,
) -> None:
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO quality_rollups"
                " (workspace_id, flow_id, flow_version, day, sample_count,"
                " avg_score, drift_alert)"
                " VALUES (:ws, :flow, 1,"
                " (now() - make_interval(days => :ago))::date,"
                " :count, :score, :drift)"
            ),
            {
                "ws": workspace_id,
                "flow": flow_id,
                "ago": days_ago,
                "count": sample_count,
                "score": avg_score,
                "drift": drift_alert,
            },
        )


async def test_summary_empty(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    resp = await client.get("/api/insights/summary")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["range_days"] == 30
    assert body["totals"] == {
        "runs": 0,
        "succeeded": 0,
        "failed": 0,
        "cancelled": 0,
        "active_flows": 0,
        "cost_usd": 0.0,
        "tokens_in": 0,
        "tokens_out": 0,
    }
    assert body["daily"] == []
    assert body["top_flows"] == []
    assert body["quality"] == []


async def test_summary_aggregates(
    api: tuple[httpx.AsyncClient, str], admin_engine: AsyncEngine
) -> None:
    client, workspace_id = api
    busy = await _seed_flow(admin_engine, workspace_id, "Busy flow", active=True)
    quiet = await _seed_flow(admin_engine, workspace_id, "Quiet flow")

    # Busy: 3 runs (2 succeeded w/ durations + cost, 1 failed), Quiet: 1 run.
    await _seed_run(
        admin_engine, workspace_id, busy, status="succeeded", duration_ms=2000, cost_usd="1.500000"
    )
    await _seed_run(
        admin_engine, workspace_id, busy, status="succeeded", duration_ms=4000, cost_usd="0.500000"
    )
    await _seed_run(admin_engine, workspace_id, busy, status="failed")
    await _seed_run(admin_engine, workspace_id, quiet, status="cancelled")

    await _seed_rollup(
        admin_engine, workspace_id, busy, avg_score=0.9, sample_count=10, drift_alert=False
    )
    await _seed_rollup(
        admin_engine,
        workspace_id,
        busy,
        avg_score=0.4,
        sample_count=5,
        drift_alert=True,
        days_ago=1,
    )

    resp = await client.get("/api/insights/summary")
    assert resp.status_code == 200, resp.text
    body = resp.json()

    totals = body["totals"]
    assert totals["runs"] == 4
    assert totals["succeeded"] == 2
    assert totals["failed"] == 1
    assert totals["cancelled"] == 1
    assert totals["active_flows"] == 1
    assert totals["cost_usd"] == 2.0
    assert totals["tokens_in"] == 200
    assert totals["tokens_out"] == 100

    # One activity day (all seeded now), 4 runs, 1 failed, cost 2.0, avg 3000ms.
    assert len(body["daily"]) == 1
    day = body["daily"][0]
    assert day["runs"] == 4
    assert day["failed"] == 1
    assert day["cost_usd"] == 2.0
    assert day["avg_duration_ms"] == 3000

    # Top flows: Busy first (3 runs), then Quiet (1 run, no cost/duration).
    top = body["top_flows"]
    assert [f["name"] for f in top] == ["Busy flow", "Quiet flow"]
    assert top[0]["flow_id"] == busy
    assert top[0]["runs"] == 3
    assert top[0]["failed"] == 1
    assert top[0]["cost_usd"] == 2.0
    assert top[0]["avg_duration_ms"] == 3000
    assert top[1]["runs"] == 1
    assert top[1]["cost_usd"] == 0.0
    assert top[1]["avg_duration_ms"] is None

    # Quality: newest first, joined to the flow name; drift flagged.
    quality = body["quality"]
    assert len(quality) == 2
    assert quality[0]["name"] == "Busy flow"
    assert quality[0]["avg_score"] == 0.9
    assert quality[0]["sample_count"] == 10
    assert quality[0]["drift_alert"] is False
    assert quality[1]["avg_score"] == 0.4
    assert quality[1]["drift_alert"] is True


async def test_summary_isolated_per_workspace(
    insights_app: FastAPI, api: tuple[httpx.AsyncClient, str], admin_engine: AsyncEngine
) -> None:
    _client, workspace_id = api
    flow_id = await _seed_flow(admin_engine, workspace_id, "Mine", active=True)
    await _seed_run(admin_engine, workspace_id, flow_id, status="succeeded", cost_usd="9.000000")
    await _seed_rollup(
        admin_engine, workspace_id, flow_id, avg_score=0.7, sample_count=3, drift_alert=True
    )

    # A second, unrelated workspace must never see the first's data.
    other, other_ws = await _register(insights_app)
    try:
        resp = await other.get("/api/insights/summary")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["totals"]["runs"] == 0
        assert body["totals"]["cost_usd"] == 0.0
        assert body["totals"]["active_flows"] == 0
        assert body["daily"] == []
        assert body["top_flows"] == []
        assert body["quality"] == []
    finally:
        await other.aclose()

    assert other_ws != workspace_id


async def test_summary_days_clamped(api: tuple[httpx.AsyncClient, str]) -> None:
    client, _ = api
    assert (await client.get("/api/insights/summary?days=0")).status_code == 422
    assert (await client.get("/api/insights/summary?days=91")).status_code == 422

    ok = await client.get("/api/insights/summary?days=7")
    assert ok.status_code == 200, ok.text
    assert ok.json()["range_days"] == 7
