"""Tamtree as an MCP server — published flows exposed as tools at `/v1/mcp`."""

from __future__ import annotations

import contextlib
import contextvars
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any

from fastapi import FastAPI
from mcp.server import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.types import TextContent, Tool
from sqlalchemy import text
from starlette.requests import Request
from starlette.types import Receive, Scope, Send
from tamtree_engine import PipelineWorkflow, RunInput, trigger_input_key
from tamtree_kernel.hooks import WorkspaceContext
from tamtree_kernel.ids import uuid7
from temporalio.exceptions import WorkflowAlreadyStartedError

from tamtree_server.audit import record_audit
from tamtree_server.budget_gate import budget_block
from tamtree_server.concurrency import CONCURRENCY_LIMIT_MESSAGE, concurrency_exceeded

if TYPE_CHECKING:
    from tamtree_server.v1 import V1Deps

__all__ = ["mcp_http_endpoint", "mcp_lifespan"]

_deps_var: contextvars.ContextVar[V1Deps | None] = contextvars.ContextVar("mcp_deps", default=None)
# The key's context is resolved per request from the authenticated API key
# (SEC-A5) — never the app-wide default — so a session only ever sees its own
# tenant, and only what the key's scopes allow (H4).
_context_var: contextvars.ContextVar[WorkspaceContext | None] = contextvars.ContextVar(
    "mcp_context", default=None
)
_server = Server("tamtree")

#: H4 (D-S4): every tool here runs a published flow, which on REST is
#: `POST /v1/flows/{id}/run` — `run:flow`. Listing the tools is how a client
#: finds what it may run, so it asks for the same scope: a key that cannot run a
#: flow sees none. `admin` covers every scope, as on `/v1`.
MCP_TOOL_SCOPE = "run:flow"


def _may_run_flows(context: WorkspaceContext) -> bool:
    return MCP_TOOL_SCOPE in context.scopes or "admin" in context.scopes


@_server.list_tools()  # type: ignore[no-untyped-call,untyped-decorator]
async def _list_tools() -> list[Tool]:
    deps = _deps_var.get()
    context = _context_var.get()
    if deps is None or context is None or not _may_run_flows(context):
        return []
    workspace_id = context.workspace_id
    flows = await _published_flows(deps, workspace_id)
    return [
        Tool(
            name=_flow_tool_name(str(flow["name"]), str(flow["id"])),
            description=f"Run published Tamtree flow {flow['name']}",
            inputSchema={
                "type": "object",
                "properties": {
                    "input": {
                        "type": "object",
                        "description": "Trigger payload passed to the flow.",
                    }
                },
            },
        )
        for flow in flows
    ]


@_server.call_tool()  # type: ignore[untyped-decorator]
async def _call_tool(name: str, arguments: dict[str, Any] | None) -> list[TextContent]:
    deps = _deps_var.get()
    context = _context_var.get()
    if deps is None or context is None:
        return [TextContent(type="text", text=json.dumps({"error": "server unavailable"}))]
    if not _may_run_flows(context):
        # An MCP error payload, not a 401: the session stays usable, exactly as
        # a REST call without the scope gets a 403 and the key keeps working.
        message = f"API key lacks the '{MCP_TOOL_SCOPE}' scope"
        return [TextContent(type="text", text=json.dumps({"error": message}))]
    workspace_id = context.workspace_id
    flows = await _published_flows(deps, workspace_id)
    by_name = {_flow_tool_name(str(row["name"]), str(row["id"])): row for row in flows}
    flow = by_name.get(name)
    if flow is None:
        return [TextContent(type="text", text=json.dumps({"error": f"unknown tool {name!r}"}))]
    payload = arguments or {}
    trigger_input = payload.get("input", payload)
    if not isinstance(trigger_input, dict):
        trigger_input = {"value": trigger_input}
    result = await _execute_flow(deps, str(flow["id"]), trigger_input, context)
    return [TextContent(type="text", text=result)]


@asynccontextmanager
async def mcp_lifespan(app: FastAPI) -> AsyncIterator[None]:
    manager = StreamableHTTPSessionManager(_server, stateless=True)
    async with manager.run():
        app.state.mcp_manager = manager
        try:
            yield
        finally:
            app.state.mcp_manager = None


async def _send_json_error(send: Send, *, status: int, code: str, message: str) -> None:
    body = json.dumps({"error": {"code": code, "message": message}}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json")],
        }
    )
    await send({"type": "http.response.body", "body": body})


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization")
    if not header:
        return None
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return value.strip()


