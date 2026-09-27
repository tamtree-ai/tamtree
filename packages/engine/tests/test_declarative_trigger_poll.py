"""H8 — a declarative trigger's poll, through the existing polling machinery.

The point of these tests is what is *not* new. A declarative trigger reaches the
same `diff_poll_items`, the same baseline-on-first-poll promise, the same
bounded dedupe state and the same fail-soft error envelope as the shipped poll
node; all H8 supplies is where the records came from and how the watermark
advances. So each test below asserts a property the polling trigger already had,
now holding for a spec-driven one.
"""

from typing import Any

import pytest
from tamtree_engine import (
    EngineSettings,
    InMemoryObjectStore,
    PipelineActivities,
    PollFireInput,
    RuntimeContext,
)
from tamtree_engine.models import PolledTrigger
from tamtree_kernel import PluginRegistry
from temporalio.exceptions import ApplicationError
from temporalio.testing import ActivityEnvironment

from .poll_store_stubs import PollStoreStubs

WORKSPACE = "ws-1"
TRIGGER_ID = "trigger-1"
FLOW_ID = "flow-1"
NODE_TYPE = "custom.acme-new-tickets"


class FakeTriggerGate:
    """The seam, returning canned poll results.

    `results` is consumed one entry per poll, so a test spells out the sequence
    the vendor returns across successive fires — which is the only way to assert
    dedupe, whose whole subject is the second poll.
    """

    def __init__(self, *results: tuple[list[Any], str | None] | Exception) -> None:
        self._results = list(results)
        self.calls: list[dict[str, Any]] = []

    async def node_manifests(self, workspace_id: str) -> dict[str, dict[str, Any]]:
        return {}

    async def run_node_operation(self, *args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        raise NotImplementedError  # this fake serves triggers only

    async def run_trigger_poll(
        self,
        workspace_id: str,
        node_type: str,
        *,
        params: dict[str, Any],
        credential: dict[str, str] | None,
        watermark: str | None,
        http: Any,
    ) -> tuple[list[Any], str | None]:
        self.calls.append({"node_type": node_type, "params": params, "watermark": watermark})
        result = self._results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class RecordingRunStore(PollStoreStubs):
    """Enough `RunStore` to observe what one fire decided."""

    def __init__(self, trigger: PolledTrigger) -> None:
        self.trigger = trigger
        self.states: list[dict[str, Any]] = []
        self.created: list[dict[str, Any]] = []

    async def load_poll_trigger(self, workspace_id: str, trigger_id: str) -> Any:
        return self.trigger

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
        self.states.append({"status": status, "cursor": cursor, "seen_keys": seen_keys})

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
    ) -> Any:
        self.created.append({"cursor": cursor, "seen_keys": seen_keys, "sample": sample})
        return list(specs)


def _trigger(
    *, cursor: dict[str, Any] | None = None, seen: list[str] | None = None
) -> PolledTrigger:
    return PolledTrigger(
        config={
            "node_id": "poll",
            "declarative_type": NODE_TYPE,
            "dedupe_key": "id",
            "project": "atlas",
        },
        enabled=True,
        cursor=cursor if cursor is not None else {},
        seen_keys=seen or [],
    )


def _activities(store: RecordingRunStore, gate: FakeTriggerGate) -> PipelineActivities:
    return PipelineActivities(
        RuntimeContext(
            registry=PluginRegistry(),
            settings=EngineSettings(),
            object_store=InMemoryObjectStore(),
            runs=store,  # type: ignore[arg-type]
            declarative_nodes=gate,
        )
    )


async def _fire(activities: PipelineActivities) -> Any:
    return await ActivityEnvironment().run(
        activities.execute_poll,
        PollFireInput(workspace_id=WORKSPACE, flow_id=FLOW_ID, trigger_id=TRIGGER_ID),
    )


# -- the promises the shipped poll already made ---------------------------------


