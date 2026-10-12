"""Digest, outside workflow code: the release rule, the key hash, the node
handle (`ctx.digests`), the release activity over the in-memory store, and the
graph rules for the two nodes."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from tamtree_engine import EngineSettings, InMemoryObjectStore, RuntimeContext
from tamtree_engine.activities.digest import RELEASE_RETRY_S, DigestActivities
from tamtree_engine.digest import (
    DIGEST_ITEM_MAX_BYTES,
    DigestHandle,
    InMemoryDigestStore,
    digest_key_hash,
    digest_settings_from_config,
    digest_workflow_id,
    release_due_at,
)
from tamtree_engine.graph import FlowValidationError, validate_flow
from tamtree_engine.models import DigestKey, DigestReleaseInput, DigestSweepInput
from tamtree_engine.stores import trigger_input_key
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_plugin_sdk import NodeConfigurationError, NodeManifest
from temporalio.testing import ActivityEnvironment

WS = "00000000-0000-0000-0000-000000000001"
T0 = datetime(2026, 10, 8, 9, 0, tzinfo=UTC)


def _settings(**config: Any) -> Any:
    return digest_settings_from_config(config, flow_id="flow-b", trigger_id="trg")


def _store(**config: Any) -> InMemoryDigestStore:
    store = InMemoryDigestStore()
    store.register(WS, "comments", flow_id="flow-b", config={"digest_name": "comments", **config})
    return store


def _key(key: str = "s1") -> DigestKey:
    return DigestKey(workspace_id=WS, digest_name="comments", key_hash=digest_key_hash(key))


# -- the release rule -------------------------------------------------------------


def test_release_is_the_earlier_of_quiet_and_max_wait() -> None:
    settings = _settings(quiet_seconds=900, max_wait_seconds=3600)
    # A burst: the last item is recent, so the quiet period decides.
    assert release_due_at(
        first_at=T0, last_at=T0 + timedelta(minutes=5), settings=settings
    ) == T0 + timedelta(minutes=20)
    # A stream that never stops: the first item's max wait decides.
    assert release_due_at(
        first_at=T0, last_at=T0 + timedelta(minutes=55), settings=settings
    ) == T0 + timedelta(hours=1)


def test_settings_defaults_and_fire_mode() -> None:
    settings = _settings()
    assert (settings.quiet_seconds, settings.max_wait_seconds, settings.max_items) == (
        900,
        3600,
        100,
    )
    assert settings.fire_mode == "batch"
    assert _settings(fire_mode="per_key_item").fire_mode == "per_key_item"
    assert _settings(fire_mode="nonsense").fire_mode == "batch"


def test_key_hash_is_stable_and_short() -> None:
    assert digest_key_hash("a@example.com") == digest_key_hash("a@example.com")
    assert len(digest_key_hash("a@example.com")) == 32
    assert "@" not in digest_workflow_id(_key("a@example.com"))


# -- the node handle --------------------------------------------------------------


def _handle(store: InMemoryDigestStore, signals: list[Any] | None = None) -> DigestHandle:
    async def signal(key: DigestKey, added_at: datetime) -> None:
        if signals is None:
            raise RuntimeError("temporal is down")
        signals.append(key)

    return DigestHandle(store=store, signal=signal, workspace_id=WS, source_prefix="run1:add:")


async def test_add_stores_the_row_then_signals_its_key() -> None:
    store, signals = _store(), list[DigestKey]()
    out = await _handle(store, signals).add("comments", "s1", {"text": "hi"}, index=0)
    assert out["digest"] == "comments"
    assert out["key"] == "s1"
    assert out["position"] == 1
    assert len(store.rows) == 1
    assert signals == [_key("s1")]


async def test_a_retried_step_adds_nothing_twice() -> None:
    store, signals = _store(), list[DigestKey]()
    handle = _handle(store, signals)
    await handle.add("comments", "s1", {"text": "hi"}, index=0)
    again = await handle.add("comments", "s1", {"text": "hi"}, index=0)
    assert len(store.rows) == 1
    assert again["position"] == 1


async def test_a_lost_signal_does_not_fail_the_step() -> None:
    store = _store()
    out = await _handle(store, signals=None).add("comments", "s1", {}, index=0)
    assert out["position"] == 1  # the row is stored; the sweep re-signals (D6)
    assert len(store.rows) == 1


async def test_an_unknown_or_inactive_digest_fails_the_step() -> None:
    store = _store()
    with pytest.raises(NodeConfigurationError, match="no active Digest Trigger"):
        await _handle(store, []).add("other", "s1", {}, index=0)
    store.triggers[(WS, "comments")].active = False
    with pytest.raises(NodeConfigurationError, match="no active Digest Trigger"):
        await _handle(store, []).add("comments", "s1", {}, index=0)
    assert store.rows == []


async def test_an_item_over_64_kb_is_refused() -> None:
    store = _store()
    with pytest.raises(NodeConfigurationError, match="64 KB"):
        await _handle(store, []).add(
            "comments", "s1", {"blob": "x" * DIGEST_ITEM_MAX_BYTES}, index=0
        )


async def test_release_at_is_now_once_max_items_are_waiting() -> None:
    store = _store(max_items=2)
    handle = _handle(store, [])
    first = await handle.add("comments", "s1", {}, index=0)
    second = await handle.add("comments", "s1", {}, index=1)
    assert datetime.fromisoformat(second["releaseAt"]) <= datetime.fromisoformat(first["releaseAt"])


# -- the release activity ---------------------------------------------------------


def _activities(store: InMemoryDigestStore) -> tuple[DigestActivities, InMemoryObjectStore]:
    objects = InMemoryObjectStore()
    ctx = RuntimeContext(
        registry=PluginRegistry(),
        settings=EngineSettings(),
        object_store=objects,
        digests=store,
    )
    return DigestActivities(ctx), objects


async def _add(store: InMemoryDigestStore, key: str, n: int) -> None:
    for index in range(n):
        await store.add(
            WS,
            "comments",
            key=key,
            key_hash=digest_key_hash(key),
            payload={"n": index},
            source_ref=f"r:{key}:{index}",
        )


async def test_release_claims_the_rows_and_writes_the_trigger_item() -> None:
    store = _store()
    await _add(store, "s1", 3)
    await _add(store, "s2", 1)
    activities, objects = _activities(store)
    release = await ActivityEnvironment().run(
        activities.release_digest, DigestReleaseInput(key=_key("s1"), release_seq=0)
    )
    assert len(release.runs) == 1
    assert release.flow_id == "flow-b"
    assert not release.more_waiting
    doc = await objects.get_json(trigger_input_key(WS, release.runs[0].run_id))
    assert doc is not None
    item = doc["main"][0]["json"]
    assert item["key"] == "s1"
    assert item["count"] == 3
    assert [entry["n"] for entry in item["items"]] == [0, 1, 2]
    assert item["truncated"] is False
    # s2 is another key: still waiting.
    assert (await store.status(_key("s2"))).count == 1
    assert (await store.status(_key("s1"))).count == 0


async def test_more_than_max_items_releases_the_oldest_and_flags_the_rest() -> None:
    store = _store(max_items=2)
    await _add(store, "s1", 5)
    activities, objects = _activities(store)
    release = await ActivityEnvironment().run(
        activities.release_digest, DigestReleaseInput(key=_key("s1"), release_seq=0)
    )
    assert release.more_waiting
    doc = await objects.get_json(trigger_input_key(WS, release.runs[0].run_id))
    assert doc is not None
    assert doc["main"][0]["json"]["truncated"] is True
    assert (await store.status(_key("s1"))).count == 3


async def test_per_key_item_starts_one_run_per_item() -> None:
    store = _store(fire_mode="per_key_item")
    await _add(store, "s1", 3)
    activities, _ = _activities(store)
    release = await ActivityEnvironment().run(
        activities.release_digest, DigestReleaseInput(key=_key("s1"), release_seq=0)
    )
    assert len(release.runs) == 3


async def test_admission_refused_claims_nothing_and_asks_to_retry() -> None:
    store = _store()
    store.admit = False
    await _add(store, "s1", 2)
    activities, objects = _activities(store)
    release = await ActivityEnvironment().run(
        activities.release_digest, DigestReleaseInput(key=_key("s1"), release_seq=0)
    )
    assert release.runs == []
    assert release.retry_after_s == RELEASE_RETRY_S
    assert (await store.status(_key("s1"))).count == 2
    assert [key async for key, _ in objects.iter_keys(f"ws/{WS}/")] == []


async def test_a_replayed_release_hands_back_its_runs() -> None:
    store = _store()
    await _add(store, "s1", 2)
    activities, _ = _activities(store)
    env = ActivityEnvironment()
    first = await env.run(
        activities.release_digest, DigestReleaseInput(key=_key("s1"), release_seq=4)
    )
    again = await env.run(
        activities.release_digest, DigestReleaseInput(key=_key("s1"), release_seq=4)
    )
    assert [run.run_id for run in again.runs] == [run.run_id for run in first.runs]


async def test_an_inactive_digest_releases_nothing_and_keeps_its_rows() -> None:
    store = _store()
    await _add(store, "s1", 2)
    store.triggers[(WS, "comments")].active = False
    activities, _ = _activities(store)
    release = await ActivityEnvironment().run(
        activities.release_digest, DigestReleaseInput(key=_key("s1"), release_seq=0)
    )
    assert release.runs == []
    assert release.retry_after_s is None
    assert len(store.rows) == 2


async def test_sweep_resignals_stranded_keys_and_prunes_released_rows() -> None:
    store = _store(max_wait_seconds=3600)
    now = T0
    store.clock = lambda: now
    await _add(store, "old", 1)
    now = T0 + timedelta(hours=2)
    await _add(store, "fresh", 1)
    signalled: list[DigestKey] = []

    class _Signaller:
        async def __call__(self, key: DigestKey, added_at: datetime) -> None:
            signalled.append(key)

    activities, _ = _activities(store)
    activities._signaller = _Signaller()  # type: ignore[assignment]
    result = await ActivityEnvironment().run(activities.sweep_digests, DigestSweepInput())
    assert result.resignalled == 1
    assert signalled == [_key("old")]


# -- graph rules ------------------------------------------------------------------


def _manifest(name: str, params: list[str], kind: str = "action") -> NodeManifest:
    return NodeManifest.model_validate(
        {
            "name": name,
            "display_name": name,
            "description": "",
            "category": "test",
            "kind": kind,
            "inputs": [] if kind == "trigger" else [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [
                {
                    "name": param,
                    "label": param,
                    "type": "number" if "seconds" in param else "string",
                }
                for param in params
            ],
        }
    )


_MANIFESTS = {
    "tamtree.digest_trigger": _manifest(
        "tamtree.digest_trigger",
        ["digest_name", "quiet_seconds", "max_wait_seconds"],
        kind="trigger",
    ),
    "tamtree.digest_add": _manifest("tamtree.digest_add", ["digest"]),
}


def _flow(node: dict[str, Any]) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "api_version": "tamtree.dev/v1",
            "flow_type": "pipeline",
            "nodes": [{"position": [0.0, 0.0], **node}],
            "connections": [],
            "nodes_in_order": [node["id"]],
        }
    )


def test_max_wait_under_quiet_is_an_error_on_the_field() -> None:
    flow = _flow(
        {
            "id": "d",
            "type": "tamtree.digest_trigger",
            "params": {"digest_name": "x", "quiet_seconds": 900, "max_wait_seconds": 60},
        }
    )
    with pytest.raises(FlowValidationError) as caught:
        validate_flow(flow, _MANIFESTS)
    assert [issue.field for issue in caught.value.issues] == ["max_wait_seconds"]


def test_add_to_digest_needs_a_digest() -> None:
    with pytest.raises(FlowValidationError) as caught:
        validate_flow(_flow({"id": "a", "type": "tamtree.digest_add", "params": {}}), _MANIFESTS)
    assert [issue.field for issue in caught.value.issues] == ["digest"]


def test_a_well_formed_pair_validates() -> None:
    validate_flow(
        _flow(
            {
                "id": "d",
                "type": "tamtree.digest_trigger",
                "params": {"digest_name": "x", "quiet_seconds": 60, "max_wait_seconds": 60},
            }
        ),
        _MANIFESTS,
    )
    validate_flow(
        _flow({"id": "a", "type": "tamtree.digest_add", "params": {"digest": "x"}}), _MANIFESTS
    )
