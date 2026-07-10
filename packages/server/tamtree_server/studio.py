"""P2.6/P2.7/P3.1 studio flow surface (§11.2 `/api/flows…`, session auth):
draft persistence for the editor, draft test-runs, the run event stream as
SSE, per-node output reads for the output drawer, the executions list, and
the WS1 publish + activation lifecycle.

Lifecycle (§WS1 versioning): `draft_definition` is mutable; **publish** copies
it into an immutable `flow_versions` row and moves `active_version_id`; the
WS4 promotion gate is checked here once eval suites exist (P6/P7) — with no
gate-attached suites the gate passes vacuously. **Activate** turns the
published version's triggers on (registration seam in `triggers.py`); flows
without a published version cannot activate.

Draft test-run (§6.2): the current `flows.draft_definition` is snapshotted
into the object store under `draft_definition_key(ws, run_id)` — recorded on
the run as `input_ref` — and the run starts with `flow_version = 0`, so the
worker executes exactly what was tested even while the draft keeps changing.

SSE (§6.10): `GET /api/runs/{id}/stream` serves the lifecycle stream with
`Last-Event-ID` replay (the Redis Stream entry ID is the SSE `id:`). Long-
finished runs whose stream has expired fall back to `GET …/steps` (§6.10
table row ⑥) — the stream endpoint caps its wait instead of hanging.

Unlike `/v1` (fixed bootstrap workspace until SEC-A5), every handler here
scopes to the session's workspace: the RLS GUC is set per-transaction and
each query also filters by `workspace_id` (belt and braces).
"""

import asyncio
import contextlib
import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_engine import (
    TERMINAL_STATUSES,
    TQ_CREW,
    TQ_DEFAULT,
    PipelineWorkflow,
    PromotionGateItem,
    PromotionInput,
    PromotionWorkflow,
    RunInput,
    draft_definition_key,
    partial_run_nodes,
    run_options_key,
)
from tamtree_sdk import FlowDefinition, PluginRegistry, WorkspaceContext
from tamtree_sdk.ids import uuid7
from temporalio.exceptions import WorkflowAlreadyStartedError

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.triggers import deregister_flow_triggers, register_flow_triggers
from tamtree_server.v1 import (
    DEFAULT_PAGE_LIMIT,
    ApiError,
    ConversationCreate,
    ConversationOut,
    DepsDep,
    MessageAccepted,
    MessageIn,
    RunOut,
    StepOut,
    V1Deps,
    _check_skill_attachments,
    _page_query,
    _run_out,
    _validate_definition,
    check_budget,
    create_conversation,
    post_conversation_message,
)

__all__ = ["studio_flows_router"]

studio_flows_router = APIRouter(prefix="/api", dependencies=[Depends(require_workspace)])

# A finished run whose Redis stream has expired has nothing to tail; cap the
# wait so the client falls back to /steps instead of hanging on silence.
FINISHED_STREAM_GRACE_S = 5.0


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    """One transaction carrying the session workspace's RLS context."""
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


# -- schemas ----------------------------------------------------------------


class StudioFlowCreate(BaseModel):
    name: str
    flow_type: Literal["pipeline", "crew"] = "pipeline"
    definition: FlowDefinition


class StudioFlowUpdate(BaseModel):
    name: str | None = None
    definition: FlowDefinition | None = None


class StudioTestRunIn(BaseModel):
    """Optional test-run body (P3.4): run from this node instead of the whole
    flow — everything upstream must be covered by pinned outputs. `simulate`
    (P7.4) is the editor "Preview run": the same mode eval case runs use —
    side-effecting tools return mocks and every call is recorded, so a
    preview can never fire a real side effect."""

    start_node_id: str | None = None
    simulate: bool = False


class StudioFlowOut(BaseModel):
    """A flow as the editor sees it: the mutable draft, plus the published
    version number (0 = never published) for the eval-gate status line and
    the activation state for the Active toggle.

    `publish_status` reflects the latest version's promotion state (P7.5):
    `idle` (published/none), `pending_gate` (a publish is running its gate),
    or `blocked` (the last publish attempt failed its gate). The per-suite
    breakdown lives on `GET /flows/{id}/publish-status`."""

    id: str
    name: str
    flow_type: str
    definition: dict[str, Any] | None
    published_version: int
    is_active: bool
    publish_status: Literal["idle", "pending_gate", "blocked"] = "idle"
    created_at: datetime
    updated_at: datetime


class GateResultOut(BaseModel):
    """One suite's contribution to a publish gate (P7.5)."""

    suite_id: str
    suite_name: str
    threshold: float
    score: float | None = None
    run_status: str  # eval_runs.status: queued|running|succeeded|failed
    passed: bool | None = None  # None until the eval run finishes


