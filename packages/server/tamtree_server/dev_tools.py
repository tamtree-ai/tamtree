"""Dev-only managed native tools (P10.11/CW6).

`dev.action` is a harmless, no-network side-effecting tool: it just echoes the
`message` it was called with. It exists so `tamtree seed --dev` can hang a real
side-effecting tool off a crew and browser-verify the §6.8 human-in-the-loop
approval gate (park → approve/reject/edit → resume) end-to-end. `build_tool_runtime`
only registers it outside production (`TAMTREE_ENV != prod`), and only the dev
seed (which refuses under `TAMTREE_ENV=prod`) ever attaches it to a crew.
"""

from __future__ import annotations

import time
from typing import Any

from tamtree_plugin_sdk.tools import BinaryPutter, ToolLimits, ToolResult, ToolSpec

__all__ = ["DEV_ACTION_ENTRYPOINT", "DevActionRuntime"]

DEV_ACTION_ENTRYPOINT = "dev.action"


class DevActionRuntime:
    """`ToolRuntime` for the managed `dev.action` native tool — echoes its
    `message` back as a completed side effect."""

    name = DEV_ACTION_ENTRYPOINT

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
        start = time.monotonic()
        message = str(input.get("message") or "")
        return ToolResult(
            ok=True,
            output={"performed": True, "detail": {"message": message}},
            error=None,
            duration_ms=int((time.monotonic() - start) * 1000),
        )
