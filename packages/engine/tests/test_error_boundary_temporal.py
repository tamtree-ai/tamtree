"""T1.3 acceptance, under a real Temporal environment.

The motivating incident replayed: a crew segment whose activity raises the
`sqlalchemy → asyncpg UndefinedColumnError` chain. What must hold is not just
"the run fails" but *how* it fails — once, typed, and with nothing of the
original exception in anything Temporal serializes.
"""

from collections.abc import AsyncIterator, Callable
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    CrewRunInput,
    CrewWorkflow,
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    RuntimeContext,
    StepRecord,
    UsageTotals,
)
from tamtree_engine.lifecycle import RunLifecycleStatus
from tamtree_engine.models import ErrorReport
from tamtree_engine.temporal import create_worker
from tamtree_sdk import FlowDefinition, NodeManifest, PluginRegistry
from tamtree_sdk.groups import GROUP_NODES
from temporalio.client import Client, WorkflowFailureError
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.exceptions import ActivityError, ApplicationError
from temporalio.testing import WorkflowEnvironment

from .poll_store_stubs import PollStoreStubs

WS = "ws-boundary"

#: The incident's innermost cause, without depending on asyncpg being installed.
UndefinedColumnError: type[Exception] = type(
    "UndefinedColumnError", (Exception,), {"__module__": "asyncpg.exceptions"}
)
ProgrammingError: type[Exception] = type(
    "ProgrammingError", (Exception,), {"__module__": "sqlalchemy.exc"}
)

_SQL = (
    "(asyncpg.exceptions.UndefinedColumnError) column at.allow_autonomous does not "
    "exist\n[SQL: SELECT at.tool_id, at.allow_autonomous FROM agent_tools at]"
)


class AgentRootNode:
    manifest: ClassVar[NodeManifest] = NodeManifest.model_validate(
        {
            "name": "test.agent_root",
            "display_name": "Agent",
            "description": "crew root",
            "category": "AI",
            "kind": "ai_root",
            "inputs": [],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )

    async def execute(self, ctx: Any) -> dict[str, list[Any]]:
        raise NotImplementedError


def crew_flow() -> FlowDefinition:
    return FlowDefinition.model_validate(
        {
            "flow_type": "crew",
            "nodes": [
                {"id": "lead", "type": "test.agent_root", "position": (0.0, 0.0), "params": {}}
            ],
            "connections": [],
            "nodes_in_order": ["lead"],
        }
    )


class DriftingRunner:
    """SegmentRunner double that raises the incident's exact exception chain,
    counting attempts so the retry behavior is observable."""

    def __init__(self) -> None:
        self.attempts = 0

    async def run_segment(
        self, segment: dict[str, Any], *, heartbeat: Callable[[], None]
    ) -> dict[str, Any]:
        self.attempts += 1
        try:
            raise UndefinedColumnError("column at.allow_autonomous does not exist")
        except Exception as cause:
            raise ProgrammingError(_SQL) from cause

    async def extract_memory(self, payload: dict[str, Any]) -> None:
        return None

    async def erase_threads(self, workspace_id: str, conversation_ids: list[str]) -> None:
        return None


class HealthyRunner(DriftingRunner):
    """The concurrent run that must keep succeeding while the other fails."""

    async def run_segment(
        self, segment: dict[str, Any], *, heartbeat: Callable[[], None]
    ) -> dict[str, Any]:
        heartbeat()
        self.attempts += 1
        return {"kind": "final_answer", "turns_used": 1, "answer": "fine"}


class SpyRunStore(PollStoreStubs):
    def __init__(self) -> None:
        self.transitions: list[tuple[str, RunLifecycleStatus, dict[str, str] | None]] = []

    async def transition_run(
        self,
        workspace_id: str,
        run_id: str,
        status: RunLifecycleStatus,
        *,
        error: dict[str, str] | None = None,
    ) -> None:
        self.transitions.append((run_id, status, error))

    async def record_step(self, record: StepRecord) -> None:
        return None

    async def budget_exceeded(self, workspace_id: str) -> bool:
        return False

    async def usage_totals(self, workspace_id: str, run_id: str) -> UsageTotals:
        return UsageTotals()

    async def clear_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str
    ) -> None:
        return None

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
    ) -> None:
        return None


class CollectingReporter:
    def __init__(self) -> None:
        self.reports: list[ErrorReport] = []

    async def report(self, report: ErrorReport) -> None:
        self.reports.append(report)


def _runtime(runner: Any, reporter: CollectingReporter | None = None) -> RuntimeContext:
    registry = PluginRegistry()
    root = AgentRootNode()
    registry.register(GROUP_NODES, root.manifest.name, root, plugin="test-plugin")
    return RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        flows=InMemoryFlowProvider({("flow-crew", 1): crew_flow()}),
        runs=SpyRunStore(),
        crew=runner,
        errors=reporter,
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


def _run(run_id: str) -> CrewRunInput:
    return CrewRunInput(
        run_id=run_id,
        flow_id="flow-crew",
        flow_version=1,
        workspace_id=WS,
        conversation_id=f"conv-{run_id}",
    )


