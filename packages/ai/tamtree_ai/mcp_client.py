"""MCP client transport + `McpHttpToolRuntime` (§17.6, WS2, SEC-F4)."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import urlparse

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from tamtree_sdk.tools import BinaryPutter, ToolLimits, ToolResult, ToolSpec

__all__ = [
    "McpHttpToolRuntime",
    "assert_https_mcp_url",
    "list_remote_tools",
    "tool_snapshot",
]


def assert_https_mcp_url(url: str) -> str:
    """SEC-F4: MCP registration requires HTTPS."""
    parsed = urlparse(url.strip())
    if parsed.scheme != "https":
        raise ValueError("MCP server URL must use https")
    if not parsed.netloc:
        raise ValueError("MCP server URL must include a host")
    return url.strip().rstrip("/")


# The only annotation hints MCP's spec defines. §3.2: these are self-reported
# by a possibly-untrusted server and must never be relied on for a security
# decision — they sort and pre-select a human's review, nothing more.
_ANNOTATION_KEYS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")


def _normalize_annotations(raw: Any) -> dict[str, bool]:
    """A remote server's `annotations` are arbitrary input: coerce to a plain
    dict of the four known boolean hints, dropping unknown keys and anything
    that isn't actually a bool (including `null`), so nothing malformed ever
    reaches the stored snapshot."""
    if hasattr(raw, "model_dump"):
        raw = raw.model_dump()
    if not isinstance(raw, dict):
        return {}
    return {key: raw[key] for key in _ANNOTATION_KEYS if isinstance(raw.get(key), bool)}


def tool_snapshot(tool: Any) -> dict[str, Any]:
    schema = getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", None) or {}
    return {
        "name": str(getattr(tool, "name", "")),
        "description": str(getattr(tool, "description", "") or ""),
        "inputSchema": schema if isinstance(schema, dict) else {},
        "annotations": _normalize_annotations(getattr(tool, "annotations", None)),
    }


@asynccontextmanager
async def _open_session(
    url: str,
    *,
    http_client: httpx.AsyncClient | None = None,
    headers: dict[str, str] | None = None,
) -> AsyncIterator[ClientSession]:
    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(
        timeout=httpx.Timeout(30.0, read=300.0),
        follow_redirects=False,
        headers=headers or None,
    )
    try:
        async with (
            streamable_http_client(url, http_client=client) as (read, write, _),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            yield session
    finally:
        if owns_client:
            await client.aclose()


async def list_remote_tools(
    url: str,
    *,
    http_client: httpx.AsyncClient | None = None,
    headers: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    endpoint = assert_https_mcp_url(url)
    async with _open_session(endpoint, http_client=http_client, headers=headers) as session:
        listed = await session.list_tools()
        return [tool_snapshot(tool) for tool in listed.tools]


# Resolves a server's stored credential into auth headers at call time, given
# the tool and its workspace. Injected by the server/worker wiring so this
# package stays free of DB/credential concerns — and so secrets never live on
# the ToolSpec or in graph state.
AuthResolver = Callable[[ToolSpec, str], Awaitable[dict[str, str]]]


class McpHttpToolRuntime:
    """§17.6 `ToolRuntime` for `kind='mcp_external'`."""

    name = "mcp_http"

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient | None = None,
        auth_resolver: AuthResolver | None = None,
    ) -> None:
        self._http_client = http_client
        self._auth_resolver = auth_resolver

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: BinaryPutter | None = None,
    ) -> ToolResult:
        del idempotency_key, limits, binary_store
        started = time.monotonic()
        endpoint = tool.endpoint
        if not endpoint:
            return _fail("mcp_external tool missing endpoint", started)
        mcp_tool_name = tool.entrypoint or tool.id
        try:
            endpoint = assert_https_mcp_url(endpoint)
        except ValueError as error:
            return _fail(str(error), started)

        headers: dict[str, str] = {}
        if self._auth_resolver is not None:
            try:
                headers = await self._auth_resolver(tool, workspace_id)
            except Exception as error:  # a broken credential shouldn't crash the run
                return _fail(f"could not resolve MCP credentials: {error}", started)

        payload = {key: value for key, value in input.items() if not key.startswith("__")}
        try:
            async with _open_session(
                endpoint, http_client=self._http_client, headers=headers or None
            ) as session:
                response = await session.call_tool(str(mcp_tool_name), payload)
        except (ValueError, httpx.HTTPError) as error:
            return _fail(str(error), started)

        content_blocks: list[str] = []
        for block in response.content:
            text = getattr(block, "text", None)
            content_blocks.append(str(text if text is not None else block))
        output = {"content": content_blocks, "isError": bool(response.isError)}
        return ToolResult(
            ok=not bool(response.isError),
            output=output,
            error=None if not response.isError else "\n".join(content_blocks),
            duration_ms=int((time.monotonic() - started) * 1000),
        )


def _fail(message: str, started: float) -> ToolResult:
    return ToolResult(
        ok=False,
        output=None,
        error=message,
        duration_ms=int((time.monotonic() - started) * 1000),
    )
