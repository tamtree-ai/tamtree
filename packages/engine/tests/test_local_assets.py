"""R1 — the CLI local runner (`run_flow_locally`) can execute a flow that uses
the asset nodes.

Batch 1 wired `ctx.assets` only on the worker (a DB handle). The local runner
(and the golden corpus) boots DB-less, so `_asset_store` returned None and any
flow with a Save/Load/List Asset node crashed with "asset store is not
configured on this worker". The in-memory `AssetStore` fallback fixes that; this
proves a Save → Load → List chain runs end to end, bytes and all.
"""

from collections.abc import AsyncIterator
from typing import ClassVar

import pytest
from tamtree_engine.local import run_flow_locally
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment


class GenBinaryNode:
    """A source node that attaches one binary, so `Save Asset` has something to
    graduate into the library."""

    manifest: ClassVar[NodeManifest] = NodeManifest.model_validate(
        {
            "name": "test.gen_binary",
            "display_name": "Generate binary",
            "description": "emits one item carrying a binary attachment",
            "category": "test",
            "kind": "action",
            "inputs": [],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ref = await ctx.put_binary(b"clip-bytes", "image/png", "clip.png")
        return {"main": [Item.model_validate({"json": {"seed": 1}, "binary": {"data": ref}})]}


@pytest.fixture(scope="module")
async def env() -> AsyncIterator[WorkflowEnvironment]:
    environment = await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    )
    try:
        yield environment
    finally:
        await environment.shutdown()


@pytest.fixture
def client(env: WorkflowEnvironment) -> Client:
    return env.client


async def test_local_run_saves_loads_and_lists_assets(client: Client) -> None:
    definition = FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "gen", "type": "test.gen_binary", "position": (0.0, 0.0)},
                {
                    "id": "save",
                    "type": "tamtree.save_asset",
                    "position": (0.0, 0.0),
                    "params": {"name": "brandclip", "binary_property": "data"},
                },
                {
                    "id": "load",
                    "type": "tamtree.load_asset",
                    "position": (0.0, 0.0),
                    "params": {"name": "brandclip", "binary_property": "data"},
                },
                {"id": "list", "type": "tamtree.list_assets", "position": (0.0, 0.0)},
            ],
            # `list_assets` declares no input port (a source node), so it runs
            # independently; the deterministic chain is gen -> save -> load.
            "connections": [
                {"from_node": "gen", "to_node": "save"},
                {"from_node": "save", "to_node": "load"},
            ],
            "nodes_in_order": ["gen", "save", "load", "list"],
        }
    )
    registry = PluginRegistry()
    registry.discover()  # brings in the real Save/Load/List Asset nodes
    registry.register(GROUP_NODES, "test.gen_binary", GenBinaryNode(), plugin="test-plugin")

    result = await run_flow_locally(client, definition, registry=registry)

    assert result.output.status == "succeeded"  # no "asset store is not configured"
    # AD2.1: the scratch a step mints lives under its run's folder, and the next
    # activity (Save Asset) still dereferences it across the boundary.
    minted = result.node_outputs["gen"]["main"][0]["binary"]["data"]["storage_key"]
    assert "/runs/" in minted and "/binary/" in minted
    # Save produced exactly one asset (fresh, not a dedupe hit).
    saved = result.node_outputs["save"]["main"]
    assert len(saved) == 1
    assert saved[0]["json"]["name"] == "brandclip"
    # Load reattached the bytes under the requested property.
    loaded = result.node_outputs["load"]["main"]
    assert len(loaded) == 1
    assert "data" in loaded[0]["binary"]
    # List Asset executed against the in-memory store (the node that most
    # directly proves `ctx.assets` is bound) — its output doc is present.
    assert "list" in result.node_outputs


async def test_in_memory_store_validates_kind_before_dedupe() -> None:
    """F4: `InMemoryAssetStore.save` validates the kind before the dedupe
    check (as `DbAssetStore.create_asset` does), so a bad kind errors even
    when the bytes already exist — it used to slip through on a dedupe hit."""
    from tamtree_engine import InMemoryObjectStore, WorkspaceObjectStore
    from tamtree_engine.assets import InMemoryAssetStore

    store = InMemoryAssetStore(
        object_store=WorkspaceObjectStore(InMemoryObjectStore(), "ws-1"),
        workspace_id="ws-1",
        run_id="run-1",
    )
    first = await store.save(data=b"same", name="a", mime_type="image/png")
    assert first.kind == "image"
    # Same bytes (dedupe hit) but a bogus kind — must still be rejected.
    with pytest.raises(ValueError, match="unknown asset kind"):
        await store.save(data=b"same", name="b", mime_type="image/png", kind="bogus")