class PublishStatusOut(BaseModel):
    """Detailed gate status of a flow's latest version (P7.5): drives the
    editor's publish banner while a gate runs and after it passes/blocks."""

    version: int
    status: Literal["none", "pending_gate", "published", "blocked", "archived"]
    eval_score: float | None = None
    gates: list[GateResultOut] = []


class PromotionGateIn(BaseModel):
    threshold: float = 0.9


class PromotionGateOut(BaseModel):
    suite_id: str
    suite_name: str
    threshold: float


class PromotionGatePage(BaseModel):
    items: list[PromotionGateOut]


class StudioFlowPage(BaseModel):
    items: list[StudioFlowOut]


class StudioStepPage(BaseModel):
    items: list[StepOut]


class StudioRunOut(RunOut):
    """A run as the executions list sees it: `RunOut` plus the flow's name,
    how the run started, and how many steps have been recorded so far."""

    flow_name: str
    trigger_type: str
    step_count: int


class StudioRunPage(BaseModel):
    items: list[StudioRunOut]
    next_cursor: str | None


class NodeOutputOut(BaseModel):
    """One node's persisted output: §17.1 items grouped by output port."""

    node_id: str
    output_ref: str | None
    ports: dict[str, list[dict[str, Any]]]


_FLOW_SELECT = (
    "SELECT f.id, f.name, f.flow_type, f.draft_definition, f.task_queue, f.is_active,"
    " f.created_at, f.updated_at, COALESCE(v.version, 0) AS published_version,"
    " (SELECT lv.status FROM flow_versions lv WHERE lv.flow_id = f.id"
    "  ORDER BY lv.version DESC LIMIT 1) AS latest_status"
    " FROM flows f LEFT JOIN flow_versions v ON v.id = f.active_version_id"
)


def _publish_status(latest_status: str | None) -> Literal["idle", "pending_gate", "blocked"]:
    """Map the latest version's row status to the editor's publish banner."""
    if latest_status == "pending_gate":
        return "pending_gate"
    if latest_status == "blocked":
        return "blocked"
    return "idle"


def _flow_routing(definition: FlowDefinition) -> tuple[str, str]:
    """§6.11: crews route to tq-crew; pipelines to tq-default."""
    flow_type = definition.flow_type
    task_queue = TQ_CREW if flow_type == "crew" else TQ_DEFAULT
    return flow_type, task_queue


def _flow_out(row: Any) -> StudioFlowOut:
    draft = row.draft_definition or None
    return StudioFlowOut(
        id=str(row.id),
        name=row.name,
        flow_type=row.flow_type,
        definition=draft if draft else None,  # '{}' seed reads as "no draft yet"
        published_version=row.published_version,
        is_active=row.is_active,
        publish_status=_publish_status(getattr(row, "latest_status", None)),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _fetch_flow(conn: AsyncConnection, workspace_id: str, flow_id: str) -> Any:
    row = (
        await conn.execute(
            text(f"{_FLOW_SELECT} WHERE f.id = :id AND f.workspace_id = :ws"),
            {"id": flow_id, "ws": workspace_id},
        )
    ).first()
    if row is None:
        raise ApiError(404, "not_found", f"flow {flow_id} not found")
    return row


_STUDIO_RUN_SELECT = (
    "SELECT r.id, r.flow_id, r.flow_version, r.status, r.error, r.trigger_type,"
    " r.created_at, r.started_at, r.completed_at, f.name AS flow_name,"
    " (SELECT count(*) FROM run_steps s WHERE s.run_id = r.id) AS step_count"
    " FROM runs r JOIN flows f ON f.id = r.flow_id"
)


def _studio_run_out(row: Any) -> StudioRunOut:
    return StudioRunOut(
        **_run_out(row).model_dump(),
        flow_name=row.flow_name,
        trigger_type=row.trigger_type,
        step_count=row.step_count,
    )


async def _fetch_run(conn: AsyncConnection, workspace_id: str, run_id: str) -> Any:
    row = (
        await conn.execute(
            text(f"{_STUDIO_RUN_SELECT} WHERE r.id = :id AND r.workspace_id = :ws"),
            {"id": run_id, "ws": workspace_id},
        )
    ).first()
    if row is None:
        raise ApiError(404, "not_found", f"run {run_id} not found")
    return row


# -- flows (draft persistence) ------------------------------------------------


@studio_flows_router.post("/flows", status_code=201)
async def create_flow(body: StudioFlowCreate, ctx: WorkspaceDep, deps: DepsDep) -> StudioFlowOut:
    _validate_definition(body.definition, deps.registry)
    flow_type, task_queue = _flow_routing(body.definition)
    flow_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        await _check_skill_attachments(conn, body.definition, deps.registry)
        await conn.execute(
            text(
                "INSERT INTO flows (id, workspace_id, name, flow_type, task_queue,"
                " draft_definition)"
                " VALUES (:id, :ws, :name, :flow_type, :task_queue,"
                " CAST(:definition AS jsonb))"
            ),
            {
                "id": flow_id,
                "ws": ctx.workspace_id,
                "name": body.name,
                "flow_type": flow_type,
                "task_queue": task_queue,
                "definition": json.dumps(body.definition.model_dump(mode="json", by_alias=True)),
            },
        )
        row = await _fetch_flow(conn, ctx.workspace_id, flow_id)
    return _flow_out(row)


@studio_flows_router.get("/flows")
async def list_flows(ctx: WorkspaceDep, deps: DepsDep) -> StudioFlowPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(f"{_FLOW_SELECT} WHERE f.workspace_id = :ws ORDER BY f.updated_at DESC"),
                {"ws": ctx.workspace_id},
            )
        ).all()
    return StudioFlowPage(items=[_flow_out(row) for row in rows])


