"""Engine API E1/E3, the engine's half: a pipeline run starts one delivery
per edge (the park, then the end), each in its own `CallbackDeliveryWorkflow`,
and only for a flow that has a callback.

The deliverer here is a recording double. What it sends, how it signs and
when it refuses are the server's half, `packages/server/tests/test_callbacks.py`.
"""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    DeliveryRequest,
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    PipelineWorkflow,
    RunInput,
    RuntimeContext,
)
from tamtree_engine.models import HumanMessage
from tamtree_engine.temporal import create_worker
from temporalio.client import Client, WorkflowFailureError, WorkflowHandle
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.exceptions import ApplicationError, CancelledError
from temporalio.testing import WorkflowEnvironment

from .test_approval import ProbeNode, RecordingEvents, RecordingRunStore, _flow, _registry


class RecordingDeliverer:
    """`OutputDeliverer` double: records (key, event) per delivery. Fails
    every attempt when `failing`, or only the first `fail_first` attempts."""

    def __init__(self, *, failing: bool = False, fail_first: int = 0) -> None:
        self.deliveries: list[tuple[str, str]] = []
        self.attempts = 0
        self._failing = failing
        self._fail_first = fail_first

    async def deliver(self, run_id: str, idempotency_key: str, payload: Any) -> None:
        self.attempts += 1
        if self._failing or self.attempts <= self._fail_first:
            raise ApplicationError("receiver down", type="callback.delivery_failed")
        request = DeliveryRequest.model_validate(payload)
        self.deliveries.append((idempotency_key, request.event))


class Directory:
    def __init__(self, *, configured: bool) -> None:
        self._configured = configured

    async def has_callback(self, workspace_id: str, flow_id: str) -> bool:
        return self._configured


@pytest.fixture
async def env() -> AsyncIterator[WorkflowEnvironment]:
    """One environment per test, not per module. Once a run has abandoned a
    delivery child, the time-skipping test server stops skipping for every
    later workflow in it, so the next test's day-long gate waits in real time.
    Production Temporal has no time-skipping; the child pattern is fine there."""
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


@pytest.fixture(autouse=True)
def _reset() -> None:
    ProbeNode.received.clear()


def _ctx(deliverer: RecordingDeliverer, directory: Directory | None) -> RuntimeContext:
    return RuntimeContext(
        registry=_registry(),
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        flows=InMemoryFlowProvider({("flow-1", 1): _flow()}),
        runs=RecordingRunStore(),
        events=RecordingEvents(),
        deliverer=deliverer,
        callbacks=directory,
    )


def _run_input(run_id: str) -> RunInput:
    return RunInput(run_id=run_id, flow_id="flow-1", flow_version=1, workspace_id="ws-1")


async def _drain(client: Client, *keys: str) -> None:
    """Wait out each delivery workflow, so a test asserts on every attempt
    rather than on however many landed before the worker closed."""
    for key in keys:
        await client.get_workflow_handle(f"callback-{key}").result()


async def _until(predicate: Any, what: str) -> None:
    for _ in range(200):
        if predicate():
            return
        await asyncio.sleep(0.05)
    raise AssertionError(f"timed out waiting for {what}")


async def test_a_run_that_parks_then_completes_delivers_both_edges_in_order(
    client: Client,
) -> None:
    """E3's accept. The decision is sent once the park's delivery has landed,
    as a person's would be; a person takes longer than a delivery does."""
    deliverer = RecordingDeliverer()
    async with create_worker(client, _ctx(deliverer, Directory(configured=True)), TQ_DEFAULT):
        handle: WorkflowHandle[Any, Any] = await client.start_workflow(
            PipelineWorkflow.run, _run_input("cb-park"), id="run-cb-park", task_queue=TQ_DEFAULT
        )
        await _until(lambda: deliverer.deliveries, "the park's delivery")
        await handle.signal(
            PipelineWorkflow.human_input, HumanMessage(decision="approve", content="ok")
        )
        output = await handle.result()
        await _drain(client, "cb-park:awaiting_human:ap", "cb-park:completed")
    assert output.status == "succeeded"
    assert deliverer.deliveries == [
        ("cb-park:awaiting_human:ap", "run.awaiting_human"),
        ("cb-park:completed", "run.completed"),
    ]


