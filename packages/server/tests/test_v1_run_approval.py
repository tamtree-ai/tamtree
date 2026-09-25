"""Phase 4 — `POST /v1/runs/{run_id}/human`: answering a parked pipeline.

A crew is answered through its conversation; a pipeline has no conversation,
so the decision is addressed to the run. Underneath it is the same mechanism —
the `human_input` signal carrying a `HumanMessage` — which is what keeps the
post-v1 approval inbox (§16) sitting on one thing rather than two.

The signal target is a spy: this asserts what the endpoint *does* (the row it
reads, the refusals, the audit row, the payload it signals), not the engine's
park, which `packages/engine/tests/test_approval.py` covers end to end.
"""

import json
import uuid
from collections.abc import AsyncIterator
from typing import Any, cast

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import PluginRegistry
from tamtree_sdk.ids import uuid7
from tamtree_server.app import create_app
from tamtree_server.v1 import V1Deps
from temporalio.client import Client as TemporalClient
from temporalio.service import RPCError, RPCStatusCode

DEF: dict[str, Any] = {
    "flow_type": "pipeline",
    "nodes": [
        {"id": "t", "type": "tamtree.manual_trigger", "position": [0.0, 0.0]},
        {
            "id": "gate",
            "type": "tamtree.approval",
            "position": [1.0, 0.0],
            "params": {"title": "Send it?"},
        },
    ],
    "connections": [{"from_node": "t", "to_node": "gate"}],
    "nodes_in_order": ["t", "gate"],
}


class _SpyHandle:
    def __init__(self, workflow_id: str, spy: "_SpyTemporal") -> None:
        self.workflow_id = workflow_id
        self._spy = spy

    async def signal(self, signal_fn: Any, arg: Any) -> None:
        if self._spy.gone:
            raise RPCError("not found", RPCStatusCode.NOT_FOUND, b"")
        self._spy.signals.append({"workflow_id": self.workflow_id, "message": arg})

    async def cancel(self) -> None:
        if self._spy.gone:
            raise RPCError("not found", RPCStatusCode.NOT_FOUND, b"")
        self._spy.cancelled.append(self.workflow_id)


class _SpyTemporal:
    """Records the signals and cancellations the routes send. `gone`
    reproduces the stale pointer — the row still says parked, the execution
    no longer exists."""

    def __init__(self) -> None:
        self.signals: list[dict[str, Any]] = []
        self.cancelled: list[str] = []
        self.gone = False

    def get_workflow_handle(self, workflow_id: str) -> _SpyHandle:
        return _SpyHandle(workflow_id, self)


@pytest.fixture
def workspace_id() -> str:
    return str(uuid.uuid4())


@pytest.fixture
def spy_temporal() -> _SpyTemporal:
    return _SpyTemporal()


@pytest.fixture
async def app(
    engine_role_engine: AsyncEngine,
    admin_engine: AsyncEngine,
    workspace_id: str,
    spy_temporal: _SpyTemporal,
) -> FastAPI:
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": workspace_id, "slug": f"ap-{workspace_id[:8]}"},
        )
    registry = PluginRegistry()
    registry.discover()
    return create_app(
        V1Deps(
            db=engine_role_engine,
            registry=registry,
            workspace_id=workspace_id,
            temporal=cast(TemporalClient, spy_temporal),
        )
    )


@pytest.fixture
async def api(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def _seed_run(
    admin_engine: AsyncEngine, workspace_id: str, *, status: str = "awaiting_human"
) -> str:
    flow_id, version_id, run_id = str(uuid7()), str(uuid7()), str(uuid7())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO flows (id, workspace_id, name, flow_type, task_queue)"
                " VALUES (:id, :ws, :name, 'pipeline', 'tq-default')"
            ),
            {"id": flow_id, "ws": workspace_id, "name": f"f-{flow_id[-8:]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO flow_versions (id, workspace_id, flow_id, version, definition)"
                " VALUES (:vid, :ws, :fid, 1, CAST(:definition AS jsonb))"
            ),
            {"vid": version_id, "ws": workspace_id, "fid": flow_id, "definition": json.dumps(DEF)},
        )
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status, trigger_type)"
                " VALUES (:id, :ws, :fid, 1, CAST(:status AS run_status), 'api')"
            ),
            {"id": run_id, "ws": workspace_id, "fid": flow_id, "status": status},
        )
    return run_id


