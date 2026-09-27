"""Dummy runtime through the §17.6 contract base (refusal + dedup are normative)."""

from typing import Any

from tamtree_kernel.tools import accepts_binary_store
from tamtree_plugin_sdk import BinaryPutter, ToolLimits, ToolResult, ToolRuntime, ToolSpec
from tamtree_plugin_sdk.testing import ToolRuntimeContract


class DummyToolRuntime:
    def __init__(self) -> None:
        self._ledger: dict[str, ToolResult] = {}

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
        if tool.side_effecting and idempotency_key is None:
            raise ValueError(f"tool {tool.id!r} is side-effecting: idempotency_key is required")
        if idempotency_key is not None and idempotency_key in self._ledger:
            stored = self._ledger[idempotency_key]
            return stored.model_copy(update={"deduplicated": True})
        binary = {}
        if binary_store is not None:
            binary["echo"] = await binary_store.put_binary(b"dummy", "text/plain")
        result = ToolResult(
            ok=True, output={"echo": input}, error=None, duration_ms=1, binary=binary
        )
        if idempotency_key is not None:
            self._ledger[idempotency_key] = result
        return result


class TestDummyToolRuntimeContract(ToolRuntimeContract):
    def make_runtime(self) -> DummyToolRuntime:
        return DummyToolRuntime()


def test_dummy_satisfies_runtime_checkable_protocol() -> None:
    assert isinstance(DummyToolRuntime(), ToolRuntime)


class LegacyToolRuntime:
    """A third-party runtime still on the CONTRACTS_VERSION 1.0 signature."""

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
    ) -> ToolResult:
        return ToolResult(ok=True, output={}, error=None, duration_ms=0)


class KwargsToolRuntime:
    async def execute(self, tool: ToolSpec, input: dict[str, Any], **kwargs: Any) -> ToolResult:
        return ToolResult(ok=True, output={}, error=None, duration_ms=0)


def test_accepts_binary_store_reads_the_runtime_signature() -> None:
    """P14 F2: `binary_store` is additive at load time but not at call time —
    passing it to a 1.0 runtime is a TypeError. Every caller of
    `ToolRuntime.execute` (the crew harness's shim, the engine's
    `ctx.run_tool`) asks this first, so the answer lives with the protocol."""
    assert accepts_binary_store(DummyToolRuntime) is True
    assert accepts_binary_store(LegacyToolRuntime) is False
    # A `**kwargs` catch-all swallows it, so it counts as accepting.
    assert accepts_binary_store(KwargsToolRuntime) is True
    # Unreadable signature (C-level/builtin) falls back to the current contract.
    assert accepts_binary_store(object) is True
