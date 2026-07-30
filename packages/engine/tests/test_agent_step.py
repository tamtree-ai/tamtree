"""P4.2: `run_agent_step` executes ai_root nodes with the model-profile seam
and live token fan-out — the plan routes kind `ai_root` to the agent
activity, the node reads its profile through `ctx.model_profile()`, and
`TokenEvent`s reach the publisher's best-effort channel (never the
lifecycle stream) while the step is still running (§6.10)."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    EngineSettings,
    InMemoryObjectStore,
    PipelineActivities,
    PipelineWorkflow,
    RunInput,
    RunOutput,
    RuntimeContext,
    step_output_key,
)
from tamtree_engine.temporal import create_worker
from tamtree_sdk import ExecutionContext, FlowDefinition, Item, NodeManifest, PluginRegistry
from tamtree_sdk.events import RunEvent, TokenEvent
from tamtree_sdk.groups import GROUP_NODES
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

PROFILE: dict[str, Any] = {
    "id": "22222222-2222-2222-2222-222222222222",
    "name": "fake default",
    "provider": "fake",
    "model": "fakemodel",
    "params": {},
    "api_key": None,
    "is_default": True,
}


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


class StartNode:
    manifest: ClassVar[NodeManifest] = _manifest(name="test.start", kind="trigger", inputs=[])

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item()]}


class AiEchoNode:
    """Minimal ai_root node: resolves the default profile and streams two
    token deltas through the context before returning."""

    manifest: ClassVar[NodeManifest] = _manifest(name="test.ai_echo", kind="ai_root")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        profile = await ctx.model_profile()
        for delta in ("hel", "lo"):
            await ctx.emit_event(
                TokenEvent(
                    run_id=ctx.run_id,
                    seq=0,
                    ts=datetime.now(UTC),
                    step_id=ctx.node_id,
                    delta=delta,
                )
            )
        return {
            "main": [Item.model_validate({"json": {"text": "hello", "profile": profile["name"]}})]
        }


class FixedResolver:
    async def resolve_profile(
        self, workspace_id: str, name: str | None = None
    ) -> dict[str, Any] | None:
        return dict(PROFILE) if name in (None, PROFILE["name"]) else None

    async def resolve_route(
        self,
        workspace_id: str,
        *,
        tier: str | None = None,
        profile_name: str | None = None,
    ) -> list[dict[str, Any]]:
        profile = await self.resolve_profile(workspace_id, profile_name)
        return [profile] if profile is not None else []

    async def test_connection(self, workspace_id: str, profile_id: str) -> dict[str, Any]:
        return {"ok": True, "message": "connected", "latency_ms": 0}

    async def resolve_pricing(self, provider: str, model: str) -> dict[str, Any] | None:
        return None  # unpriced: steps ledger tokens with cost 0


class SpyEvents:
    def __init__(self) -> None:
        self.lifecycle: list[RunEvent] = []
        self.tokens: list[TokenEvent] = []

    async def publish(self, event: RunEvent, *, workspace_id: str = "ws") -> str:
        self.lifecycle.append(event)
        return str(len(self.lifecycle))

    async def publish_token(self, event: TokenEvent) -> None:
        self.tokens.append(event)

    async def close_run(self, run_id: str) -> None:
        return None


AI_FLOW = FlowDefinition.model_validate(
    {
        "flow_type": "pipeline",
        "nodes": [
            {"id": "start", "type": "test.start", "position": (0.0, 0.0)},
            {"id": "chat", "type": "test.ai_echo", "position": (1.0, 0.0)},
        ],
        "connections": [{"from_node": "start", "to_node": "chat"}],
        "nodes_in_order": ["start", "chat"],
    }
)


class StaticFlowProvider:
    async def load(self, workspace_id: str, flow_id: str, flow_version: int) -> FlowDefinition:
        return AI_FLOW

    async def resolve_published(self, workspace_id: str, flow_id: str) -> Any | None:
        return None  # no nesting in these tests


def _runtime() -> tuple[RuntimeContext, InMemoryObjectStore, SpyEvents]:
    registry = PluginRegistry()
    for impl in (StartNode(), AiEchoNode()):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    store = InMemoryObjectStore()
    events = SpyEvents()
    ctx = RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=store,
        flows=StaticFlowProvider(),
        events=events,
        models=FixedResolver(),
    )
    return ctx, store, events


RUN = RunInput(run_id="run-ai-1", flow_id="flow-ai", flow_version=1, workspace_id="ws-1")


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


async def test_plan_routes_ai_root_to_the_agent_role() -> None:
    ctx, _, _ = _runtime()
    plan = await PipelineActivities(ctx).load_execution_plan(RUN)
    roles = {node.id: node.role for node in plan.nodes}
    assert roles == {"start": "standard", "chat": "agent"}


async def test_agent_step_runs_with_profile_and_streams_tokens(client: Client) -> None:
    ctx, store, events = _runtime()
    async with create_worker(client, ctx, TQ_DEFAULT):
        output: RunOutput = await client.execute_workflow(
            PipelineWorkflow.run,
            RUN,
            id="wf-run-ai-1",
            task_queue=TQ_DEFAULT,
        )
    assert output.status == "succeeded"

    doc = await store.get_json(step_output_key("ws-1", "run-ai-1", "chat"))
    assert doc is not None
    assert doc["main"][0]["json"] == {"text": "hello", "profile": "fake default"}

    # Tokens rode the best-effort channel, not the lifecycle stream (§6.10).
    assert "".join(token.delta for token in events.tokens) == "hello"
    assert all(token.step_id == "chat" for token in events.tokens)
    assert not any(isinstance(event, TokenEvent) for event in events.lifecycle)