async def test_a_decision_signals_the_runs_workflow(
    api: httpx.AsyncClient,
    admin_engine: AsyncEngine,
    workspace_id: str,
    spy_temporal: _SpyTemporal,
) -> None:
    run_id = await _seed_run(admin_engine, workspace_id)
    resp = await api.post(
        f"/v1/runs/{run_id}/human",
        json={"node_id": "gate", "decision": "approve", "message": "looks right"},
    )
    assert resp.status_code == 202, resp.text
    assert resp.json() == {"run_id": run_id}
    (signal,) = spy_temporal.signals
    assert signal["workflow_id"] == f"run-{run_id}"
    assert signal["message"].decision == "approve"
    assert signal["message"].content == "looks right"
    # SEC-H1: attribution comes from the authenticated caller. Injected mode
    # has no key, so it attributes to the system principal — never to the body.
    assert signal["message"].decided_by == "system:v1"


async def test_the_decision_is_audited(
    api: httpx.AsyncClient, admin_engine: AsyncEngine, workspace_id: str
) -> None:
    """A gate without an audit trail is decoration: the row has to say which
    gate was answered and how, not merely that the run was touched."""
    run_id = await _seed_run(admin_engine, workspace_id)
    resp = await api.post(
        f"/v1/runs/{run_id}/human", json={"node_id": "gate", "decision": "reject"}
    )
    assert resp.status_code == 202
    async with admin_engine.begin() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT action, target_type, target_id, metadata FROM audit_log"
                    " WHERE workspace_id = :ws ORDER BY created_at DESC LIMIT 1"
                ),
                {"ws": workspace_id},
            )
        ).first()
    assert row is not None
    assert row.action == "run.approval"
    assert (row.target_type, str(row.target_id)) == ("run", run_id)
    assert row.metadata["node_id"] == "gate"
    assert row.metadata["decision"] == "reject"


async def test_the_audit_records_what_the_reviewer_was_shown(
    api: httpx.AsyncClient, admin_engine: AsyncEngine, workspace_id: str
) -> None:
    """V4.3: the subject and the attachment ids come from the park the engine
    published, never from the request — so "approved this draft" is a claim
    the client cannot make up, and a draft and a final can be told apart."""
    run_id = await _seed_run(admin_engine, workspace_id)
    park = {
        "event": "awaiting_human",
        "kind": "approval",
        "payload": {
            "node_id": "gate",
            "subject": "digest 3f9a1c",
            "attachments": [{"binary_id": "bin_draft", "mime_type": "video/mp4"}],
        },
    }
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO run_events (workspace_id, run_id, seq, event, payload)"
                " VALUES (:ws, :run_id, 1, 'awaiting_human', CAST(:payload AS jsonb))"
            ),
            {"ws": workspace_id, "run_id": run_id, "payload": json.dumps(park)},
        )
    resp = await api.post(
        f"/v1/runs/{run_id}/human",
        # A client claiming a different subject changes nothing.
        json={"node_id": "gate", "decision": "approve", "message": "subject: forged"},
    )
    assert resp.status_code == 202, resp.text
    async with admin_engine.begin() as conn:
        metadata = (
            await conn.execute(
                text(
                    "SELECT metadata FROM audit_log WHERE workspace_id = :ws"
                    " AND action = 'run.approval' ORDER BY created_at DESC LIMIT 1"
                ),
                {"ws": workspace_id},
            )
        ).scalar_one()
    assert metadata["subject"] == "digest 3f9a1c"
    assert metadata["attachment_ids"] == ["bin_draft"]


