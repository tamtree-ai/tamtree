"""P9.2 error workflows — flow-level on-failure handler dispatch.

A failed *top-level* run whose flow names `settings.error_flow_id` dispatches
one run of that handler with the error payload as its trigger items (the
`ScheduleFireWorkflow` pattern: run row from an activity, ABANDON child).
Dispatch is best-effort and guarded store-side; nested children never
dispatch — the parent owns the run's lifecycle.
"""

from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    CrewRunInput,
    CrewWorkflow,
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    PipelineWorkflow,
    RunInput,
    RuntimeContext,
    StepRecord,
    UsageTotals,
)
from tamtree_engine.lifecycle import RunLifecycleStatus, validate_transition
from tamtree_engine.models import TriggeredRun
from tamtree_engine.stores import trigger_input_key
from tamtree_engine.temporal import create_worker
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_nodes.utility import ErrorTriggerNode
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_NODES
from temporalio.client import Client, WorkflowFailureError
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.exceptions import ApplicationError
from temporalio.testing import WorkflowEnvironment

from .poll_store_stubs import PollStoreStubs


class DispatchingRunStore(PollStoreStubs):
    """RunStore double whose `create_error_run` records the dispatch and —
    when armed — hands back the handler run the workflow then starts."""

    def __init__(self, *, error_run_id: str | None = None) -> None:
        self.error_run_id = error_run_id
        self.error_calls: list[dict[str, str]] = []
        # Per-run statuses: the handler run is its own runs row, so its
        # lifecycle must not collide with the failed run's terminal status.
        self.statuses: dict[str, RunLifecycleStatus] = {}
        self.transitions: list[tuple[str, RunLifecycleStatus]] = []
        self.steps: list[StepRecord] = []
        self.cleared: list[tuple[str, str]] = []

    async def transition_run(
        self,
        workspace_id: str,
        run_id: str,
        status: RunLifecycleStatus,
        *,
        error: dict[str, str] | None = None,
        output_ref: str | None = None,
    ) -> None:
        if validate_transition(self.statuses.get(run_id, "queued"), status):
            self.statuses[run_id] = status
            self.transitions.append((run_id, status))

    async def record_step(self, record: StepRecord) -> None:
        self.steps.append(record)

    async def budget_exceeded(self, workspace_id: str) -> bool:
        return False

    async def usage_totals(self, workspace_id: str, run_id: str) -> UsageTotals:
        return UsageTotals(total_cost_usd=Decimal(0), tokens_in=0, tokens_out=0)

    async def clear_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str
    ) -> None:
        self.cleared.append((conversation_id, workflow_id))

    async def advance_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str, temporal: object
    ) -> str | None:
        # Nothing ever waits in this fake's queue: an advance clears the pointer.
        await self.clear_conversation(workspace_id, conversation_id, workflow_id=workflow_id)
        return None

    async def claim_queued_reply(
        self, workspace_id: str, conversation_id: str, *, run_id: str
    ) -> None:
        return None

    async def take_message(
        self, workspace_id: str, conversation_id: str, message_id: str, *, run_id: str
    ) -> None:
        return None

    async def deliver_message(
        self, workspace_id: str, conversation_id: str, message_id: str, *, run_id: str
    ) -> bool:
        return True

    async def create_triggered_run(
        self,
        workspace_id: str,
        flow_id: str,
        trigger_type: str,
        *,
        idempotency_key: str,
        trigger_id: str | None = None,
    ) -> None:
        return None

    async def create_error_run(
        self, workspace_id: str, flow_id: str, *, failed_run_id: str, idempotency_key: str
    ) -> TriggeredRun | None:
        self.error_calls.append(
            {
                "flow_id": flow_id,
                "failed_run_id": failed_run_id,
                "idempotency_key": idempotency_key,
            }
        )
        if self.error_run_id is None:
            return None  # store-side skip: unpublished handler / cascade guard
        return TriggeredRun(run_id=self.error_run_id, flow_version=1, task_queue=TQ_DEFAULT)