async def _execute(client: Client, ctx: RuntimeContext, run: CrewRunInput) -> Any:
    async with create_worker(client, ctx, TQ_DEFAULT):
        return await client.execute_workflow(
            CrewWorkflow.run, run, id=f"wf-{run.run_id}", task_queue=TQ_DEFAULT
        )


def _application_cause(error: BaseException) -> ApplicationError:
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, ApplicationError):
            return cause
        cause = cause.__cause__
    raise AssertionError(f"no ApplicationError in {error!r}")


async def test_a_deterministic_fault_fails_the_activity_exactly_once(client: Client) -> None:
    """G1: `run_crew_segment` retries up to 3 times by policy. A
    non-retryable classification short-circuits that — three identical
    attempts of a deterministic failure is the noise this change removes."""
    runner = DriftingRunner()
    with pytest.raises(WorkflowFailureError):
        await _execute(client, _runtime(runner), _run("run-drift-1"))
    assert runner.attempts == 1


async def test_the_failure_reaches_the_workflow_typed(client: Client) -> None:
    runner = DriftingRunner()
    with pytest.raises(WorkflowFailureError) as raised:
        await _execute(client, _runtime(runner), _run("run-drift-2"))

    cause = _application_cause(raised.value)
    assert cause.type == "platform.schema_drift"
    assert cause.non_retryable


async def test_nothing_of_the_original_exception_is_serialized(client: Client) -> None:
    """G4 at the Temporal boundary: the failure payload is visible to anyone
    with namespace access, so it must carry no SQL, no parameters, no frames."""
    with pytest.raises(WorkflowFailureError) as raised:
        await _execute(client, _runtime(DriftingRunner()), _run("run-drift-3"))

    serialized = repr(raised.value)
    for leak in ("allow_autonomous", "agent_tools", "SELECT", "Traceback", "run_segment"):
        assert leak not in serialized, serialized


async def test_the_run_row_records_the_classified_error(client: Client) -> None:
    """G2: the run reaches a terminal status carrying the structured error."""
    ctx = _runtime(DriftingRunner())
    with pytest.raises(WorkflowFailureError):
        await _execute(client, ctx, _run("run-drift-4"))

    store = ctx.runs
    assert isinstance(store, SpyRunStore)
    terminal = [t for t in store.transitions if t[1] == "failed"]
    assert terminal, store.transitions
    message = str(terminal[-1][2])
    assert "allow_autonomous" not in message
    assert "ERR-" in message


async def test_the_operator_report_holds_what_the_tenant_never_sees(client: Client) -> None:
    """G3: capture-once. The traceback the tenant is spared is on file."""
    reporter = CollectingReporter()
    with pytest.raises(WorkflowFailureError):
        await _execute(client, _runtime(DriftingRunner(), reporter), _run("run-drift-5"))

    assert len(reporter.reports) == 1
    report = reporter.reports[0]
    assert report.code == "platform.schema_drift"
    assert report.workspace_id == WS
    assert report.run_id == "run-drift-5"
    assert report.activity == "run_crew_segment"
    assert "allow_autonomous" in report.message
    assert "Traceback" in report.traceback


async def test_the_worker_keeps_serving_other_runs(client: Client) -> None:
    """G5: a per-run fault never takes the worker down, or looks like it did."""
    healthy = HealthyRunner()
    async with create_worker(client, _runtime(DriftingRunner()), TQ_DEFAULT):
        with pytest.raises(WorkflowFailureError):
            await client.execute_workflow(
                CrewWorkflow.run,
                _run("run-drift-6"),
                id="wf-run-drift-6",
                task_queue=TQ_DEFAULT,
            )

    async with create_worker(client, _runtime(healthy), TQ_DEFAULT):
        output = await client.execute_workflow(
            CrewWorkflow.run, _run("run-ok-1"), id="wf-run-ok-1", task_queue=TQ_DEFAULT
        )
    assert output.status == "succeeded"
    assert healthy.attempts == 1


async def test_a_tenant_fault_also_fails_once_and_keeps_its_detail(client: Client) -> None:
    """The other half of the taxonomy: a flow with no Agent root is the
    tenant's to fix, so the message keeps its domain detail."""

    class NoRootProvider(InMemoryFlowProvider):
        pass

    ctx = _runtime(HealthyRunner())
    empty = FlowDefinition.model_validate(
        {"flow_type": "crew", "nodes": [], "connections": [], "nodes_in_order": []}
    )
    ctx = RuntimeContext(
        registry=ctx.registry,
        settings=ctx.settings,
        object_store=ctx.object_store,
        flows=NoRootProvider({("flow-crew", 1): empty}),
        runs=SpyRunStore(),
        crew=ctx.crew,
    )
    with pytest.raises(WorkflowFailureError) as raised:
        await _execute(client, ctx, _run("run-noroot-1"))

    cause = _application_cause(raised.value)
    assert cause.type == "workflow.missing_agent_root"
    assert "no Agent root node" in str(cause.message)
    assert isinstance(raised.value.cause, ActivityError)
