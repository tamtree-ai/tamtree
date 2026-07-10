"""P7.4: `EvalRunWorkflow` fans the suite's cases out as fresh child runs in
simulate mode and records the score through the `EvalGateway` seam.

The gateway (the server-side `tamtree_evals` bridge) is faked here — its real
implementation is exercised in `packages/server/tests/test_eval_gateway.py`;
what this file proves is the Temporal shape: the plan → fan-out → finalize
protocol, real child `CrewWorkflow` runs started cross-namespace-style
through the injected runs client with `simulate=True`, per-case fail-closed
behavior, and the plan-failure path marking the eval run failed."""

import uuid
from collections.abc import AsyncIterator, Callable
from typing import Any, ClassVar

import pytest
from tamtree_engine import (
    TQ_DEFAULT,
    EngineSettings,
    EvalCaseOutcome,
    EvalPlan,
    EvalRunInput,
    EvalRunOutput,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    RuntimeContext,
    StepRecord,
    UsageTotals,
)
from tamtree_engine.lifecycle import RunLifecycleStatus
from tamtree_engine.temporal import create_worker
from tamtree_engine.workflows import EvalRunWorkflow
from tamtree_sdk import FlowDefinition, NodeManifest, PluginRegistry
from tamtree_sdk.groups import GROUP_NODES
from temporalio.client import Client, WorkflowFailureError
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

WS = "11111111-1111-1111-1111-111111111111"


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