def _manifest(name: str, kind: str = "action") -> NodeManifest:
    return NodeManifest.model_validate(
        {
            "name": name,
            "display_name": name,
            "description": "test node",
            "category": "test",
            "kind": kind,
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )


class FailNode:
    manifest: ClassVar[NodeManifest] = _manifest("test.fail")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        raise RuntimeError("boom")


class ProbeNode:
    received: ClassVar[dict[str, list[Item]]] = {}
    manifest: ClassVar[NodeManifest] = _manifest("test.probe")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ProbeNode.received[ctx.node_id] = ctx.input_items()
        return {"main": ctx.input_items()}


class AgentRootNode:
    manifest: ClassVar[NodeManifest] = _manifest("test.agent_root", kind="ai_root")

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        raise NotImplementedError("crew roots run through the harness")


class ExplodingCrewRunner:
    """SegmentRunner double whose only segment fails terminally."""

    async def run_segment(self, segment: dict[str, Any], *, heartbeat: Any) -> dict[str, Any]:
        raise ApplicationError("segment blew up", non_retryable=True)


def _failing_flow(*, error_flow_id: str | None) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [{"id": "f", "type": "test.fail", "position": (0.0, 0.0)}],
            "connections": [],
            "nodes_in_order": ["f"],
            "settings": {"error_flow_id": error_flow_id},
        }
    )


def _handler_flow() -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "t", "type": "tamtree.error_trigger", "position": (0.0, 0.0)},
                {"id": "p", "type": "test.probe", "position": (1.0, 0.0)},
            ],
            "connections": [
                {"from_node": "t", "from_port": "main", "to_node": "p", "to_port": "main"}
            ],
            "nodes_in_order": ["t", "p"],
        }
    )


def _crew_flow(*, error_flow_id: str | None) -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "crew",
            "nodes": [{"id": "lead", "type": "test.agent_root", "position": (0.0, 0.0)}],
            "connections": [],
            "nodes_in_order": ["lead"],
            "settings": {"error_flow_id": error_flow_id},
        }
    )


def _ctx(
    flows: dict[tuple[str, int], FlowDefinition],
    runs: DispatchingRunStore,
    store: InMemoryObjectStore,
    crew: Any = None,
) -> RuntimeContext:
    registry = PluginRegistry()
    for impl in (FailNode(), ProbeNode(), AgentRootNode(), ErrorTriggerNode()):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    return RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=store,
        flows=InMemoryFlowProvider(flows),
        runs=runs,
        crew=crew,
    )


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


async def test_failed_pipeline_dispatches_error_workflow(client: Client) -> None:
    ProbeNode.received.clear()
    runs = DispatchingRunStore(error_run_id="run-err")
    store = InMemoryObjectStore()
    ctx = _ctx(
        {
            ("flow-main", 1): _failing_flow(error_flow_id="flow-err"),
            ("flow-err", 1): _handler_flow(),
        },
        runs,
        store,
    )
    run = RunInput(run_id="run-x", flow_id="flow-main", flow_version=1, workspace_id="ws-1")
    async with create_worker(client, ctx, TQ_DEFAULT):
        with pytest.raises(WorkflowFailureError):
            await client.execute_workflow(
                PipelineWorkflow.run, run, id="wf-run-x", task_queue=TQ_DEFAULT
            )
        # The handler ran as an ABANDONed top-level child with its own run row.
        await client.get_workflow_handle("run-run-err").result()
    assert runs.error_calls == [
        {"flow_id": "flow-err", "failed_run_id": "run-x", "idempotency_key": "errflow:run-x"}
    ]
    # The error payload was staged as the handler run's trigger items and
    # reached the handler's steps through its Error Trigger.
    doc = await store.get_json(trigger_input_key("ws-1", "run-err"))
    assert doc is not None
    (item,) = ProbeNode.received["p"]
    assert item.json_["error"]["message"] == "boom"
    assert item.json_["error"]["node_id"] == "f"
    assert item.json_["run_id"] == "run-x"
    assert item.json_["flow_id"] == "flow-main"