@studio_flows_router.get("/flows/{flow_id}")
async def get_flow(flow_id: str, ctx: WorkspaceDep, deps: DepsDep) -> StudioFlowOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        row = await _fetch_flow(conn, ctx.workspace_id, flow_id)
    return _flow_out(row)


@studio_flows_router.put("/flows/{flow_id}")
async def update_flow(
    flow_id: str, body: StudioFlowUpdate, ctx: WorkspaceDep, deps: DepsDep
) -> StudioFlowOut:
    if body.definition is not None:
        _validate_definition(body.definition, deps.registry)
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_flow(conn, ctx.workspace_id, flow_id)
        if body.definition is not None:
            await _check_skill_attachments(conn, body.definition, deps.registry)
        if body.name is not None:
            await conn.execute(
                text("UPDATE flows SET name = :name, updated_at = now() WHERE id = :id"),
                {"name": body.name, "id": flow_id},
            )
        if body.definition is not None:
            flow_type, task_queue = _flow_routing(body.definition)
            await conn.execute(
                text(
                    "UPDATE flows SET draft_definition = CAST(:definition AS jsonb),"
                    " flow_type = :flow_type, task_queue = :task_queue,"
                    " updated_at = now() WHERE id = :id"
                ),
                {
                    "definition": json.dumps(
                        body.definition.model_dump(mode="json", by_alias=True)
                    ),
                    "flow_type": flow_type,
                    "task_queue": task_queue,
                    "id": flow_id,
                },
            )
        row = await _fetch_flow(conn, ctx.workspace_id, flow_id)
    return _flow_out(row)


@studio_flows_router.delete("/flows/{flow_id}", status_code=204)
async def delete_flow(flow_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_flow(conn, ctx.workspace_id, flow_id)
        # The FK cascade removes trigger rows but not Temporal Schedules —
        # deregister first (P3.3 accept: deleting the flow removes them).
        await deregister_flow_triggers(
            conn, workspace_id=ctx.workspace_id, flow_id=flow_id, temporal=deps.temporal
        )
        await conn.execute(text("DELETE FROM flows WHERE id = :id"), {"id": flow_id})
    return Response(status_code=204)


# -- publish + activation lifecycle (P3.1, WS1) --------------------------------


def _session_user_id(ctx: WorkspaceContext) -> str | None:
    """`flow_versions.published_by` from the session principal (`user:{id}`)."""
    principal = ctx.principal
    return principal.removeprefix("user:") if principal.startswith("user:") else None


async def _fetch_published_definition(
    conn: AsyncConnection, workspace_id: str, flow_id: str
) -> FlowDefinition | None:
    row = (
        await conn.execute(
            text(
                "SELECT v.definition FROM flows f"
                " JOIN flow_versions v ON v.id = f.active_version_id"
                " WHERE f.id = :id AND f.workspace_id = :ws"
            ),
            {"id": flow_id, "ws": workspace_id},
        )
    ).first()
    return FlowDefinition.model_validate(row.definition) if row is not None else None


async def _gate_suites(
    conn: AsyncConnection, workspace_id: str, flow_id: str
) -> list[tuple[str, float]]:
    """The eval suites gating this flow's publish (P7.5): explicitly attached
    `promotion_gates`, plus — when the workspace has a mandatory governance
    policy (P7.2) — every `policy_compliance` suite (default threshold 0.9).
    Empty suites are skipped: an eval run of a suite with no cases scores 0.0
    and would block every publish. An explicit attachment's threshold wins
    over the policy default for the same suite."""
    gates: dict[str, float] = {}
    rows = (
        await conn.execute(
            text(
                "SELECT g.suite_id, g.threshold FROM promotion_gates g"
                " JOIN eval_suites s ON s.id = g.suite_id"
                " WHERE g.flow_id = :flow_id"
                " AND EXISTS (SELECT 1 FROM eval_cases c WHERE c.suite_id = s.id)"
            ),
            {"flow_id": flow_id},
        )
    ).all()
    for row in rows:
        gates[str(row.suite_id)] = float(row.threshold)
    has_mandatory = (
        await conn.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM policies"
                " WHERE workspace_id = :ws AND enforcement = 'mandatory')"
            ),
            {"ws": workspace_id},
        )
    ).scalar_one()
    if has_mandatory:
        compliance = (
            await conn.execute(
                text(
                    "SELECT s.id FROM eval_suites s WHERE s.kind = 'policy_compliance'"
                    " AND EXISTS (SELECT 1 FROM eval_cases c WHERE c.suite_id = s.id)"
                )
            )
        ).all()
        for row in compliance:
            gates.setdefault(str(row.id), 0.9)
    return sorted(gates.items())


