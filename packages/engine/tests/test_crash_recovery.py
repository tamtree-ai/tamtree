"""P3.5 acceptance: kill the worker mid-pipeline → a fresh worker resumes the
run from Temporal history. Completed activities are not re-executed on
replay, and a side-effecting node guarded by a per-(run, node) idempotency
key applies its effect exactly once even though the crashed activity is
retried (at-least-once execution, §6.4/§6.5).

Runs on `WorkflowEnvironment.start_local()` (real Temporal dev server) —
crash/redeliver semantics are exactly what the time-skipping test server
does not model.
"""

import asyncio
import contextlib
from collections.abc import AsyncIterator
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    EngineSettings,
    InMemoryObjectStore,
    PipelineWorkflow,
    RunInput,
    RuntimeContext,
    step_output_key,
)
from tamtree_engine.temporal import create_worker
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment


def _manifest(**overrides: Any) -> NodeManifest:
    base: dict[str, Any] = {
        "display_name": "Test",
        "description": "test node",
        "category": "test",
        "kind": "action",
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [],
    }
    return NodeManifest.model_validate(base | overrides)


class SideEffectService:
    """Stand-in for an external system (send an email, charge a card): every
    attempt is recorded, but the effect is applied once per idempotency key —
    the §6.5 contract a real connector must follow under at-least-once
    activity execution."""

    def __init__(self) -> None:
        self.attempts: list[str] = []
        self.applied: set[str] = set()

    def apply(self, key: str) -> None:
        self.attempts.append(key)
        if key in self.applied:
            return  # deduplicated: the effect already happened
        self.applied.add(key)


class EmitNode:
    manifest: ClassVar[NodeManifest] = _manifest(name="test.emit", kind="trigger", inputs=[])
    executions: ClassVar[int] = 0

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        EmitNode.executions += 1
        return {"main": [Item.model_validate({"json": {"value": "Ada"}})]}


class CrashySideEffectNode:
    """First execution applies its side effect, then hangs until the worker
    is killed; the retry (on the fresh worker) applies the same key again —
    which the service deduplicates — and completes."""

    manifest: ClassVar[NodeManifest] = _manifest(name="test.crashy_effect")
    service: ClassVar[SideEffectService]
    executions: ClassVar[int] = 0
    holding: ClassVar[asyncio.Event]

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        CrashySideEffectNode.executions += 1
        CrashySideEffectNode.service.apply(f"{ctx.run_id}:{ctx.node_id}")
        if CrashySideEffectNode.executions == 1:
            CrashySideEffectNode.holding.set()
            try:
                await asyncio.sleep(300)  # hold the activity open for the kill
            except asyncio.CancelledError:
                # The dying worker cancels in-flight activities; surface a
                # retryable failure so the retry lands on the next worker.
                raise RuntimeError("worker crashed mid-step") from None
        return {"main": ctx.input_items()}


class CaptureNode:
    manifest: ClassVar[NodeManifest] = _manifest(name="test.capture")
    received: ClassVar[list[Item]] = []

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        CaptureNode.received = ctx.input_items()
        return {"main": ctx.input_items()}


FLOW = FlowDefinition.model_validate(
    {
        "flow_type": "pipeline",
        "nodes": [
            {"id": "emit", "type": "test.emit", "position": (0.0, 0.0)},
            {
                "id": "effect",
                "type": "test.crashy_effect",
                "position": (1.0, 0.0),
                # §6.6 user-level retries double as crash recovery: the killed
                # attempt is retried on whichever worker is alive.
                "settings": {"retry_on_fail": True, "max_retries": 2, "timeout_s": 10},
            },
            {"id": "capture", "type": "test.capture", "position": (2.0, 0.0)},
        ],
        "connections": [
            {"from_node": "emit", "to_node": "effect"},
            {"from_node": "effect", "to_node": "capture"},
        ],
        "nodes_in_order": ["emit", "effect", "capture"],
    }
)


class StaticFlowProvider:
    async def load(self, workspace_id: str, flow_id: str, flow_version: int) -> FlowDefinition:
        return FLOW

    async def resolve_published(self, workspace_id: str, flow_id: str) -> Any | None:
        return None  # no nesting in these tests


@pytest.fixture(scope="module")
async def env() -> AsyncIterator[WorkflowEnvironment]:
    environment = await WorkflowEnvironment.start_local(data_converter=pydantic_data_converter)
    try:
        yield environment
    finally:
        await environment.shutdown()


@pytest.fixture
def client(env: WorkflowEnvironment) -> Client:
    return env.client


@pytest.fixture
def runtime() -> tuple[RuntimeContext, InMemoryObjectStore]:
    EmitNode.executions = 0
    CrashySideEffectNode.executions = 0
    CrashySideEffectNode.service = SideEffectService()
    CrashySideEffectNode.holding = asyncio.Event()
    CaptureNode.received = []
    registry = PluginRegistry()
    for impl in (EmitNode(), CrashySideEffectNode(), CaptureNode()):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    store = InMemoryObjectStore()
    ctx = RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=store,
        flows=StaticFlowProvider(),
    )
    return ctx, store


async def test_worker_crash_mid_pipeline_recovers_on_a_fresh_worker(
    client: Client, runtime: tuple[RuntimeContext, InMemoryObjectStore]
) -> None:
    ctx, store = runtime
    run = RunInput(run_id="run-crash", flow_id="flow-1", flow_version=1, workspace_id="ws-1")

    first_worker = create_worker(client, ctx, TQ_DEFAULT)
    first = asyncio.create_task(first_worker.run())
    handle = await client.start_workflow(
        PipelineWorkflow.run, run, id="wf-run-crash", task_queue=TQ_DEFAULT
    )
    # Wait until the pipeline is mid-flight: emit completed, effect holding.
    await asyncio.wait_for(CrashySideEffectNode.holding.wait(), timeout=30)
    assert EmitNode.executions == 1

    # Kill the worker with the side-effecting activity still open.
    first.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await first

    # A fresh worker picks the run up from history and completes it.
    async with create_worker(client, ctx, TQ_DEFAULT):
        result = await asyncio.wait_for(handle.result(), timeout=60)

    assert result.status == "succeeded"
    # Completed activities were not re-executed on replay…
    assert EmitNode.executions == 1
    # …the crashed activity was retried (at-least-once)…
    assert CrashySideEffectNode.executions == 2
    service = CrashySideEffectNode.service
    assert service.attempts == ["run-crash:effect", "run-crash:effect"]
    # …and the idempotency key made the side effect fire exactly once.
    assert service.applied == {"run-crash:effect"}
    # Items flowed through the recovered step to the end of the pipeline.
    assert [item.json_ for item in CaptureNode.received] == [{"value": "Ada"}]
    doc = await store.get_json(step_output_key("ws-1", "run-crash", "capture"))
    assert doc == {"main": [{"json": {"value": "Ada"}, "binary": None}]}
