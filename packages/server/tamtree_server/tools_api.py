"""Studio tools + MCP server registration (`/api/tools`, `/api/mcp-servers`)."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_ai.mcp_client import assert_https_mcp_url
from tamtree_ai.mcp_sync import sync_mcp_server
from tamtree_sdk.hooks import WorkspaceContext
from tamtree_sdk.ids import uuid7
from tamtree_sdk.tools import ToolLimits, ToolRuntime, ToolSpec

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["tools_router"]

tools_router = APIRouter(prefix="/api", dependencies=[Depends(require_workspace)])

# §7.1 membership roles that may act on tools. Registering/marking read-only is
# an admin action (SEC-F4); the studio Inspector is a trusted-channel test-run
# (SEC-F3) any editor may drive.
_ADMIN_ROLES = {"owner", "admin"}
_EDITOR_ROLES = {"owner", "admin", "editor"}


def _require_role(ctx: WorkspaceContext, allowed: set[str]) -> None:
    if ctx.role not in allowed:
        raise ApiError(403, "forbidden", "You don't have permission to do that")


async def _tool_runtime(request: Request, deps: V1Deps) -> ToolRuntime:
    """The composite ToolRuntime, built once per process and cached on app
    state. Same wiring the worker uses (`tool_runtime_wiring.build_tool_runtime`)
    so a test-run behaves identically to a real run."""
    runtime = getattr(request.app.state, "tool_runtime", None)
    if runtime is not None:
        return runtime
    if deps.crypto is None:
        raise ApiError(503, "unavailable", "Tool testing is not available here")
    from tamtree_server.tool_runtime_wiring import build_tool_runtime

    runtime = build_tool_runtime(db_engine=deps.db, registry=deps.registry, crypto=deps.crypto)
    request.app.state.tool_runtime = runtime
    return runtime


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


def _check_uuid(value: str, what: str) -> None:
    try:
        uuid.UUID(value)
    except ValueError as error:
        raise ApiError(422, "validation_error", f"invalid {what}") from error


class McpServerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=1, max_length=2000)


class McpServerOut(BaseModel):
    id: str
    name: str
    url: str
    status: str
    last_sync_at: datetime | None
    last_error: str | None
    tool_count: int = 0
    created_at: datetime
    updated_at: datetime


class McpServerPage(BaseModel):
    items: list[McpServerOut]


class ToolOut(BaseModel):
    id: str
    name: str
    description: str
    kind: str
    side_effecting: bool
    review_status: str
    mcp_server_id: str | None = None
    mcp_server_name: str | None = None
    endpoint: str | None = None
    entrypoint: str | None = None
    flow_id: str | None = None
    input_schema: dict[str, Any] = Field(default_factory=dict)
    egress_allowlist: list[str] = Field(default_factory=list)
    spec: ToolSpec


class ToolPage(BaseModel):
    items: list[ToolOut]


# One projection for every place that returns a ToolOut (list + patch).
_TOOL_COLUMNS = (
    "t.id, t.name, t.description, t.kind::text, t.side_effecting,"
    " t.review_status::text, t.mcp_server_id, t.endpoint, t.entrypoint,"
    " t.mcp_tool_name, t.flow_id, t.input_schema, t.egress_allowlist,"
    " s.name AS mcp_server_name"
)
_TOOL_FROM = " FROM tools t LEFT JOIN mcp_servers s ON s.id = t.mcp_server_id"


class SyncResult(BaseModel):
    created: int
    updated: int
    pending_review: int
    total: int


def _tool_spec(row: Any) -> ToolSpec:
    return ToolSpec(
        id=str(row["id"]),
        kind=row["kind"],
        side_effecting=bool(row["side_effecting"]),
        endpoint=row.get("endpoint"),
        entrypoint=row.get("entrypoint") or row.get("mcp_tool_name"),
    )


def _tool_out(row: Any) -> ToolOut:
    schema = row["input_schema"]
    if isinstance(schema, str):
        schema = json.loads(schema)
    return ToolOut(
        id=str(row["id"]),
        name=str(row["name"]),
        description=str(row["description"] or ""),
        kind=str(row["kind"]),
        side_effecting=bool(row["side_effecting"]),
        review_status=str(row["review_status"]),
        mcp_server_id=str(row["mcp_server_id"]) if row["mcp_server_id"] else None,
        mcp_server_name=str(row["mcp_server_name"]) if row["mcp_server_name"] else None,
        endpoint=row.get("endpoint"),
        entrypoint=row.get("entrypoint") or row.get("mcp_tool_name"),
        flow_id=str(row["flow_id"]) if row.get("flow_id") else None,
        input_schema=schema if isinstance(schema, dict) else {},
        egress_allowlist=list(row["egress_allowlist"] or []),
        spec=_tool_spec(row),
    )


_TOOL_STATUSES = {"approved", "pending_review", "suspended"}


@tools_router.get("/tools")
async def list_tools(ctx: WorkspaceDep, deps: DepsDep, status: str = "approved") -> ToolPage:
    """Tools the workspace can use. Defaults to `approved` (what agents attach);
    `?status=all` also returns drifted/suspended tools for the review queue."""
    if status != "all" and status not in _TOOL_STATUSES:
        raise ApiError(422, "validation_error", "invalid status filter")
    where = " WHERE t.workspace_id = :workspace_id"
    params: dict[str, Any] = {"workspace_id": ctx.workspace_id}
    if status != "all":
        where += " AND t.review_status = CAST(:status AS tool_review_status)"
        params["status"] = status
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            (
                await conn.execute(
                    text("SELECT " + _TOOL_COLUMNS + _TOOL_FROM + where + " ORDER BY t.name"),
                    params,
                )
            )
            .mappings()
            .all()
        )
    return ToolPage(items=[_tool_out(row) for row in rows])


class ToolPatch(BaseModel):
    side_effecting: bool


@tools_router.patch("/tools/{tool_id}")
async def update_tool(
    tool_id: str, body: ToolPatch, ctx: WorkspaceDep, deps: DepsDep
) -> ToolOut:
    """SEC-F4: an admin marks a tool read-only (`side_effecting=false`) or
    needs-approval (`true`). Admins/owners only — it relaxes a safety gate."""
    _check_uuid(tool_id, "tool_id")
    _require_role(ctx, _ADMIN_ROLES)
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text(
                "UPDATE tools SET side_effecting = :se, updated_at = now()"
                " WHERE id = :id AND workspace_id = :workspace_id"
            ),
            {"se": body.side_effecting, "id": tool_id, "workspace_id": ctx.workspace_id},
        )
        if result.rowcount == 0:
            raise ApiError(404, "not_found", "Tool not found")
        row = (
            (
                await conn.execute(
                    text("SELECT " + _TOOL_COLUMNS + _TOOL_FROM + " WHERE t.id = :id"),
                    {"id": tool_id},
                )
            )
            .mappings()
            .one()
        )
    return _tool_out(row)


class ToolTestRequest(BaseModel):
    input: dict[str, Any] = Field(default_factory=dict)
    confirm_side_effects: bool = False


class ToolTestResult(BaseModel):
    ok: bool
    output: dict[str, Any] | None = None
    error: str | None = None
    duration_ms: int
    deduplicated: bool = False


@tools_router.post("/tools/{tool_id}/test")
async def test_tool(
    tool_id: str,
    body: ToolTestRequest,
    request: Request,
    ctx: WorkspaceDep,
    deps: DepsDep,
) -> ToolTestResult:
    """Studio Inspector (SEC-F3 trusted channel): run a tool once with the given
    input through the same runtime the worker uses. Side-effecting tools require
    an explicit confirmation and execute under a fresh idempotency key."""
    _check_uuid(tool_id, "tool_id")
    _require_role(ctx, _EDITOR_ROLES)
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            (
                await conn.execute(
                    text(
                        "SELECT id, kind::text, side_effecting, endpoint, entrypoint,"
                        " mcp_tool_name, review_status::text FROM tools"
                        " WHERE id = :id AND workspace_id = :workspace_id"
                    ),
                    {"id": tool_id, "workspace_id": ctx.workspace_id},
                )
            )
            .mappings()
            .first()
        )
    if row is None:
        raise ApiError(404, "not_found", "Tool not found")
    if row["review_status"] != "approved":
        raise ApiError(409, "conflict", "This tool is pending review — approve it before testing")

    spec = _tool_spec(row)
    idempotency_key: str | None = None
    if spec.side_effecting:
        if not body.confirm_side_effects:
            raise ApiError(
                422,
                "confirmation_required",
                "This tool performs a real action — confirm to run it",
            )
        idempotency_key = f"test:{tool_id}:{uuid7()}"

    runtime = await _tool_runtime(request, deps)
    result = await runtime.execute(
        spec,
        body.input,
        workspace_id=ctx.workspace_id,
        idempotency_key=idempotency_key,
        limits=ToolLimits(),
    )
    return ToolTestResult(
        ok=result.ok,
        output=result.output,
        error=result.error,
        duration_ms=result.duration_ms,
        deduplicated=result.deduplicated,
    )


@tools_router.get("/mcp-servers")
async def list_mcp_servers(ctx: WorkspaceDep, deps: DepsDep) -> McpServerPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            (
                await conn.execute(
                    text(
                        "SELECT s.id, s.name, s.url, s.status::text, s.last_sync_at, s.last_error,"
                        " s.created_at, s.updated_at,"
                        " (SELECT count(*) FROM tools t WHERE t.mcp_server_id = s.id) AS tool_count"
                        " FROM mcp_servers s"
                        " WHERE s.workspace_id = :workspace_id"
                        " ORDER BY s.name"
                    ),
                    {"workspace_id": ctx.workspace_id},
                )
            )
            .mappings()
            .all()
        )
    return McpServerPage(
        items=[
            McpServerOut(
                id=str(row["id"]),
                name=str(row["name"]),
                url=str(row["url"]),
                status=str(row["status"]),
                last_sync_at=row["last_sync_at"],
                last_error=row["last_error"],
                tool_count=int(row["tool_count"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]
    )


@tools_router.post("/mcp-servers", status_code=201)
async def create_mcp_server(
    body: McpServerCreate, ctx: WorkspaceDep, deps: DepsDep
) -> McpServerOut:
    try:
        url = assert_https_mcp_url(body.url)
    except ValueError as error:
        raise ApiError(422, "validation_error", str(error)) from error

    server_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        await conn.execute(
            text(
                "INSERT INTO mcp_servers (id, workspace_id, name, url)"
                " VALUES (:id, :workspace_id, :name, :url)"
            ),
            {
                "id": server_id,
                "workspace_id": ctx.workspace_id,
                "name": body.name.strip(),
                "url": url,
            },
        )
        try:
            await sync_mcp_server(
                conn,
                workspace_id=ctx.workspace_id,
                server_id=server_id,
                url=url,
            )
        except Exception as error:
            await conn.execute(
                text(
                    "UPDATE mcp_servers SET status = 'error', last_error = :error,"
                    " updated_at = now() WHERE id = :id"
                ),
                {"id": server_id, "error": str(error)[:500]},
            )
            raise ApiError(502, "upstream_error", f"MCP sync failed: {error}") from error
        row = (
            (
                await conn.execute(
                    text(
                        "SELECT id, name, url, status::text, last_sync_at, last_error,"
                        " created_at, updated_at FROM mcp_servers WHERE id = :id"
                    ),
                    {"id": server_id},
                )
            )
            .mappings()
            .one()
        )
        tool_count = (
            await conn.execute(
                text("SELECT count(*) FROM tools WHERE mcp_server_id = :id"),
                {"id": server_id},
            )
        ).scalar_one()
    return McpServerOut(
        id=str(row["id"]),
        name=str(row["name"]),
        url=str(row["url"]),
        status=str(row["status"]),
        last_sync_at=row["last_sync_at"],
        last_error=row["last_error"],
        tool_count=int(tool_count),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@tools_router.post("/mcp-servers/{server_id}/sync")
async def resync_mcp_server(server_id: str, ctx: WorkspaceDep, deps: DepsDep) -> SyncResult:
    _check_uuid(server_id, "server_id")
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            (
                await conn.execute(
                    text(
                        "SELECT url FROM mcp_servers"
                        " WHERE id = :id AND workspace_id = :workspace_id"
                    ),
                    {"id": server_id, "workspace_id": ctx.workspace_id},
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise ApiError(404, "not_found", "MCP server not found")
        try:
            stats = await sync_mcp_server(
                conn,
                workspace_id=ctx.workspace_id,
                server_id=server_id,
                url=str(row["url"]),
            )
        except Exception as error:
            await conn.execute(
                text(
                    "UPDATE mcp_servers SET status = 'error', last_error = :error,"
                    " updated_at = now() WHERE id = :id"
                ),
                {"id": server_id, "error": str(error)[:500]},
            )
            raise ApiError(502, "upstream_error", f"MCP sync failed: {error}") from error
    return SyncResult(**stats)


@tools_router.post("/mcp-servers/{server_id}/approve")
async def approve_mcp_tools(server_id: str, ctx: WorkspaceDep, deps: DepsDep) -> SyncResult:
    """Re-approve tools after rug-pull drift (SEC-F4)."""
    _check_uuid(server_id, "server_id")
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            (
                await conn.execute(
                    text(
                        "SELECT id, name, description, input_schema FROM tools"
                        " WHERE mcp_server_id = :server_id AND workspace_id = :workspace_id"
                        " AND review_status = 'pending_review'"
                    ),
                    {"server_id": server_id, "workspace_id": ctx.workspace_id},
                )
            )
            .mappings()
            .all()
        )
        for row in rows:
            schema = row["input_schema"]
            if isinstance(schema, str):
                schema = json.loads(schema)
            snapshot = {
                "name": str(row["name"]),
                "description": str(row["description"] or ""),
                "inputSchema": schema if isinstance(schema, dict) else {},
            }
            await conn.execute(
                text(
                    "UPDATE tools SET approved_snapshot = CAST(:snapshot AS jsonb),"
                    " review_status = 'approved', updated_at = now() WHERE id = :id"
                ),
                {"id": str(row["id"]), "snapshot": json.dumps(snapshot)},
            )
        await conn.execute(
            text(
                "UPDATE mcp_servers SET status = 'healthy', updated_at = now()"
                " WHERE id = :id AND workspace_id = :workspace_id"
            ),
            {"id": server_id, "workspace_id": ctx.workspace_id},
        )
    return SyncResult(created=0, updated=len(rows), pending_review=0, total=len(rows))


@tools_router.delete("/mcp-servers/{server_id}", status_code=204)
async def delete_mcp_server(server_id: str, ctx: WorkspaceDep, deps: DepsDep) -> None:
    _check_uuid(server_id, "server_id")
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM mcp_servers WHERE id = :id AND workspace_id = :workspace_id"),
            {"id": server_id, "workspace_id": ctx.workspace_id},
        )
        if result.rowcount == 0:
            raise ApiError(404, "not_found", "MCP server not found")