async def test_the_first_poll_baselines_and_fires_nothing() -> None:
    """No historical backfill — and no way to ask for one (the approved v1
    shape has no `backfill` field). Activating over a feed that already has
    rows does not start a run per row."""
    store = RecordingRunStore(_trigger())
    gate = FakeTriggerGate(([{"id": "t-1"}, {"id": "t-2"}], None))

    assert await _fire(_activities(store, gate)) == []
    assert store.created == []
    assert store.states[0]["cursor"]["baselined"] is True
    assert sorted(store.states[0]["seen_keys"]) == ["t-1", "t-2"]


async def test_a_seen_record_does_not_fire_twice() -> None:
    """Dedupe by `dedupe_key`, across polls."""
    store = RecordingRunStore(_trigger(cursor={"baselined": True}, seen=["t-1"]))
    gate = FakeTriggerGate(([{"id": "t-1"}, {"id": "t-2"}], None))

    created = await _fire(_activities(store, gate))

    assert len(created) == 1
    assert store.created[0]["sample"] == {"item": {"id": "t-2"}}
    assert sorted(store.created[0]["seen_keys"]) == ["t-1", "t-2"]


async def test_the_watermark_advances_and_is_sent_next_time() -> None:
    store = RecordingRunStore(_trigger(cursor={"baselined": True}, seen=[]))
    gate = FakeTriggerGate(([{"id": "t-2"}], "2026-07-03"))

    await _fire(_activities(store, gate))

    assert gate.calls[0]["watermark"] is None  # nothing to send on the first ask
    assert store.created[0]["cursor"]["newest_seen"] == "2026-07-03"

    # The next fire reads it back off the durable cursor.
    store = RecordingRunStore(
        _trigger(cursor={"baselined": True, "newest_seen": "2026-07-03"}, seen=[])
    )
    gate = FakeTriggerGate(([], None))
    await _fire(_activities(store, gate))
    assert gate.calls[0]["watermark"] == "2026-07-03"


async def test_a_failed_poll_advances_nothing() -> None:
    """No state is written when the poll raises: the activity fails, the
    workflow records the error, and the next fire re-asks from where it was."""
    store = RecordingRunStore(_trigger(cursor={"baselined": True}, seen=["t-1"]))
    gate = FakeTriggerGate(RuntimeError("the vendor is down"))

    with pytest.raises(ApplicationError, match="could not be reached"):
        await _fire(_activities(store, gate))

    assert store.states == []
    assert store.created == []


async def test_a_missing_spec_fails_the_fire_without_retrying() -> None:
    """The extension was uninstalled under a live trigger. Waiting cannot bring
    it back, so the fire is non-retryable and the health row is where an
    operator reads about it."""
    store = RecordingRunStore(_trigger(cursor={"baselined": True}))
    gate = FakeTriggerGate(KeyError(NODE_TYPE))

    with pytest.raises(ApplicationError, match="no longer installed") as excinfo:
        await _fire(_activities(store, gate))
    assert excinfo.value.non_retryable is True


async def test_the_poll_gets_the_nodes_declared_params_only() -> None:
    """The spec's operation templates the author's params; the platform's own
    config keys (`declarative_type`, `dedupe_key`, …) are not params and must
    not leak into the render."""
    store = RecordingRunStore(_trigger(cursor={"baselined": True}))
    gate = FakeTriggerGate(([], None))

    await _fire(_activities(store, gate))

    assert gate.calls[0]["params"] == {"project": "atlas"}
    assert gate.calls[0]["node_type"] == NODE_TYPE


async def test_a_worker_without_the_gate_cannot_run_one() -> None:
    """A registry-only boot has no declarative triggers to poll; failing loudly
    beats a silent no-op on a trigger someone is relying on."""
    store = RecordingRunStore(_trigger(cursor={"baselined": True}))
    activities = PipelineActivities(
        RuntimeContext(
            registry=PluginRegistry(),
            settings=EngineSettings(),
            object_store=InMemoryObjectStore(),
            runs=store,  # type: ignore[arg-type]
        )
    )

    with pytest.raises(ApplicationError, match="cannot run declarative triggers"):
        await _fire(activities)
