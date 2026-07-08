"""§17.6 Tool runtime — the only path through which tools execute.

Idempotency (TD2/A2): side-effecting tools require a key; the runtime
deduplicates via the `IdempotencyStore` (§17.8; v1 default: Postgres) and
returns the stored result with `deduplicated=True` on replay. The runtime
refuses `side_effecting=True` without a key (contract-tested).
"""

from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel


class ToolLimits(BaseModel):
    timeout_s: int = 60
    memory_mb: int = 512
    allow_network: bool = False
    egress_allowlist: list[str] = []


class ToolSpec(BaseModel):
    id: str
    kind: Literal["native", "mcp_external", "community", "code"]
    side_effecting: bool = False
    # SEC-F3 (§6.8): per-attachment opt-out of the untrusted-channel HiL
    # approval gate — explicit and per tool, never global.
    allow_autonomous: bool = False
    endpoint: str | None = None  # mcp_external
    entrypoint: str | None = None  # native/community/code
    # mcp_external: the registered server this tool belongs to, so the runtime
    # can resolve the server's stored credential (auth headers) at call time
    # without the secret ever entering the ToolSpec / graph state.
    mcp_server_id: str | None = None


class ToolResult(BaseModel):
    ok: bool
    output: dict[str, Any] | None
    error: str | None
    duration_ms: int
    deduplicated: bool = False


@runtime_checkable
class ToolRuntime(Protocol):
    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
    ) -> ToolResult: ...