async def _handle_mcp_http(scope: Scope, receive: Receive, send: Send) -> None:
    request = Request(scope, receive)
    manager = getattr(request.app.state, "mcp_manager", None)
    if manager is None:
        await _send_json_error(
            send, status=503, code="unavailable", message="MCP session manager is not running"
        )
        return
    deps: V1Deps | None = request.app.state.v1
    if deps is None:
        await _send_json_error(
            send, status=503, code="unavailable", message="API dependencies are not configured"
        )
        return
    # SEC-A5: `/v1/mcp` is a raw ASGI mount, so validate the API key here —
    # mirroring the `/v1` header contract — before delegating to the MCP
    # session manager, and scope every handler to the key's workspace.
    from tamtree_server.auth import api_key_context

    token = _bearer_token(request)
    auth = await api_key_context(deps.db, token) if token is not None else None
    if auth is None:
        await _send_json_error(
            send, status=401, code="unauthorized", message="a valid API key is required"
        )
        return
    # M3: the key's P9.7 limits, as the `/v1` APIRoute gate enforces them — same
    # limiter, same 429 envelope. The part A per-workspace concurrent-run quota
    # is enforced separately, at run creation inside `_execute_flow`.
    from tamtree_server.ratelimit import KeyRateLimiter, RateLimited
    from tamtree_server.v1 import ApiError

    limiter: KeyRateLimiter | None = getattr(request.app.state, "rate_limiter", None)
    holds_permit = False
    if limiter is not None and auth.limits.enforced():
        try:
            holds_permit = (await limiter.admit(auth.limits)).permit
        except RateLimited as error:
            detail = (
                {"retry_after_s": error.retry_after_s} if error.retry_after_s is not None else None
            )
            await ApiError(429, error.code, error.message, detail=detail).response()(
                scope, receive, send
            )
            return
    deps_token = _deps_var.set(deps)
    context_token = _context_var.set(auth.context)
    try:
        await manager.handle_request(scope, receive, send)
    finally:
        _deps_var.reset(deps_token)
        _context_var.reset(context_token)
        if holds_permit and limiter is not None:
            await limiter.release(auth.limits)


class _McpAsgiApp:
    """Raw ASGI app for the `/v1/mcp` mount. Being a callable instance (not a
    function) makes Starlette's `Route` treat it as an ASGI app and hand it the
    untouched `(scope, receive, send)` the `mcp` manager needs."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await _handle_mcp_http(scope, receive, send)


mcp_http_endpoint = _McpAsgiApp()


async def _published_flows(deps: V1Deps, workspace_id: str) -> list[Any]:
    async with deps.db.connect() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        rows = (
            (
                await conn.execute(
                    text(
                        "SELECT f.id, f.name FROM flows f"
                        " WHERE f.workspace_id = :workspace_id"
                        " AND f.active_version_id IS NOT NULL"
                        " AND f.flow_type = 'pipeline'"
                        " ORDER BY f.name"
                    ),
                    {"workspace_id": workspace_id},
                )
            )
            .mappings()
            .all()
        )
    return list(rows)


def _flow_tool_name(flow_name: str, flow_id: str) -> str:
    slug = "".join(ch if ch.isalnum() else "_" for ch in flow_name.lower()).strip("_")
    slug = slug[:40] or "flow"
    return f"flow_{slug}_{flow_id[:8]}"


async def _execute_flow(
    deps: V1Deps, flow_id: str, trigger_input: dict[str, Any], context: WorkspaceContext
) -> str:
    workspace_id = context.workspace_id
    if deps.temporal is None:
        return json.dumps({"error": "execution backend unavailable"})
    if deps.object_store is None:
        return json.dumps({"error": "object store unavailable"})

    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        flow = (
            await conn.execute(
                text(
                    "SELECT f.task_queue, v.version"
                    " FROM flows f JOIN flow_versions v ON v.id = f.active_version_id"
                    " WHERE f.id = :id AND f.workspace_id = :workspace_id"
                ),
                {"id": flow_id, "workspace_id": workspace_id},
            )
        ).first()
    if flow is None:
        return json.dumps({"error": f"flow {flow_id!r} not found or unpublished"})

    run_id = str(uuid7())
    input_ref = trigger_input_key(workspace_id, run_id)
    await deps.object_store.put_json(input_ref, {"main": [{"json": trigger_input}]})
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        # P4.9 budget kill-switch, then the P9.7 concurrent-run quota — both
        # in the INSERT's own transaction, same order as the other admission
        # surfaces. MCP tool calls surface refusals as protocol error payloads
        # (the same shape as the errors above), and carry the gate's own
        # message so decision 1's refusal reads as "N calls could not be
        # priced" here too rather than as a spent budget it is not.
        block = await budget_block(conn, workspace_id)
        if block is not None:
            return json.dumps({"error": block.message})
        if await concurrency_exceeded(conn, workspace_id):
            return json.dumps({"error": CONCURRENCY_LIMIT_MESSAGE})
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status,"
                " trigger_type, input_ref)"
                " VALUES (:id, :ws, :flow_id, :version, 'queued', 'api', :input_ref)"
            ),
            {
                "id": run_id,
                "ws": workspace_id,
                "flow_id": flow_id,
                "version": int(flow.version),
                "input_ref": input_ref,
            },
        )
        # SEC-H1 run trigger, atomic with the run row, attributed to the key
        # that made the call (H4) — its `api_key:{prefix}` principal and scopes.
        await record_audit(
            conn,
            context,
            action="run.trigger",
            target_type="flow",
            target_id=flow_id,
            metadata={"run_id": run_id, "trigger": "api", "surface": "mcp"},
        )

    with contextlib.suppress(WorkflowAlreadyStartedError):
        await deps.temporal.start_workflow(
            PipelineWorkflow.run,
            RunInput(
                run_id=run_id,
                workspace_id=workspace_id,
                flow_id=flow_id,
                flow_version=int(flow.version),
            ),
            id=f"run-{run_id}",
            task_queue=str(flow.task_queue),
        )

    handle = deps.temporal.get_workflow_handle(f"run-{run_id}")
    output = await handle.result()
    return json.dumps({"run_id": run_id, "status": output.status})