async def test_a_run_that_is_not_parked_is_409(
    api: httpx.AsyncClient,
    admin_engine: AsyncEngine,
    workspace_id: str,
    spy_temporal: _SpyTemporal,
) -> None:
    """Two reviewers racing is the expected case, so the second must be told —
    an approval that changed nothing is a client error, not a quiet 202."""
    run_id = await _seed_run(admin_engine, workspace_id, status="succeeded")
    resp = await api.post(
        f"/v1/runs/{run_id}/human", json={"node_id": "gate", "decision": "approve"}
    )
    assert resp.status_code == 409
    assert "not waiting" in resp.json()["error"]["message"]
    assert spy_temporal.signals == []


async def test_a_vanished_workflow_is_409(
    api: httpx.AsyncClient,
    admin_engine: AsyncEngine,
    workspace_id: str,
    spy_temporal: _SpyTemporal,
) -> None:
    run_id = await _seed_run(admin_engine, workspace_id)
    spy_temporal.gone = True
    resp = await api.post(
        f"/v1/runs/{run_id}/human", json={"node_id": "gate", "decision": "approve"}
    )
    assert resp.status_code == 409
    assert "no longer waiting" in resp.json()["error"]["message"]


async def test_another_workspaces_run_is_404(
    api: httpx.AsyncClient,
    admin_engine: AsyncEngine,
    spy_temporal: _SpyTemporal,
) -> None:
    """RLS scopes the read, so a run in someone else's workspace is simply
    absent — never "not parked", which would leak that it exists."""
    other = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": other, "slug": f"ap-{other[:8]}"},
        )
    run_id = await _seed_run(admin_engine, other)
    resp = await api.post(
        f"/v1/runs/{run_id}/human", json={"node_id": "gate", "decision": "approve"}
    )
    assert resp.status_code == 404
    assert spy_temporal.signals == []


async def test_only_approve_or_reject_are_accepted(
    api: httpx.AsyncClient, admin_engine: AsyncEngine, workspace_id: str
) -> None:
    """A pipeline gate is a two-way door. `edit`/`respond` belong to a crew's
    tool-call interrupt and have nothing to mean here."""
    run_id = await _seed_run(admin_engine, workspace_id)
    resp = await api.post(f"/v1/runs/{run_id}/human", json={"node_id": "gate", "decision": "edit"})
    assert resp.status_code == 422


# -- engine API A4: POST /v1/runs/{run_id}/cancel ---------------------------------
# The same `cancel_run` as the studio Stop button; `test_studio.py` drives a
# real parked run through it to `cancelled`. These pin the `/v1` route.


async def test_cancel_asks_the_runs_workflow_to_stop(
    api: httpx.AsyncClient,
    admin_engine: AsyncEngine,
    workspace_id: str,
    spy_temporal: _SpyTemporal,
) -> None:
    run_id = await _seed_run(admin_engine, workspace_id)
    resp = await api.post(f"/v1/runs/{run_id}/cancel")
    assert resp.status_code == 202, resp.text
    assert resp.json() == {"run_id": run_id}
    assert spy_temporal.cancelled == [f"run-{run_id}"]
    async with admin_engine.begin() as conn:
        action = (
            await conn.execute(
                text("SELECT action FROM audit_log WHERE target_id = :id"), {"id": run_id}
            )
        ).scalar_one()
    assert action == "run.cancel"


async def test_cancelling_a_finished_run_is_409(
    api: httpx.AsyncClient,
    admin_engine: AsyncEngine,
    workspace_id: str,
    spy_temporal: _SpyTemporal,
) -> None:
    run_id = await _seed_run(admin_engine, workspace_id, status="succeeded")
    resp = await api.post(f"/v1/runs/{run_id}/cancel")
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"
    assert spy_temporal.cancelled == []


async def test_cancelling_another_workspaces_run_is_404(
    api: httpx.AsyncClient,
    admin_engine: AsyncEngine,
    spy_temporal: _SpyTemporal,
) -> None:
    other = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": other, "slug": f"ap-{other[:8]}"},
        )
    run_id = await _seed_run(admin_engine, other)
    resp = await api.post(f"/v1/runs/{run_id}/cancel")
    assert resp.status_code == 404
    assert spy_temporal.cancelled == []