async def test_store_side_skip_means_no_handler_run(client: Client) -> None:
    ProbeNode.received.clear()
    runs = DispatchingRunStore(error_run_id=None)  # e.g. unpublished handler
    store = InMemoryObjectStore()
    ctx = _ctx(
        {
            ("flow-main", 1): _failing_flow(error_flow_id="flow-err"),
            ("flow-err", 1): _handler_flow(),
        },
        runs,
        store,
    )
    run = RunInput(run_id="run-skip", flow_id="flow-main", flow_version=1, workspace_id="ws-1")
    async with create_worker(client, ctx, TQ_DEFAULT):
        with pytest.raises(WorkflowFailureError):
            await client.execute_workflow(
                PipelineWorkflow.run, run, id="wf-run-skip", task_queue=TQ_DEFAULT
            )
    assert len(runs.error_calls) == 1  # dispatch attempted, store declined
    assert ProbeNode.received == {}  # no handler run started


async def test_flow_without_handler_never_dispatches(client: Client) -> None:
    runs = DispatchingRunStore(error_run_id="run-err")
    store = InMemoryObjectStore()
    ctx = _ctx({("flow-main", 1): _failing_flow(error_flow_id=None)}, runs, store)
    run = RunInput(run_id="run-none", flow_id="flow-main", flow_version=1, workspace_id="ws-1")
    async with create_worker(client, ctx, TQ_DEFAULT):
        with pytest.raises(WorkflowFailureError):
            await client.execute_workflow(
                PipelineWorkflow.run, run, id="wf-run-none", task_queue=TQ_DEFAULT
            )
    assert runs.error_calls == []


async def test_nested_child_failure_does_not_dispatch(client: Client) -> None:
    """A nested run (shared parent row) never dispatches the handler — the
    parent owns the run's lifecycle and its own settings decide."""
    runs = DispatchingRunStore(error_run_id="run-err")
    store = InMemoryObjectStore()
    ctx = _ctx(
        {
            ("flow-main", 1): _failing_flow(error_flow_id="flow-err"),
            ("flow-err", 1): _handler_flow(),
        },
        runs,
        store,
    )
    run = RunInput(
        run_id="run-nested",
        flow_id="flow-main",
        flow_version=1,
        workspace_id="ws-1",
        step_prefix="parent.",
    )
    async with create_worker(client, ctx, TQ_DEFAULT):
        with pytest.raises(WorkflowFailureError):
            await client.execute_workflow(
                PipelineWorkflow.run, run, id="wf-run-nested", task_queue=TQ_DEFAULT
            )
    assert runs.error_calls == []


async def test_failed_crew_dispatches_error_workflow(client: Client) -> None:
    ProbeNode.received.clear()
    runs = DispatchingRunStore(error_run_id="run-err")
    store = InMemoryObjectStore()
    ctx = _ctx(
        {("flow-crew", 1): _crew_flow(error_flow_id="flow-err"), ("flow-err", 1): _handler_flow()},
        runs,
        store,
        crew=ExplodingCrewRunner(),
    )
    run = CrewRunInput(
        run_id="run-c",
        flow_id="flow-crew",
        flow_version=1,
        workspace_id="ws-1",
        conversation_id="conv-1",
    )
    async with create_worker(client, ctx, TQ_DEFAULT):
        with pytest.raises(WorkflowFailureError):
            await client.execute_workflow(
                CrewWorkflow.run, run, id="wf-run-c", task_queue=TQ_DEFAULT
            )
        await client.get_workflow_handle("run-run-err").result()
    assert runs.error_calls == [
        {"flow_id": "flow-err", "failed_run_id": "run-c", "idempotency_key": "errflow:run-c"}
    ]
    (item,) = ProbeNode.received["p"]
    assert "segment blew up" in item.json_["error"]["message"]
    assert item.json_["error"]["node_id"] == ""
    # The conversation pointer was still finalized before dispatch (§6.9).
    assert runs.cleared and runs.cleared[0][0] == "conv-1"