@studio_flows_router.post("/flows/{flow_id}/publish")
async def publish_flow(flow_id: str, ctx: WorkspaceDep, deps: DepsDep) -> StudioFlowOut:
    """Copy the draft into an immutable `flow_versions` row (§WS1). Promotion
    gate (P7.5): with no gate-attached suites the version activates inline
    (moves `active_version_id`, re-registers an active flow's triggers). With
    gates, the candidate lands **un-activated** (`pending_gate`) and the
    tamtree-system `PromotionWorkflow` runs one `EvalRunWorkflow` per suite in
    simulate mode — it activates the version only when every suite scores
    `>= threshold`, else leaves it `blocked`. Poll `GET …/publish-status`."""
    async with _tx(deps, ctx.workspace_id) as conn:
        flow = await _fetch_flow(conn, ctx.workspace_id, flow_id)
        draft = flow.draft_definition or None
        if not draft:
            raise ApiError(409, "conflict", f"flow {flow_id} has no draft definition")
        definition = FlowDefinition.model_validate(draft)
        _validate_definition(definition, deps.registry)
        # A skill scan may have flipped since the draft was saved (P4.8).
        await _check_skill_attachments(conn, definition, deps.registry)
        # Pinned data is a draft-only authoring aid — stripped on publish
        # (§17.10), so triggered runs always execute every node for real.
        definition = definition.model_copy(update={"pinned_data": {}})

        gates = await _gate_suites(conn, ctx.workspace_id, flow_id)
        if gates:  # eval runs spend real tokens (P4.9)
            await check_budget(conn, ctx.workspace_id)

        # Serialize concurrent publishes of the same flow (UNIQUE(flow_id, version)).
        await conn.execute(text("SELECT id FROM flows WHERE id = :id FOR UPDATE"), {"id": flow_id})
        latest = (
            await conn.execute(
                text("SELECT COALESCE(MAX(version), 0) FROM flow_versions WHERE flow_id = :id"),
                {"id": flow_id},
            )
        ).scalar_one()
        candidate_version = int(latest) + 1
        version_id = str(uuid7())
        await conn.execute(
            text(
                "INSERT INTO flow_versions"
                " (id, workspace_id, flow_id, version, definition, status, published_by)"
                " VALUES (:id, :ws, :flow_id, :version, CAST(:definition AS jsonb),"
                " :status, :published_by)"
            ),
            {
                "id": version_id,
                "ws": ctx.workspace_id,
                "flow_id": flow_id,
                "version": candidate_version,
                "definition": json.dumps(definition.model_dump(mode="json", by_alias=True)),
                "status": "pending_gate" if gates else "published",
                "published_by": _session_user_id(ctx),
            },
        )

        if not gates:
            # No gate: activate inline (pre-P7.5 publish semantics).
            await conn.execute(
                text(
                    "UPDATE flows SET active_version_id = :version_id, updated_at = now()"
                    " WHERE id = :id"
                ),
                {"version_id": version_id, "id": flow_id},
            )
            if flow.is_active:
                await register_flow_triggers(
                    conn,
                    workspace_id=ctx.workspace_id,
                    flow_id=flow_id,
                    definition=definition,
                    temporal=deps.temporal,
                )
            row = await _fetch_flow(conn, ctx.workspace_id, flow_id)
            return _flow_out(row)

        # Gated: stage one eval run per suite against the candidate version,
        # then dispatch the promotion workflow to run + finalize them.
        gate_items: list[PromotionGateItem] = []
        for suite_id, threshold in gates:
            eval_run_id = str(uuid7())
            await conn.execute(
                text(
                    "INSERT INTO eval_runs (id, workspace_id, suite_id, flow_id, flow_version)"
                    " VALUES (:id, :ws, :suite_id, :flow_id, :version)"
                ),
                {
                    "id": eval_run_id,
                    "ws": ctx.workspace_id,
                    "suite_id": suite_id,
                    "flow_id": flow_id,
                    "version": candidate_version,
                },
            )
            gate_items.append(
                PromotionGateItem(eval_run_id=eval_run_id, suite_id=suite_id, threshold=threshold)
            )
        row = await _fetch_flow(conn, ctx.workspace_id, flow_id)

    if deps.temporal_system is None:
        raise ApiError(500, "internal", "temporal is unavailable")
    await deps.temporal_system.start_workflow(
        PromotionWorkflow.run,
        PromotionInput(
            workspace_id=ctx.workspace_id,
            flow_id=flow_id,
            version_id=version_id,
            candidate_version=candidate_version,
            gates=gate_items,
        ),
        id=f"promotion-{version_id}",
        task_queue=TQ_DEFAULT,
    )
    return _flow_out(row)


