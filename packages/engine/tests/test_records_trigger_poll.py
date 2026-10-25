"""sheet-records SR4.1 — a record trigger's check, through `execute_poll`.

What the engine adds to the node: a run id minted before the claim (so the
record names the run that will work on it), the items persisted for that run,
the dedupe state advanced in the same write as the runs, and a run refused
admission handing its record straight back.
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
from tamtree_nodes.records import RecordTriggerNode
from tamtree_plugin_sdk import RecordSourceError
from tamtree_plugin_sdk.groups import GROUP_NODES, GROUP_RECORD_SOURCES
from tamtree_plugin_sdk.testing import InMemoryRecordSource
from temporalio.exceptions import ApplicationError
from temporalio.testing import ActivityEnvironment

from .poll_store_stubs import PollStoreStubs

WORKSPACE = "ws-1"


class RecordingRunStore(PollStoreStubs):
    def __init__(self, trigger: PolledTrigger, *, admit: bool = True) -> None:
        self.trigger = trigger
        self.admit = admit
        self.states: list[dict[str, Any]] = []
        self.created: list[dict[str, Any]] = []

    async def load_poll_trigger(self, workspace_id: str, trigger_id: str) -> Any:
        return self.trigger

    async def record_trigger_state(self, workspace_id: str, trigger_id: str, **kw: Any) -> None:
        self.states.append(kw)

    async def create_polled_run(
        self, workspace_id: str, flow_id: str, trigger_id: str, **kw: Any
    ) -> Any:
        self.created.append(kw)
        return list(kw["specs"]) if self.admit else None


def _trigger(*, seen: list[str] | None = None, **params: Any) -> PolledTrigger:
    return PolledTrigger(
        config={
            "node_id": "when",
            "records_trigger": True,
            "source": "memory",
            "location": {"table": "videos"},
            "filters": [{"column": "Status", "value": "TODO"}],
            "claim_column": "Status",
            "interval_minutes": 5,
            **params,
        },
        enabled=True,
        cursor={"baselined": True} if seen is not None else {},
        seen_keys=seen or [],
    )


def _videos() -> InMemoryRecordSource:
    return InMemoryRecordSource(
        {
            "videos": [
                {"Title": "Coffee", "Status": "TODO"},
                {"Title": "Tea", "Status": "DONE"},
                {"Title": "Cocoa", "Status": "TODO"},
            ]
        }
    )


def _activities(
    store: RecordingRunStore, source: InMemoryRecordSource
) -> tuple[PipelineActivities, InMemoryObjectStore]:
    registry = PluginRegistry()
    node = RecordTriggerNode()
    registry.register(GROUP_NODES, node.manifest.name, node, plugin="test-plugin")
    registry.register(GROUP_RECORD_SOURCES, source.name, source, plugin="test-plugin")
    objects = InMemoryObjectStore()
    activities = PipelineActivities(
        RuntimeContext(
            registry=registry,
            settings=EngineSettings(public_url="https://app.example"),
            object_store=objects,
            runs=store,  # type: ignore[arg-type]
        )
    )
    return activities, objects


async def _fire(activities: PipelineActivities) -> Any:
    return await ActivityEnvironment().run(
        activities.execute_poll,
        PollFireInput(workspace_id=WORKSPACE, flow_id="flow-1", trigger_id="trigger-1"),
    )


async def test_each_matching_record_gets_its_own_run_and_is_taken_for_it() -> None:
    source = _videos()
    store = RecordingRunStore(_trigger(run_link_column="Last run"))
    activities, objects = _activities(store, source)

    created = await _fire(activities)

    assert len(created) == 2
    markers = source.markers("videos")
    assert markers[0].claimed_by == created[0].run_id
    assert markers[2].claimed_by == created[1].run_id
    rows = source.rows("videos")
    assert rows[0]["Status"] == "In progress"
    assert rows[0]["Last run"] == f"https://app.example/runs/{created[0].run_id}"
    # The items the run starts with carry the record, so Update record finds it.
    stored = await objects.get_json(created[0].input_ref)
    assert stored is not None
    assert stored["main"][0]["json"]["Title"] == "Coffee"
    assert stored["main"][0]["json"]["_record"]["source"] == "memory"
    assert store.created[0]["cursor"]["baselined"] is True
    assert len(store.created[0]["seen_keys"]) == 2


async def test_once_for_all_of_them_starts_one_run() -> None:
    source = _videos()
    store = RecordingRunStore(_trigger(fire_mode="batch"))
    activities, _ = _activities(store, source)

    created = await _fire(activities)

    assert len(created) == 1
    assert {m.claimed_by for m in source.markers("videos")} == {created[0].run_id, None}


async def test_nothing_new_records_a_quiet_check() -> None:
    source = InMemoryRecordSource({"videos": [{"Title": "Tea", "Status": "DONE"}]})
    store = RecordingRunStore(_trigger(seen=[]))
    activities, _ = _activities(store, source)

    assert await _fire(activities) == []
    assert store.created == []
    assert store.states[0]["status"] == "ok"


async def test_a_run_refused_admission_gives_its_record_back() -> None:
    source = _videos()
    store = RecordingRunStore(_trigger(if_run_fails="mark"), admit=False)
    activities, _ = _activities(store, source)

    assert await _fire(activities) == []
    assert source.rows("videos")[0]["Status"] == "TODO"
    assert all(m.claimed_by is None for m in source.markers("videos"))


class _Refusing(InMemoryRecordSource):
    async def find(self, *args: Any, **kwargs: Any) -> Any:
        raise RecordSourceError("Share it with bot@example.iam.gserviceaccount.com as an Editor")


async def test_a_refusal_lands_on_the_health_row_in_plain_words() -> None:
    store = RecordingRunStore(_trigger())
    activities, _ = _activities(store, _Refusing())

    with pytest.raises(ApplicationError, match="Share it with") as caught:
        await _fire(activities)
    assert caught.value.type == "PollFetchError"
    assert caught.value.non_retryable
