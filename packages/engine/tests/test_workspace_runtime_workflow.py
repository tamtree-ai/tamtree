"""D16 batch 3 `WorkspaceRuntimeSweepWorkflow`: the fan-out shape over the
`WorkspaceRuntimeReconciler` seam.

The state machine lives behind the seam and is tested against a real database in
the server package. What these tests prove is the *orchestration*, which carries
one property the seam cannot: **one failing runtime is not the fleet's problem**.
A sweep that propagated a single unreachable pod would be retried whole by its
schedule, re-reconciling every healthy runtime to get back to the broken one —
and a tenant having a bad minute would delay everyone else's health report, which
is the interval SEC-D3's isolation floor is bounded by.
"""

import contextlib
from collections.abc import AsyncIterator

import pytest
from tamtree_engine import (
    EngineSettings,
    RuntimeContext,
    RuntimeReconcileResult,
    RuntimeSweepInput,
)
from tamtree_engine.runtime import TQ_DEFAULT
from tamtree_engine.temporal import create_worker
from tamtree_engine.workflows import WorkspaceRuntimeSweepWorkflow
from tamtree_sdk import PluginRegistry
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment


class FakeReconciler:
    """A fleet that answers however the test needs it to, per workspace."""

    def __init__(
        self,
        workspace_ids: list[str] | None = None,
        outcomes: dict[str, RuntimeReconcileResult | Exception] | None = None,
    ) -> None:
        self._workspace_ids = workspace_ids or []
        self._outcomes = outcomes or {}
        self.scanned: list[int] = []
        self.reconciled: list[str] = []

    async def scan(self, *, limit: int) -> list[str]:
        self.scanned.append(limit)
        return list(self._workspace_ids)

    async def reconcile(self, workspace_id: str) -> RuntimeReconcileResult:
        self.reconciled.append(workspace_id)
        outcome = self._outcomes.get(workspace_id)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome or RuntimeReconcileResult(workspace_id=workspace_id, status="ready")


def _ctx(reconciler: FakeReconciler | None) -> RuntimeContext:
    return RuntimeContext(
        registry=PluginRegistry(), settings=EngineSettings(), workspace_runtimes=reconciler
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


@contextlib.asynccontextmanager
async def _worker(client: Client, ctx: RuntimeContext) -> AsyncIterator[None]:
    async with create_worker(client, ctx, TQ_DEFAULT):
        yield


async def _sweep(client: Client, ctx: RuntimeContext, *, id: str) -> object:
    async with _worker(client, ctx):
        return await client.execute_workflow(
            WorkspaceRuntimeSweepWorkflow.run,
            RuntimeSweepInput(max_runtimes=25),
            id=id,
            task_queue=TQ_DEFAULT,
        )


async def test_the_sweep_reconciles_every_workspace_the_scan_returned(client: Client) -> None:
    reconciler = FakeReconciler(["ws-1", "ws-2", "ws-3"])

    result = await _sweep(client, _ctx(reconciler), id="rt-sweep-all")

    assert sorted(reconciler.reconciled) == ["ws-1", "ws-2", "ws-3"]
    assert (result.scanned, result.reconciled, result.failed) == (3, 3, 0)  # type: ignore[attr-defined]
    assert reconciler.scanned == [25]


async def test_a_steady_fleet_reports_nothing_changed(client: Client) -> None:
    """What an operator watching a rollout wants to see is movement. Every
    runtime reconciled and none of them changed is the steady state, and it must
    be distinguishable from nothing having run."""
    reconciler = FakeReconciler(["ws-1", "ws-2"])

    result = await _sweep(client, _ctx(reconciler), id="rt-sweep-steady")

    assert (result.reconciled, result.changed) == (2, 0)  # type: ignore[attr-defined]


async def test_one_unreachable_runtime_does_not_take_the_fleet_down(client: Client) -> None:
    """The property this workflow exists to hold. The broken workspace is
    counted, the other two are reconciled, and the tick succeeds — because a
    sweep that raised would be retried whole against a fleet that was fine."""
    reconciler = FakeReconciler(
        ["ws-1", "ws-broken", "ws-3"],
        {"ws-broken": RuntimeError("the cluster refused the apply")},
    )

    result = await _sweep(client, _ctx(reconciler), id="rt-sweep-partial")

    assert (result.scanned, result.reconciled, result.failed) == (3, 2, 1)  # type: ignore[attr-defined]
    assert sorted(reconciler.reconciled)[:2] == ["ws-1", "ws-3"]


async def test_a_change_is_counted_as_one(client: Client) -> None:
    reconciler = FakeReconciler(
        ["ws-1", "ws-2"],
        {"ws-2": RuntimeReconcileResult(workspace_id="ws-2", status="ready", changed=True)},
    )

    result = await _sweep(client, _ctx(reconciler), id="rt-sweep-changed")

    assert result.changed == 1  # type: ignore[attr-defined]


async def test_a_worker_with_no_fleet_reports_an_empty_tick(client: Client) -> None:
    """Self-host, the CLI local runner, the kernel smoke: no reconciler is
    wired, so the tick scans nothing rather than failing its schedule — the same
    shape the retention, partition and KB-sync ticks take."""
    result = await _sweep(client, _ctx(None), id="rt-sweep-empty")

    assert (result.scanned, result.reconciled, result.failed) == (0, 0, 0)  # type: ignore[attr-defined]