@studio_flows_router.post("/flows/{flow_id}/activate")
async def activate_flow(flow_id: str, ctx: WorkspaceDep, deps: DepsDep) -> StudioFlowOut:
    """Turn the published version's triggers on. Draft-only flows cannot
    activate — publish first (§6.2: triggers always execute the published
    version). Idempotent: re-activating re-converges the registrations."""
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_flow(conn, ctx.workspace_id, flow_id)
        definition = await _fetch_published_definition(conn, ctx.workspace_id, flow_id)
        if definition is None:
            raise ApiError(
                409, "conflict", f"flow {flow_id} has no published version; publish it first"
            )
        await conn.execute(
            text("UPDATE flows SET is_active = true, updated_at = now() WHERE id = :id"),
            {"id": flow_id},
        )
        await register_flow_triggers(
            conn,
            workspace_id=ctx.workspace_id,
            flow_id=flow_id,
            definition=definition,
            temporal=deps.temporal,
        )
        row = await _fetch_flow(conn, ctx.workspace_id, flow_id)
    return _flow_out(row)


@studio_flows_router.post("/flows/{flow_id}/deactivate")
async def deactivate_flow(flow_id: str, ctx: WorkspaceDep, deps: DepsDep) -> StudioFlowOut:
    """Turn triggers off and drop their registrations. Idempotent."""
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_flow(conn, ctx.workspace_id, flow_id)
        await conn.execute(
            text("UPDATE flows SET is_active = false, updated_at = now() WHERE id = :id"),
            {"id": flow_id},
        )
        await deregister_flow_triggers(
            conn, workspace_id=ctx.workspace_id, flow_id=flow_id, temporal=deps.temporal
        )
        row = await _fetch_flow(conn, ctx.workspace_id, flow_id)
    return _flow_out(row)


# -- promotion gates (P7.5) ---------------------------------------------------


def _gate_passed(run_status: str, score: float | None, threshold: float) -> bool | None:
    """A gate's verdict from its eval run: None while the run is still queued
    or running; True/False once it reaches a terminal state (fail-closed)."""
    if run_status not in ("succeeded", "failed"):
        return None
    return run_status == "succeeded" and score is not None and score >= threshold