class AnswerRunner:
    """SegmentRunner double: every segment is an immediate final answer;
    records each `CrewSegmentInput` dump so the test can assert the child
    runs carried `simulate=True`."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def run_segment(
        self, segment: dict[str, Any], *, heartbeat: Callable[[], None]
    ) -> dict[str, Any]:
        heartbeat()
        self.calls.append(segment)
        return {"kind": "final_answer", "turns_used": 1, "answer": "done"}

    async def extract_memory(self, payload: dict[str, Any]) -> None:
        return None

    async def erase_threads(self, workspace_id: str, conversation_ids: list[str]) -> None:
        return None


class NullRunStore:
    async def transition_run(
        self,
        workspace_id: str,
        run_id: str,
        status: RunLifecycleStatus,
        *,
        error: dict[str, str] | None = None,
    ) -> None:
        return None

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
        self, workspace_id: str, flow_id: str, trigger_type: str, *, idempotency_key: str
    ) -> None:
        return None


class FakeEvalGateway:
    """EvalGateway double: real child runs, scripted evaluation. A case id
    listed in `broken_cases` raises from `evaluate_case_run` (the workflow
    must fail that case closed, not the eval run)."""

    def __init__(self, case_ids: list[str], *, broken_cases: set[str] | None = None) -> None:
        self.case_ids = case_ids
        self.broken_cases = broken_cases or set()
        self.created: dict[str, str] = {}  # case_id -> run_id
        self.evaluated: list[dict[str, Any]] = []
        self.recorded: list[dict[str, Any]] = []
        self.fail_plan: str | None = None

    async def load_plan(self, workspace_id: str, eval_run_id: str) -> EvalPlan:
        if self.fail_plan is not None:
            raise ValueError(self.fail_plan)
        return EvalPlan(
            workspace_id=workspace_id,
            eval_run_id=eval_run_id,
            flow_id="flow-crew",
            flow_version=1,
            flow_type="crew",
            task_queue=TQ_DEFAULT,
            judge_profile_name="suite-judge",
            case_ids=list(self.case_ids),
        )

    async def create_case_run(
        self, workspace_id: str, *, eval_run_id: str, case_id: str, flow_id: str, flow_version: int
    ) -> str:
        if case_id not in self.created:  # idempotent per (eval_run, case)
            # Fresh uuid per case (memoized): unique across the module's
            # shared Temporal env, stable across activity retries.
            self.created[case_id] = str(uuid.uuid4())
        return self.created[case_id]

    async def evaluate_case_run(
        self,
        workspace_id: str,
        *,
        case_id: str,
        run_id: str,
        judge_profile_name: str | None,
        run_status: str,
        run_error: str | None = None,
        answer: str | None = None,
    ) -> EvalCaseOutcome:
        if case_id in self.broken_cases:
            raise RuntimeError(f"evaluation exploded for {case_id}")
        self.evaluated.append(
            {
                "case_id": case_id,
                "run_id": run_id,
                "judge_profile_name": judge_profile_name,
                "run_status": run_status,
                "answer": answer,
            }
        )
        return EvalCaseOutcome(
            case_id=case_id,
            run_id=run_id,
            passed=run_status == "succeeded" and answer == "done",
        )

    async def record_results(
        self,
        workspace_id: str,
        eval_run_id: str,
        *,
        outcomes: list[EvalCaseOutcome],
        error: str | None = None,
    ) -> float:
        passed = sum(1 for outcome in outcomes if outcome.passed)
        score = passed / len(outcomes) if outcomes else 0.0
        self.recorded.append(
            {"eval_run_id": eval_run_id, "outcomes": list(outcomes), "error": error}
        )
        return score if error is None else 0.0


def _runtime(gateway: FakeEvalGateway, runner: AnswerRunner) -> RuntimeContext:
    registry = PluginRegistry()
    root = AgentRootNode()
    registry.register(GROUP_NODES, root.manifest.name, root, plugin="test-plugin")
    return RuntimeContext(
        registry=registry,
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        flows=InMemoryFlowProvider({("flow-crew", 1): crew_flow()}),
        runs=NullRunStore(),
        crew=runner,
        evals=gateway,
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


async def _execute(client: Client, ctx: RuntimeContext, eval_run_id: str) -> EvalRunOutput:
    async with create_worker(client, ctx, TQ_DEFAULT, eval_runs_client=client):
        return await client.execute_workflow(
            EvalRunWorkflow.run,
            EvalRunInput(workspace_id=WS, eval_run_id=eval_run_id),
            id=f"eval-run-{eval_run_id}",
            task_queue=TQ_DEFAULT,
        )


async def test_fan_out_runs_every_case_in_simulate_mode(client: Client) -> None:
    gateway = FakeEvalGateway(["case-1", "case-2"])
    runner = AnswerRunner()
    output = await _execute(client, _runtime(gateway, runner), "eval-1")

    assert output.status == "succeeded"
    assert output.cases == 2
    assert output.score == 1.0
    # Both cases got their own child run, and each child ran with simulate=True
    # and a run-scoped synthetic conversation (never a real thread).
    assert set(gateway.created) == {"case-1", "case-2"}
    assert len(runner.calls) == 2
    for segment in runner.calls:
        assert segment["run"]["simulate"] is True
        assert segment["run"]["conversation_id"] == segment["run"]["run_id"]
    # The evaluation saw the finished run: crew answer + suite judge profile.
    assert {item["case_id"] for item in gateway.evaluated} == {"case-1", "case-2"}
    for item in gateway.evaluated:
        assert item["run_status"] == "succeeded"
        assert item["answer"] == "done"
        assert item["judge_profile_name"] == "suite-judge"
    # The terminal write got every outcome.
    assert len(gateway.recorded) == 1
    assert gateway.recorded[0]["error"] is None
    assert all(outcome.passed for outcome in gateway.recorded[0]["outcomes"])


async def test_broken_case_fails_closed_without_failing_the_eval_run(client: Client) -> None:
    gateway = FakeEvalGateway(["case-1", "case-2"], broken_cases={"case-2"})
    output = await _execute(client, _runtime(gateway, AnswerRunner()), "eval-2")

    assert output.status == "succeeded"  # the eval run completes
    assert output.cases == 2
    assert output.score == 0.5  # the broken case scored as failed, not skipped
    outcomes = {o.case_id: o for o in gateway.recorded[0]["outcomes"]}
    assert outcomes["case-1"].passed
    assert not outcomes["case-2"].passed
    assert "evaluation exploded" in (outcomes["case-2"].detail or "")


async def test_plan_failure_marks_the_eval_run_failed(client: Client) -> None:
    gateway = FakeEvalGateway(["case-1"])
    gateway.fail_plan = "flow no longer exists"
    with pytest.raises(WorkflowFailureError):
        await _execute(client, _runtime(gateway, AnswerRunner()), "eval-3")
    assert len(gateway.recorded) == 1
    assert gateway.recorded[0]["error"] is not None
    assert "flow no longer exists" in gateway.recorded[0]["error"]
    assert gateway.recorded[0]["outcomes"] == []


async def test_case_run_creation_is_idempotent_across_retries(client: Client) -> None:
    """A transient evaluate failure retries the whole case activity; the
    second attempt must reuse the original child run (same run id), not
    start a second one."""

    class FlakyGateway(FakeEvalGateway):
        def __init__(self) -> None:
            super().__init__(["case-1"])
            self.attempts = 0

        async def evaluate_case_run(self, *args: Any, **kwargs: Any) -> EvalCaseOutcome:
            self.attempts += 1
            if self.attempts == 1:
                raise RuntimeError("transient evaluation outage")
            return await super().evaluate_case_run(*args, **kwargs)

    gateway = FlakyGateway()
    runner = AnswerRunner()
    output = await _execute(client, _runtime(gateway, runner), "eval-4")
    assert output.status == "succeeded"
    assert gateway.attempts == 2
    # One child run, executed once: the retry replayed the completed
    # `run-<id>` workflow's result instead of running the flow again.
    assert len(gateway.created) == 1
    assert len(runner.calls) == 1
    assert runner.calls[0]["run"]["run_id"] == gateway.created["case-1"]
