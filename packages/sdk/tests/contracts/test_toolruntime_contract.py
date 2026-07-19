"""Dummy runtime through the §17.6 contract base (refusal + dedup are normative)."""

from typing import Any

from tamtree_sdk import BinaryPutter, ToolLimits, ToolResult, ToolRuntime, ToolSpec
from tamtree_sdk.testing import ToolRuntimeContract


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
