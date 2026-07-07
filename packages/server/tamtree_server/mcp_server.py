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
from tamtree_sdk.ids import uuid7
from temporalio.exceptions import WorkflowAlreadyStartedError

if TYPE_CHECKING:
    from tamtree_server.v1 import V1Deps

__all__ = ["mcp_http_endpoint", "mcp_lifespan"]

_deps_var: contextvars.ContextVar[V1Deps | None] = contextvars.ContextVar("mcp_deps", default=None)
_server = Server("tamtree")


@_server.list_tools()  # type: ignore[no-untyped-call,untyped-decorator]
async def _list_tools() -> list[Tool]:
    deps = _deps_var.get()
    if deps is None:
        return []
    flows = await _published_flows(deps)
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
    if deps is None:
        return [TextContent(type="text", text=json.dumps({"error": "server unavailable"}))]
    flows = await _published_flows(deps)
    by_name = {_flow_tool_name(str(row["name"]), str(row["id"])): row for row in flows}
    flow = by_name.get(name)
    if flow is None:
        return [TextContent(type="text", text=json.dumps({"error": f"unknown tool {name!r}"}))]
    payload = arguments or {}
    trigger_input = payload.get("input", payload)
    if not isinstance(trigger_input, dict):
        trigger_input = {"value": trigger_input}
    result = await _execute_flow(deps, str(flow["id"]), trigger_input)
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


async def mcp_http_endpoint(scope: Scope, receive: Receive, send: Send) -> None:
    request = Request(scope, receive)
    manager = getattr(request.app.state, "mcp_manager", None)
    if manager is None:
        response = json.dumps(
            {"error": {"code": "unavailable", "message": "MCP session manager is not running"}}
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 503,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": response})
        return
    deps: V1Deps | None = request.app.state.v1
    if deps is None:
        response = json.dumps(
            {"error": {"code": "unavailable", "message": "API dependencies are not configured"}}
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 503,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": response})
        return
    token = _deps_var.set(deps)
    try:
        await manager.handle_request(scope, receive, send)
    finally:
        _deps_var.reset(token)


async def _published_flows(deps: V1Deps) -> list[Any]:
    async with deps.db.connect() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": deps.workspace_id},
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
                    {"workspace_id": deps.workspace_id},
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


async def _execute_flow(deps: V1Deps, flow_id: str, trigger_input: dict[str, Any]) -> str:
    if deps.temporal is None:
        return json.dumps({"error": "execution backend unavailable"})
    if deps.object_store is None:
        return json.dumps({"error": "object store unavailable"})

    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": deps.workspace_id},
        )
        flow = (
            await conn.execute(
                text(
                    "SELECT f.task_queue, v.version"
                    " FROM flows f JOIN flow_versions v ON v.id = f.active_version_id"
                    " WHERE f.id = :id AND f.workspace_id = :workspace_id"
                ),
                {"id": flow_id, "workspace_id": deps.workspace_id},
            )
        ).first()
    if flow is None:
        return json.dumps({"error": f"flow {flow_id!r} not found or unpublished"})

    run_id = str(uuid7())
    input_ref = trigger_input_key(deps.workspace_id, run_id)
    await deps.object_store.put_json(input_ref, {"main": [{"json": trigger_input}]})
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": deps.workspace_id},
        )
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status,"
                " trigger_type, input_ref)"
                " VALUES (:id, :ws, :flow_id, :version, 'queued', 'api', :input_ref)"
            ),
            {
                "id": run_id,
                "ws": deps.workspace_id,
                "flow_id": flow_id,
                "version": int(flow.version),
                "input_ref": input_ref,
            },
        )

    with contextlib.suppress(WorkflowAlreadyStartedError):
        await deps.temporal.start_workflow(
            PipelineWorkflow.run,
            RunInput(
                run_id=run_id,
                workspace_id=deps.workspace_id,
                flow_id=flow_id,
                flow_version=int(flow.version),
            ),
            id=f"run-{run_id}",
            task_queue=str(flow.task_queue),
        )

    handle = deps.temporal.get_workflow_handle(f"run-{run_id}")
    output = await handle.result()
    return json.dumps({"run_id": run_id, "status": output.status})
