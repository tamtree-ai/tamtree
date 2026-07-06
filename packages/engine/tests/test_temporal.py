"""P1.3 acceptance: time-skipping WorkflowEnvironment works without Docker;
Pydantic models flow through history via the pydantic payload converter; a
class-based activity resolves a dummy extension through the registry with no
concrete import (§6.5 / §20.2 rule 4)."""

from collections.abc import AsyncIterator
from typing import ClassVar, Literal

import pytest
from tamtree_engine import ALL_TASK_QUEUES, TQ_DEFAULT, EngineSettings, RuntimeContext
from tamtree_engine.temporal import (
    HelloInput,
    HelloWorkflow,
    ResolveExtensionInput,
    SystemActivities,
    create_worker,
)
from tamtree_sdk import DetectorVerdict, GuardrailContext, PluginRegistry
from tamtree_sdk.groups import GROUP_GUARDRAILS
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment


class DummyDetector:
    """Test-only guardrail implementation, registered directly — the engine
    resolves it through the registry, never by import."""

    name: ClassVar[str] = "dummy"
    passes: ClassVar[frozenset[Literal["in", "out"]]] = frozenset({"in"})

    async def check(self, text: str, ctx: GuardrailContext) -> DetectorVerdict:
        return DetectorVerdict(action="allow")


def _runtime_context() -> RuntimeContext:
    registry = PluginRegistry()
    registry.register(GROUP_GUARDRAILS, "dummy", DummyDetector(), plugin="test-plugin")
    return RuntimeContext(registry=registry, settings=EngineSettings())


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


async def test_hello_workflow_round_trips_pydantic_and_skips_time(client: Client) -> None:
    worker = create_worker(client, _runtime_context(), TQ_DEFAULT)
    async with worker:
        result = await client.execute_workflow(
            HelloWorkflow.run,
            HelloInput(
                extension=ResolveExtensionInput(family="guardrails", name="dummy"),
                wait_seconds=86_400.0,  # a day-long durable timer — skipped instantly
            ),
            id="hello-timeskip",
            task_queue=TQ_DEFAULT,
        )
    assert result.implementation == "DummyDetector"
    assert result.family == "guardrails"


async def test_activity_resolves_extension_only_via_registry() -> None:
    activities = SystemActivities(_runtime_context())
    output = await activities.resolve_extension(
        ResolveExtensionInput(family="guardrails", name="dummy")
    )
    assert output.implementation == "DummyDetector"

    with pytest.raises(KeyError, match="no guardrails implementation named 'ghost'"):
        await activities.resolve_extension(ResolveExtensionInput(family="guardrails", name="ghost"))
    with pytest.raises(ValueError, match="unknown extension family"):
        await activities.resolve_extension(ResolveExtensionInput(family="warp", name="x"))


def test_task_queue_constants_match_spec() -> None:
    assert ALL_TASK_QUEUES == ("tq-default", "tq-crew", "tq-heavy", "tq-io")