async def test_a_flow_without_a_callback_starts_no_delivery(client: Client) -> None:
    deliverer = RecordingDeliverer()
    for directory in (Directory(configured=False), None):
        async with create_worker(client, _ctx(deliverer, directory), TQ_DEFAULT):
            output = await client.execute_workflow(
                PipelineWorkflow.run,
                _run_input(f"cb-none-{directory is None}"),
                id=f"run-cb-none-{directory is None}",
                task_queue=TQ_DEFAULT,
            )
        assert output.status == "succeeded"  # silence rejected, the run still ended
    assert deliverer.attempts == 0


async def test_a_receiver_that_is_down_does_not_hold_up_the_run(client: Client) -> None:
    """Delivery is a separate workflow, abandoned by the run: the run ends on
    its own schedule, and whatever awaits its result is not kept waiting
    through five failed attempts."""
    deliverer = RecordingDeliverer(failing=True)
    async with create_worker(client, _ctx(deliverer, Directory(configured=True)), TQ_DEFAULT):
        handle: WorkflowHandle[Any, Any] = await client.start_workflow(
            PipelineWorkflow.run, _run_input("cb-down"), id="run-cb-down", task_queue=TQ_DEFAULT
        )
        await _until(lambda: deliverer.attempts >= 1, "the first park attempt")
        await handle.signal(
            PipelineWorkflow.human_input, HumanMessage(decision="approve", content="ok")
        )
        output = await asyncio.wait_for(handle.result(), timeout=10)
        # Five failed attempts end the delivery quietly, not as a failure.
        await _drain(client, "cb-down:awaiting_human:ap", "cb-down:completed")
    assert output.status == "succeeded"
    assert deliverer.deliveries == []
    assert deliverer.attempts == 10


async def test_a_retried_delivery_is_sent_once(client: Client) -> None:
    """E1's accept, the engine's half: a receiver error retries the activity,
    and the run still reports one delivery for its end. The retry after a
    successful send is the server's ledger, `test_callbacks.py`."""
    deliverer = RecordingDeliverer(fail_first=1)
    async with create_worker(client, _ctx(deliverer, Directory(configured=True)), TQ_DEFAULT):
        handle: WorkflowHandle[Any, Any] = await client.start_workflow(
            PipelineWorkflow.run, _run_input("cb-retry"), id="run-cb-retry", task_queue=TQ_DEFAULT
        )
        await _until(lambda: deliverer.deliveries, "the park's delivery, after one retry")
        await handle.signal(
            PipelineWorkflow.human_input, HumanMessage(decision="approve", content="ok")
        )
        await handle.result()
        await _drain(client, "cb-retry:awaiting_human:ap", "cb-retry:completed")
    assert deliverer.attempts == 3  # one failed park attempt, its retry, the end
    assert deliverer.deliveries == [
        ("cb-retry:awaiting_human:ap", "run.awaiting_human"),
        ("cb-retry:completed", "run.completed"),
    ]


async def test_cancelling_a_parked_run_delivers_its_end(client: Client) -> None:
    """A cancel finalizes through `_finalize`, so the app hears the run ended
    rather than waiting on a gate nobody will answer."""
    deliverer = RecordingDeliverer()
    async with create_worker(client, _ctx(deliverer, Directory(configured=True)), TQ_DEFAULT):
        handle: WorkflowHandle[Any, Any] = await client.start_workflow(
            PipelineWorkflow.run, _run_input("cb-cancel"), id="run-cb-cancel", task_queue=TQ_DEFAULT
        )
        await _until(lambda: deliverer.deliveries, "the park's delivery")
        await handle.cancel()
        with pytest.raises(WorkflowFailureError) as excinfo:
            await handle.result()
        assert isinstance(excinfo.value.cause, CancelledError)
        await _drain(client, "cb-cancel:awaiting_human:ap", "cb-cancel:completed")
    assert deliverer.deliveries == [
        ("cb-cancel:awaiting_human:ap", "run.awaiting_human"),
        ("cb-cancel:completed", "run.completed"),
    ]
