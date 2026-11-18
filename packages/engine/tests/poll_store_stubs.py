"""Shared no-op implementations of the P12.1 polling additions to the
`RunStore` protocol (`create_polled_run` / `load_poll_trigger` /
`poll_fire_runs` / `record_trigger_state`), mixed into each workflow test's fake
store — the workflows under test never fire a poll, and a protocol change
lands here once instead of in every fake."""

from typing import Any


class PollStoreStubs:
    async def largest_output_tokens(
        self, workspace_id: str, run_id: str, *, member: str | None
    ) -> int:
        return 0

    async def reserve_cost(
        self,
        workspace_id: str,
        run_id: str,
        key: str,
        amount_usd: float,
        *,
        cap_usd: float,
        step_prefix: str = "",
    ) -> bool:
        return True  # S4d: no fake run is capped unless a test says so

    async def release_cost(self, workspace_id: str, run_id: str, key: str | None = None) -> None:
        return None

    async def spent_usd(self, workspace_id: str, run_id: str, *, step_prefix: str = "") -> float:
        return 0.0  # CE13: no fake run spends anything unless a test says so

    async def agents_may_run_code(self, workspace_id: str) -> bool:
        return True  # CE15: on, as in a new workspace (D2)

    async def run_origin(self, workspace_id: str, run_id: str) -> Any:
        # SEC5: a member's own run unless a test says otherwise.
        from tamtree_engine.models import RunOrigin

        return RunOrigin(trigger_type="api")

    async def create_polled_run(
        self,
        workspace_id: str,
        flow_id: str,
        trigger_id: str,
        *,
        specs: Any,
        cursor: Any,
        seen_keys: Any,
        sample: Any,
        error: Any = None,
        filtered_delta: int = 0,
    ) -> None:
        return None

    async def load_poll_trigger(self, workspace_id: str, trigger_id: str) -> None:
        return None

    async def poll_fire_runs(self, workspace_id: str, *, idempotency_prefix: str) -> list[Any]:
        return []

    async def record_trigger_state(
        self,
        workspace_id: str,
        trigger_id: str,
        *,
        status: str,
        cursor: Any = None,
        seen_keys: Any = None,
        sample: Any = None,
        error: Any = None,
        filtered_delta: int = 0,
    ) -> None:
        return None