@studio_flows_router.get("/flows/{flow_id}/publish-status")
async def get_publish_status(flow_id: str, ctx: WorkspaceDep, deps: DepsDep) -> PublishStatusOut:
    """The latest version's promotion state plus the per-suite gate breakdown
    (P7.5). The editor polls this after publish while `status` is
    `pending_gate` and renders the result once it settles."""
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_flow(conn, ctx.workspace_id, flow_id)
        version = (
            await conn.execute(
                text(
                    "SELECT version, status, eval_score FROM flow_versions"
                    " WHERE flow_id = :fid ORDER BY version DESC LIMIT 1"
                ),
                {"fid": flow_id},
            )
        ).first()
        if version is None:
            return PublishStatusOut(version=0, status="none", eval_score=None, gates=[])
        gate_rows = (
            await conn.execute(
                text(
                    "SELECT er.suite_id, s.name AS suite_name, er.status AS run_status,"
                    " er.score, COALESCE(g.threshold, 0.9) AS threshold"
                    " FROM eval_runs er JOIN eval_suites s ON s.id = er.suite_id"
                    " LEFT JOIN promotion_gates g"
                    "   ON g.suite_id = er.suite_id AND g.flow_id = er.flow_id"
                    " WHERE er.flow_id = :fid AND er.flow_version = :ver"
                    " ORDER BY s.name"
                ),
                {"fid": flow_id, "ver": version.version},
            )
        ).all()
    gates = [
        GateResultOut(
            suite_id=str(row.suite_id),
            suite_name=row.suite_name,
            threshold=float(row.threshold),
            score=float(row.score) if row.score is not None else None,
            run_status=row.run_status,
            passed=_gate_passed(
                row.run_status,
                float(row.score) if row.score is not None else None,
                float(row.threshold),
            ),
        )
        for row in gate_rows
    ]
    return PublishStatusOut(
        version=int(version.version),
        status=version.status,
        eval_score=float(version.eval_score) if version.eval_score is not None else None,
        gates=gates,
    )


@studio_flows_router.get("/flows/{flow_id}/gates")
async def list_gates(flow_id: str, ctx: WorkspaceDep, deps: DepsDep) -> PromotionGatePage:
    """The eval suites attached to this flow as publish gates (P7.5)."""
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_flow(conn, ctx.workspace_id, flow_id)
        rows = (
            await conn.execute(
                text(
                    "SELECT g.suite_id, s.name AS suite_name, g.threshold"
                    " FROM promotion_gates g JOIN eval_suites s ON s.id = g.suite_id"
                    " WHERE g.flow_id = :fid ORDER BY s.name"
                ),
                {"fid": flow_id},
            )
        ).all()
    return PromotionGatePage(
        items=[
            PromotionGateOut(
                suite_id=str(row.suite_id),
                suite_name=row.suite_name,
                threshold=float(row.threshold),
            )
            for row in rows
        ]
    )


@studio_flows_router.put("/flows/{flow_id}/gates/{suite_id}")
async def upsert_gate(
    flow_id: str, suite_id: str, body: PromotionGateIn, ctx: WorkspaceDep, deps: DepsDep
) -> PromotionGateOut:
    """Attach an eval suite as a publish gate (or update its threshold).
    Publishing then blocks unless the suite scores `>= threshold`."""
    if not 0.0 <= body.threshold <= 1.0:
        raise ApiError(422, "validation_error", "threshold must be between 0 and 1")
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_flow(conn, ctx.workspace_id, flow_id)
        suite = (
            await conn.execute(
                text("SELECT name FROM eval_suites WHERE id = :id"), {"id": suite_id}
            )
        ).first()
        if suite is None:
            raise ApiError(404, "not_found", f"eval suite {suite_id} not found")
        await conn.execute(
            text(
                "INSERT INTO promotion_gates (workspace_id, flow_id, suite_id, threshold)"
                " VALUES (:ws, :flow_id, :suite_id, :threshold)"
                " ON CONFLICT (flow_id, suite_id)"
                " DO UPDATE SET threshold = EXCLUDED.threshold"
            ),
            {
                "ws": ctx.workspace_id,
                "flow_id": flow_id,
                "suite_id": suite_id,
                "threshold": body.threshold,
            },
        )
    return PromotionGateOut(suite_id=suite_id, suite_name=suite.name, threshold=body.threshold)


