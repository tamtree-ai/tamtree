"""P2.6: `FileObjectStore` (the §18.1 `file://` dev backend) and the draft
test-run definition path — `load_execution_plan` on a `flow_version = 0` run
reads the snapshot from the object store, never the flow provider."""

from pathlib import Path
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    EngineSettings,
    FileObjectStore,
    InMemoryObjectStore,
    RuntimeContext,
    draft_definition_key,
)
from tamtree_engine.activities.pipeline import PipelineActivities
from tamtree_engine.models import RunInput
from tamtree_sdk import Item, NodeManifest, PluginRegistry
from tamtree_sdk.groups import GROUP_NODES
from tamtree_sdk.manifest import PortSpec
from temporalio.exceptions import ApplicationError

# -- FileObjectStore -----------------------------------------------------------


@pytest.fixture
def store(tmp_path: Path) -> FileObjectStore:
    return FileObjectStore(tmp_path / "objects")


async def test_json_roundtrip(store: FileObjectStore) -> None:
    key = "ws/w1/runs/r1/steps/n1/output.json"
    assert await store.get_json(key) is None
    await store.put_json(key, {"main": [{"json": {"a": 1}}]})
    assert await store.get_json(key) == {"main": [{"json": {"a": 1}}]}
    await store.put_json(key, {"main": []})  # overwrite (idempotent retries)
    assert await store.get_json(key) == {"main": []}


async def test_bytes_roundtrip(store: FileObjectStore) -> None:
    key = "ws/w1/binary/b1"
    assert await store.get_bytes(key) is None
    await store.put_bytes(key, b"\x00\x01payload")
    assert await store.get_bytes(key) == b"\x00\x01payload"


async def test_json_and_bytes_channels_do_not_collide(store: FileObjectStore) -> None:
    await store.put_json("ws/w1/doc", {"kind": "json"})
    await store.put_bytes("ws/w1/doc", b"raw")
    assert await store.get_json("ws/w1/doc") == {"kind": "json"}
    assert await store.get_bytes("ws/w1/doc") == b"raw"


@pytest.mark.parametrize("key", ["../escape", "ws//gap", "", "/abs", "ws/./x", "a/../b"])
async def test_traversal_keys_rejected(store: FileObjectStore, key: str) -> None:
    with pytest.raises(ValueError):
        await store.put_json(key, {})


async def test_files_stay_under_root(tmp_path: Path) -> None:
    root = tmp_path / "objects"
    store = FileObjectStore(root)
    await store.put_json("ws/w1/runs/r1/definition.json", {"nodes": []})
    files = list(root.rglob("*.json"))
    assert len(files) == 1
    assert files[0].is_relative_to(root)


# -- draft-run definition loading (§6.2 flow_version = 0) -----------------------


class _Trigger:
    name: ClassVar[str] = "test.trigger"
    manifest: ClassVar[NodeManifest] = NodeManifest(
        name="test.trigger",
        display_name="Trigger",
        description="",
        category="test",
        kind="trigger",
        inputs=[],
        outputs=[PortSpec(name="main")],
        params=[],
    )

    async def execute(self, ctx: Any) -> dict[str, list[Item]]:
        return {"main": [Item()]}


DRAFT_DEFINITION = {
    "api_version": "tamtree.dev/v1",
    "flow_type": "pipeline",
    "nodes": [{"id": "start", "type": "test.trigger", "position": [0.0, 0.0]}],
    "connections": [],
    "nodes_in_order": ["start"],
}


def _activities(object_store: InMemoryObjectStore) -> PipelineActivities:
    registry = PluginRegistry()
    registry.register(GROUP_NODES, _Trigger.name, _Trigger(), plugin="test-plugin")
    return PipelineActivities(
        RuntimeContext(registry=registry, settings=EngineSettings(), object_store=object_store)
    )


def _draft_run() -> RunInput:
    return RunInput(run_id="r-draft", flow_id="f1", flow_version=0, workspace_id="w1")


async def test_draft_run_loads_snapshot_from_object_store() -> None:
    store = InMemoryObjectStore()
    await store.put_json(draft_definition_key("w1", "r-draft"), DRAFT_DEFINITION)
    plan = await _activities(store).load_execution_plan(_draft_run())
    assert [node.id for node in plan.nodes] == ["start"]


async def test_draft_run_without_snapshot_is_non_retryable() -> None:
    with pytest.raises(ApplicationError) as excinfo:
        await _activities(InMemoryObjectStore()).load_execution_plan(_draft_run())
    assert excinfo.value.non_retryable


def test_draft_definition_key_is_deterministic() -> None:
    assert draft_definition_key("w1", "r1") == "ws/w1/runs/r1/definition.json"
