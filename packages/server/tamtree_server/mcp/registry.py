"""Tamtree MCP M3.1/M3.2: the tool registry.

A tool is a thin adapter over one `/v1` route (rule 1 of the plan): it names
that route, declares the same scope, and calls the route's handler in-process
with the key's context — never an HTTP loopback, which would count the key's
rate limit and concurrency permit twice. The MCP layer adds no authority of its
own, so the security review of a tool *is* the review of its REST twin; the
parity test (`test_mcp_authoring.py`) fails CI if the two drift.

Tool modules import handlers at module top, so this registry loads them on
first use, not at import: `v1.py` imports the MCP mount while it is itself
still loading.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel
from starlette.requests import Request
from tamtree_kernel.hooks import WorkspaceContext

__all__ = ["Invocation", "McpTool", "all_tools", "mcp_tool"]


@dataclass(frozen=True)
class Invocation:
    """What a tool runs with: the key's workspace-bound deps and context, and
    the `/v1/mcp` request (a handler reading headers or query params sees an
    empty, header-less request — never the MCP call's own Authorization)."""

    deps: Any  # V1Deps — typed loosely to keep this module import-light
    context: WorkspaceContext
    request: Request


ToolCall = Callable[[Invocation, Any], Awaitable[Any]]


@dataclass(frozen=True)
class McpTool:
    name: str
    description: str
    #: The REST twin, `(METHOD, path_format)` as `APIRoute` spells it.
    route: tuple[str, str]
    scope: str
    input_model: type[BaseModel]
    output_model: type[BaseModel] | None
    read_only: bool
    destructive: bool
    idempotent: bool
    #: Reaches beyond Tamtree (a credential test, a git fetch, a run).
    open_world: bool
    call: ToolCall


_REGISTRY: dict[str, McpTool] = {}


def mcp_tool(
    name: str,
    *,
    route: tuple[str, str],
    scope: str,
    input: type[BaseModel],
    output: type[BaseModel] | None = None,
    read_only: bool,
    destructive: bool = False,
    idempotent: bool = False,
    open_world: bool = False,
) -> Callable[[ToolCall], ToolCall]:
    def register(fn: ToolCall) -> ToolCall:
        if name in _REGISTRY:
            raise ValueError(f"duplicate MCP tool {name!r}")
        description = " ".join((fn.__doc__ or "").split())
        _REGISTRY[name] = McpTool(
            name=name,
            description=description,
            route=route,
            scope=scope,
            input_model=input,
            output_model=output,
            read_only=read_only,
            destructive=destructive,
            idempotent=idempotent or read_only,
            open_world=open_world,
            call=fn,
        )
        return fn

    return register


def all_tools() -> dict[str, McpTool]:
    """Every registered tool, loading the tool modules on first call."""
    from tamtree_server.mcp import tools  # noqa: F401  (registers on import)

    return _REGISTRY
