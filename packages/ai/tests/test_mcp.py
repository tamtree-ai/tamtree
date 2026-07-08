"""P5.5 MCP client runtime tests."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from tamtree_ai.mcp_client import (
    McpHttpToolRuntime,
    assert_https_mcp_url,
    list_remote_tools,
)
from tamtree_ai.tool_runtime import CompositeToolRuntime
from tamtree_sdk.tools import ToolLimits, ToolSpec

pytestmark = pytest.mark.asyncio


async def test_assert_https_mcp_url_rejects_plain_http() -> None:
    with pytest.raises(ValueError, match="https"):
        assert_https_mcp_url("http://evil.test/mcp")


async def test_list_remote_tools_uses_mcp_session() -> None:
    with patch("tamtree_ai.mcp_client._open_session") as open_session:
        session = AsyncMock()
        session.list_tools.return_value = type(
            "Listed",
            (),
            {
                "tools": [
                    type(
                        "Tool",
                        (),
                        {"name": "echo", "description": "Echo", "inputSchema": {}},
                    )()
                ]
            },
        )()
        open_session.return_value.__aenter__.return_value = session
        tools = await list_remote_tools("https://fixture.test/mcp")
        assert tools[0]["name"] == "echo"


async def test_mcp_runtime_calls_remote_tool() -> None:
    with patch("tamtree_ai.mcp_client._open_session") as open_session:
        session = AsyncMock()
        response = type(
            "Response",
            (),
            {"content": [type("Block", (), {"text": "echo:hi"})()], "isError": False},
        )()
        session.call_tool.return_value = response
        open_session.return_value.__aenter__.return_value = session
        runtime = McpHttpToolRuntime()
        result = await runtime.execute(
            ToolSpec(
                id="echo",
                kind="mcp_external",
                endpoint="https://fixture.test/mcp",
                entrypoint="echo",
            ),
            {"message": "hi"},
            workspace_id="ws_test",
            idempotency_key=None,
            limits=ToolLimits(),
        )
        assert result.ok is True
        assert "echo:hi" in json.dumps(result.output)


async def test_mcp_runtime_injects_resolved_auth_headers() -> None:
    captured: dict[str, Any] = {}

    def _fake_open(url: str, *, http_client: Any = None, headers: Any = None) -> Any:
        captured["headers"] = headers
        cm = AsyncMock()
        session = AsyncMock()
        session.call_tool.return_value = type(
            "Response",
            (),
            {"content": [type("Block", (), {"text": "ok"})()], "isError": False},
        )()
        cm.__aenter__.return_value = session
        return cm

    async def resolver(tool: ToolSpec, workspace_id: str) -> dict[str, str]:
        assert tool.mcp_server_id == "srv-1"
        assert workspace_id == "ws_test"
        return {"Authorization": "Bearer secret-token"}

    with patch("tamtree_ai.mcp_client._open_session", side_effect=_fake_open):
        runtime = McpHttpToolRuntime(auth_resolver=resolver)
        result = await runtime.execute(
            ToolSpec(
                id="t",
                kind="mcp_external",
                endpoint="https://fixture.test/mcp",
                entrypoint="echo",
                mcp_server_id="srv-1",
            ),
            {},
            workspace_id="ws_test",
            idempotency_key=None,
            limits=ToolLimits(),
        )
    assert result.ok is True
    assert captured["headers"] == {"Authorization": "Bearer secret-token"}


async def test_composite_runtime_deduplicates_side_effects() -> None:
    calls = 0

    class _Store:
        def __init__(self) -> None:
            self._data: dict[str, dict[str, Any]] = {}

        async def get(self, key: str) -> dict[str, Any] | None:
            return self._data.get(key)

        async def put(self, key: str, result: dict[str, Any], ttl_s: int) -> None:
            del ttl_s
            self._data[key] = result

    class _Mcp:
        async def execute(self, *args: Any, **kwargs: Any) -> Any:
            nonlocal calls
            calls += 1
            from tamtree_sdk.tools import ToolResult

            return ToolResult(ok=True, output={"n": calls}, error=None, duration_ms=1)

    store = _Store()
    runtime = CompositeToolRuntime(idempotency_factory=lambda _ws: store)
    object.__setattr__(runtime, "_mcp", _Mcp())
    tool = ToolSpec(id="t1", kind="mcp_external", side_effecting=True, endpoint="https://x/mcp")
    first = await runtime.execute(
        tool, {}, workspace_id="ws_a", idempotency_key="k1", limits=ToolLimits()
    )
    second = await runtime.execute(
        tool, {}, workspace_id="ws_a", idempotency_key="k1", limits=ToolLimits()
    )
    assert first.deduplicated is False
    assert second.deduplicated is True
    assert calls == 1
