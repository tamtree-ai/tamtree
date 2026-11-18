"""`/v1/mcp` — Tamtree as an MCP server (Streamable HTTP, stateless).

Two kinds of tool share the mount:

- **Authoring and management tools** (`registry.py`, `tools/`): each is the
  in-process twin of one `/v1` route, declares that route's scope, and is
  listed only to a key that holds it — an agent never sees a tool it cannot
  call (Tamtree MCP M3.2).
- **One `flow_<slug>_<id8>` tool per published pipeline** — the original
  run-only surface. Kept for keys minted before the authoring surface
  (`api_keys.mcp_flow_tools`, default on); the "Claude / MCP" preset turns it
  off and uses `flows_run`, which returns a run id instead of blocking.

The mount authenticates the key itself (it is a raw ASGI route, outside the
`/v1` APIRoute gate), applies the key's rate limits, refuses a browser
`Origin` other than this instance's (DNS-rebinding defence the MCP transport
spec requires), and refuses `admin`-scoped keys: an MCP key must name the
scopes it needs.
"""

from __future__ import annotations

import contextlib
import contextvars
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from fastapi import FastAPI
from mcp.server import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.types import CallToolResult, TextContent, Tool, ToolAnnotations
from pydantic import BaseModel, ValidationError
from sqlalchemy import text
from starlette.requests import Request
from starlette.types import Receive, Scope, Send
from tamtree_engine import PipelineWorkflow, RunInput, trigger_input_key
from tamtree_kernel.hooks import WorkspaceContext
from tamtree_kernel.ids import uuid7
from temporalio.exceptions import WorkflowAlreadyStartedError

from tamtree_server.audit import KEY_AUDIT_EXTRAS, record_audit
from tamtree_server.budget_gate import budget_block
from tamtree_server.concurrency import CONCURRENCY_LIMIT_MESSAGE, concurrency_exceeded
from tamtree_server.mcp.registry import Invocation, McpTool, all_tools

if TYPE_CHECKING:
    from tamtree_server.authz import Authz
    from tamtree_server.v1 import V1Deps

__all__ = ["MCP_TOOL_SCOPE", "mcp_http_endpoint", "mcp_lifespan"]


@dataclass(frozen=True)
class _Session:
    """What one `/v1/mcp` request resolved to (contextvar payload)."""

    deps: Any  # V1Deps, bound to the key's workspace
    context: WorkspaceContext
    flow_tools: bool
    scope: dict[str, Any]
    authz: Authz  # the key's grants, decided through `authz.Authz`


_session_var: contextvars.ContextVar[_Session | None] = contextvars.ContextVar(
    "mcp_session", default=None
)
_server = Server("tamtree")

#: H4 (D-S4): every per-flow tool runs a published flow, which on REST is
#: `POST /v1/flows/{id}/run` — `run:flow`. A key that cannot run a flow sees
#: none. `admin` keys never reach here (refused at the mount).
MCP_TOOL_SCOPE = "run:flow"


def _has(session: _Session, scope: str) -> bool:
    """Held on the whole workspace. A tool calls a `/v1` handler directly, past
    the route gate and its per-project target check, so a key holding the scope
    on some projects only is refused here (authz A6). Under the core's role
    table every grant is workspace-wide, so this is the same as `can`."""
    return session.authz.wide(scope)


def _tool_definition(tool: McpTool) -> Tool:
    output_schema = (
        tool.output_model.model_json_schema(mode="serialization")
        if tool.output_model is not None
        else None
    )
    return Tool(
        name=tool.name,
        description=tool.description,
        inputSchema=tool.input_model.model_json_schema(),
        outputSchema=output_schema,
        annotations=ToolAnnotations(
            readOnlyHint=tool.read_only,
            destructiveHint=tool.destructive,
            idempotentHint=tool.idempotent,
            openWorldHint=tool.open_world,
        ),
    )


@_server.list_tools()  # type: ignore[no-untyped-call,untyped-decorator]
async def _list_tools() -> list[Tool]:
    session = _session_var.get()
    if session is None:
        return []
    context = session.context
    tools = [
        _tool_definition(tool)
        for tool in sorted(all_tools().values(), key=lambda t: t.name)
        if _has(session, tool.scope)
    ]
    if session.flow_tools and _has(session, MCP_TOOL_SCOPE):
        flows = await _published_flows(session.deps, context.workspace_id)
        tools.extend(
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
        )
    return tools


def _error_result(code: str, message: str, detail: Any = None) -> CallToolResult:
    payload = {"error": {"code": code, "message": message, "detail": detail}}
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(payload, default=str))],
        isError=True,
    )


def _ok_result(result: Any) -> CallToolResult:
    if isinstance(result, BaseModel):
        structured = result.model_dump(mode="json")
    elif isinstance(result, dict):
        structured = result
    else:
        structured = {"result": result}
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(structured, default=str))],
        structuredContent=structured,
    )


def _invocation_request(session: _Session) -> Request:
    """A header-less request on the mount's app: handlers that read query
    params or an `Idempotency-Key` see none, and never the caller's bearer."""
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/v1/mcp",
        "raw_path": b"/v1/mcp",
        "query_string": b"",
        "headers": [],
        "app": session.scope.get("app"),
        "server": session.scope.get("server"),
        "scheme": session.scope.get("scheme", "http"),
        "root_path": "",
        "client": session.scope.get("client"),
    }
    request = Request(scope)
    # A handler deciding in-line (`require_scope`) reads the key's grants here.
    request.state.authz = session.authz
    return request