@studio_flows_router.delete("/flows/{flow_id}/gates/{suite_id}", status_code=204)
async def remove_gate(flow_id: str, suite_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    """Detach an eval suite from this flow's publish gate. Idempotent."""
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_flow(conn, ctx.workspace_id, flow_id)
        await conn.execute(
            text("DELETE FROM promotion_gates WHERE flow_id = :flow_id AND suite_id = :suite_id"),
            {"flow_id": flow_id, "suite_id": suite_id},
        )
    return Response(status_code=204)


# -- draft test-run ------------------------------------------------------------


def _check_partial_run(
    definition: FlowDefinition, registry: PluginRegistry, start_node_id: str
) -> None:
    """Run-from-node preflight (P3.4): the start node must exist, and every
    upstream step feeding the partial subgraph must have pinned output —
    those steps will not execute, so their data can only come from pins."""
    if all(node.id != start_node_id for node in definition.nodes):
        raise ApiError(422, "validation_error", f"step {start_node_id!r} is not in this workflow")
    manifests = {name: impl.manifest for name, impl in registry.nodes().items()}
    _, boundary = partial_run_nodes(definition, manifests, start_node_id)
    unpinned = sorted(node_id for node_id in boundary if not definition.pinned_data.get(node_id))
    if unpinned:
        raise ApiError(
            422,
            "validation_error",
            "pin the output of every step feeding this one before running from here",
            detail=[f"step {node_id!r} has no pinned output" for node_id in unpinned],
        )


@studio_flows_router.post("/flows/{flow_id}/test-run", status_code=202)
async def test_run(
    flow_id: str, ctx: WorkspaceDep, deps: DepsDep, body: StudioTestRunIn | None = None
) -> StudioRunOut:
    """Run the draft as it stands (§6.2 editor test-run). Returns 202
    immediately — the editor follows progress on `GET /api/runs/{id}/stream`.
    With `start_node_id` (P3.4) only that node and its downstream execute;
    pinned upstream outputs are injected as pre-completed steps."""
    if deps.object_store is None:
        raise ApiError(500, "internal", "object store is unavailable")
    if deps.temporal is None:
        raise ApiError(500, "internal", "temporal is unavailable")

    async with _tx(deps, ctx.workspace_id) as conn:
        flow = await _fetch_flow(conn, ctx.workspace_id, flow_id)
        draft = flow.draft_definition or None
        if not draft:
            raise ApiError(409, "conflict", f"flow {flow_id} has no draft definition")
        definition = FlowDefinition.model_validate(draft)
        # A skill scan may have flipped since the draft was saved (P4.8).
        await _check_skill_attachments(conn, definition, deps.registry)
        await check_budget(conn, ctx.workspace_id)  # P4.9: 402 before the run
    _validate_definition(definition, deps.registry)
    start_node_id = body.start_node_id if body is not None else None
    if start_node_id is not None:
        _check_partial_run(definition, deps.registry, start_node_id)

    run_id = str(uuid7())
    snapshot_key = draft_definition_key(ctx.workspace_id, run_id)
    await deps.object_store.put_json(
        snapshot_key, definition.model_dump(mode="json", by_alias=True)
    )
    if start_node_id is not None:
        await deps.object_store.put_json(
            run_options_key(ctx.workspace_id, run_id), {"start_node_id": start_node_id}
        )
    async with _tx(deps, ctx.workspace_id) as conn:
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status,"
                " trigger_type, input_ref)"
                " VALUES (:id, :ws, :flow_id, 0, 'queued', 'api', :input_ref)"
            ),
            {"id": run_id, "ws": ctx.workspace_id, "flow_id": flow_id, "input_ref": snapshot_key},
        )

    with contextlib.suppress(WorkflowAlreadyStartedError):  # idempotent retry
        await deps.temporal.start_workflow(
            PipelineWorkflow.run,
            RunInput(
                run_id=run_id,
                flow_id=flow_id,
                flow_version=0,
                workspace_id=ctx.workspace_id,
                simulate=body.simulate if body is not None else False,
            ),
            id=f"run-{run_id}",
            task_queue=str(flow.task_queue),
        )

    async with _tx(deps, ctx.workspace_id) as conn:
        row = await _fetch_run(conn, ctx.workspace_id, run_id)
    return _studio_run_out(row)


# -- run progress ---------------------------------------------------------------


@studio_flows_router.get("/runs")
async def list_runs(
    ctx: WorkspaceDep,
    deps: DepsDep,
    flow_id: str | None = None,
    limit: int = DEFAULT_PAGE_LIMIT,
    cursor: str | None = None,
) -> StudioRunPage:
    """The executions list (P2.7): the workspace's runs newest first (uuid7
    run ids are time-ordered), optionally narrowed to one flow."""
    limit, cursor = _page_query(limit, cursor)
    if flow_id is not None:
        try:
            uuid.UUID(flow_id)
        except ValueError as error:
            raise ApiError(422, "validation_error", "invalid flow_id") from error
    where = ["r.workspace_id = :ws"]
    params: dict[str, Any] = {"ws": ctx.workspace_id, "limit": limit}
    if flow_id is not None:
        where.append("r.flow_id = :flow_id")
        params["flow_id"] = flow_id
    if cursor is not None:
        where.append("r.id < :cursor")
        params["cursor"] = cursor
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    f"{_STUDIO_RUN_SELECT} WHERE {' AND '.join(where)}"
                    " ORDER BY r.id DESC LIMIT :limit"
                ),
                params,
            )
        ).all()
    return StudioRunPage(
        items=[_studio_run_out(row) for row in rows],
        next_cursor=str(rows[-1].id) if len(rows) == limit else None,
    )


@studio_flows_router.get("/runs/{run_id}")
async def get_run(run_id: str, ctx: WorkspaceDep, deps: DepsDep) -> StudioRunOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        row = await _fetch_run(conn, ctx.workspace_id, run_id)
    return _studio_run_out(row)


@studio_flows_router.get("/runs/{run_id}/steps")
async def get_run_steps(run_id: str, ctx: WorkspaceDep, deps: DepsDep) -> StudioStepPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_run(conn, ctx.workspace_id, run_id)
        rows = (
            await conn.execute(
                text(
                    "SELECT step_index, node_id, node_type, status, output_ref,"
                    " duration_ms, error FROM run_steps"
                    " WHERE run_id = :id AND workspace_id = :ws ORDER BY step_index"
                ),
                {"id": run_id, "ws": ctx.workspace_id},
            )
        ).all()
    return StudioStepPage(items=[StepOut(**dict(row._mapping)) for row in rows])


@studio_flows_router.get("/runs/{run_id}/nodes/{node_id}/output")
async def get_node_output(
    run_id: str, node_id: str, ctx: WorkspaceDep, deps: DepsDep
) -> NodeOutputOut:
    """The output drawer's payload: the node's persisted `{port: [items]}`."""
    if deps.object_store is None:
        raise ApiError(500, "internal", "object store is unavailable")
    async with _tx(deps, ctx.workspace_id) as conn:
        await _fetch_run(conn, ctx.workspace_id, run_id)
        row = (
            await conn.execute(
                text(
                    "SELECT output_ref FROM run_steps"
                    " WHERE run_id = :run AND workspace_id = :ws AND node_id = :node"
                ),
                {"run": run_id, "ws": ctx.workspace_id, "node": node_id},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"run {run_id} has no step for node {node_id}")
    ports: dict[str, list[dict[str, Any]]] = {}
    if row.output_ref:
        payload = await deps.object_store.get_json(str(row.output_ref))
        if isinstance(payload, dict):
            ports = payload
    return NodeOutputOut(node_id=node_id, output_ref=row.output_ref, ports=ports)


# -- SSE ------------------------------------------------------------------------


def _sse_frame(entry_id: str, event_name: str, data: str) -> str:
    return f"id: {entry_id}\nevent: {event_name}\ndata: {data}\n\n"


@studio_flows_router.get("/runs/{run_id}/stream")
async def stream_run(run_id: str, request: Request, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    """§6.10 lifecycle stream as SSE. `Last-Event-ID` (header or `?after=`)
    replays from exactly that stream position; the stream ends after the
    terminal event. Finished runs whose stream has expired end after a short
    grace instead of hanging (fall back to `GET …/steps`)."""
    if deps.events is None:
        raise ApiError(500, "internal", "event stream is unavailable")
    async with _tx(deps, ctx.workspace_id) as conn:
        run = await _fetch_run(conn, ctx.workspace_id, run_id)
    terminal_at_connect = str(run.status) in TERMINAL_STATUSES
    last_event_id = request.headers.get("Last-Event-ID") or request.query_params.get("after")
    events = deps.events

    async def tail() -> AsyncIterator[str]:
        try:
            if terminal_at_connect:
                async with asyncio.timeout(FINISHED_STREAM_GRACE_S):
                    async for entry_id, event in events.subscribe_with_tokens(
                        run_id, last_event_id
                    ):
                        yield _sse_frame(entry_id, event.event, event.model_dump_json())
            else:
                async for entry_id, event in events.subscribe_with_tokens(run_id, last_event_id):
                    yield _sse_frame(entry_id, event.event, event.model_dump_json())
        except TimeoutError:
            return

    return StreamingResponse(
        tail(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# -- conversations (§6.9 studio proxy) -----------------------------------------


def _studio_deps(deps: V1Deps, workspace_id: str) -> V1Deps:
    """Session workspace scopes studio calls; `/v1` stays bootstrap-fixed."""
    return replace(deps, workspace_id=workspace_id)


@studio_flows_router.post("/conversations", status_code=201)
async def studio_create_conversation(
    body: ConversationCreate, ctx: WorkspaceDep, deps: DepsDep
) -> ConversationOut:
    return await create_conversation(body, _studio_deps(deps, ctx.workspace_id))


@studio_flows_router.post("/conversations/{conversation_id}/message", status_code=202)
async def studio_post_conversation_message(
    conversation_id: str, body: MessageIn, ctx: WorkspaceDep, deps: DepsDep
) -> MessageAccepted:
    return await post_conversation_message(
        conversation_id, body, _studio_deps(deps, ctx.workspace_id)
    )