async def _call_registered(session: _Session, tool: McpTool, arguments: dict[str, Any]) -> Any:
    from tamtree_server.v1 import ApiError

    if not _has(session, tool.scope):
        return _error_result("forbidden", f"API key lacks the '{tool.scope}' scope")
    try:
        args = tool.input_model.model_validate(arguments)
    except ValidationError as error:
        return _error_result(
            "validation_error",
            "invalid arguments",
            [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()],
        )
    invocation = Invocation(
        deps=session.deps, context=session.context, request=_invocation_request(session)
    )
    try:
        result = await tool.call(invocation, args)
    except ApiError as error:
        detail = error.detail
        issues = getattr(error, "issues", None)
        if issues:
            detail = {
                "messages": error.detail,
                "issues": [issue.to_error_record().problem_details() for issue in issues],
            }
        return _error_result(error.code, error.message, detail)
    except ValidationError as error:
        return _error_result(
            "validation_error",
            "the request is not valid",
            [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()],
        )
    return _ok_result(result)


@_server.call_tool(validate_input=False)  # type: ignore[untyped-decorator]
async def _call_tool(name: str, arguments: dict[str, Any] | None) -> Any:
    session = _session_var.get()
    if session is None:
        return _error_result("unavailable", "server unavailable")
    tool = all_tools().get(name)
    if tool is not None:
        return await _call_registered(session, tool, arguments or {})
    return await _call_flow_tool(session, name, arguments)


async def _call_flow_tool(
    session: _Session, name: str, arguments: dict[str, Any] | None
) -> list[TextContent]:
    context = session.context
    if not _has(session, MCP_TOOL_SCOPE):
        # An MCP error payload, not a 401: the session stays usable, exactly as
        # a REST call without the scope gets a 403 and the key keeps working.
        message = f"API key lacks the '{MCP_TOOL_SCOPE}' scope"
        return [TextContent(type="text", text=json.dumps({"error": message}))]
    if not session.flow_tools:
        return [TextContent(type="text", text=json.dumps({"error": f"unknown tool {name!r}"}))]
    flows = await _published_flows(session.deps, context.workspace_id)
    by_name = {_flow_tool_name(str(row["name"]), str(row["id"])): row for row in flows}
    flow = by_name.get(name)
    if flow is None:
        return [TextContent(type="text", text=json.dumps({"error": f"unknown tool {name!r}"}))]
    payload = arguments or {}
    trigger_input = payload.get("input", payload)
    if not isinstance(trigger_input, dict):
        trigger_input = {"value": trigger_input}
    result = await _execute_flow(session.deps, str(flow["id"]), trigger_input, context)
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


def _origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}".lower()


def origin_allowed(origin: str | None) -> bool:
    """M1.5: no `Origin` (a CLI or server-side client) is allowed; a browser
    `Origin` must be this instance's own public origin."""
    if origin is None:
        return True
    from tamtree_server.settings import current_settings

    return origin.strip().lower() == _origin_of(current_settings().public_url)  # R14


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
    if not origin_allowed(request.headers.get("origin")):
        await _send_json_error(
            send,
            status=403,
            code="forbidden",
            message="this Origin may not call /v1/mcp",
        )
        return
    # SEC-A5: `/v1/mcp` is a raw ASGI mount, so validate the API key here —
    # mirroring the `/v1` header contract — before delegating to the MCP
    # session manager, and scope every handler to the key's workspace.
    from tamtree_server.auth import api_key_context
    from tamtree_server.authz import Authz, key_is_wildcard, policy_of

    token = _bearer_token(request)
    policy = policy_of(deps.registry)
    auth = await api_key_context(deps.db, token, policy) if token is not None else None
    if auth is None:
        await _send_json_error(
            send, status=401, code="unauthorized", message="a valid API key is required"
        )
        return
    if key_is_wildcard(auth):
        await _send_json_error(
            send,
            status=403,
            code="forbidden",
            message=(
                "admin-scoped keys are refused on /v1/mcp: mint a key that names the"
                " scopes it needs (the 'Claude / MCP' preset)"
            ),
        )
        return
    # M3: the key's P9.7 limits, as the `/v1` APIRoute gate enforces them — same
    # limiter, same 429 envelope. The part A per-workspace concurrent-run quota
    # is enforced separately, at run creation.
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
    session = _Session(
        deps=replace(deps, workspace_id=auth.context.workspace_id),
        context=auth.context,
        flow_tools=auth.mcp_flow_tools,
        scope=dict(scope),
        authz=Authz(auth.context, auth.grants, auth.resource_scoped),
    )
    session_token = _session_var.set(session)
    extras_token = KEY_AUDIT_EXTRAS.set({"surface": "mcp", "created_by": auth.created_by})
    try:
        await manager.handle_request(scope, receive, send)
    finally:
        KEY_AUDIT_EXTRAS.reset(extras_token)
        _session_var.reset(session_token)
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
