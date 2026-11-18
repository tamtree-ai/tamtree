"""R1 (architecture review F1): the stranded-run sweep fails a `queued` run
whose workflow never started, and leaves one whose workflow exists."""

from typing import Any

import pytest
from tamtree_engine import EngineSettings, InMemoryObjectStore, RuntimeContext
from tamtree_engine.activities.stranded_runs import NEVER_STARTED, StrandedRunActivities
from tamtree_engine.models import StrandedRun, StrandedRunSweepInput
from tamtree_kernel import PluginRegistry
from temporalio.service import RPCError, RPCStatusCode
from temporalio.testing import ActivityEnvironment


class _Scanner:
    def __init__(self, runs: list[StrandedRun]) -> None:
        self.runs = runs
        self.asked: list[tuple[int, int]] = []

    async def stranded_runs(self, *, older_than_s: int, limit: int) -> list[StrandedRun]:
        self.asked.append((older_than_s, limit))
        return self.runs


class _Runs:
    def __init__(self) -> None:
        self.transitions: list[tuple[str, str, str, Any]] = []

    async def transition_run(
        self, workspace_id: str, run_id: str, status: str, *, error: Any = None, **_: Any
    ) -> None:
        self.transitions.append((workspace_id, run_id, status, error))


class _Handle:
    def __init__(self, exists: bool) -> None:
        self.exists = exists

    async def describe(self) -> object:
        if not self.exists:
            raise RPCError("not found", RPCStatusCode.NOT_FOUND, b"")
        return object()


class _Client:
    def __init__(self, existing: set[str]) -> None:
        self.existing = existing

    def get_workflow_handle(self, workflow_id: str) -> _Handle:
        return _Handle(workflow_id in self.existing)


def _ctx(scanner: _Scanner | None, runs: _Runs | None) -> RuntimeContext:
    return RuntimeContext(
        registry=PluginRegistry(),
        settings=EngineSettings(),
        object_store=InMemoryObjectStore(),
        runs=runs,  # type: ignore[arg-type]
        stranded_runs=scanner,
    )


async def test_a_run_with_no_workflow_is_failed_and_one_with_a_workflow_is_left() -> None:
    scanner = _Scanner(
        [
            StrandedRun(workspace_id="ws", run_id="lost"),
            StrandedRun(workspace_id="ws", run_id="late"),
        ]
    )
    runs = _Runs()
    client = _Client({"run-late"})

    async def _runs_client() -> Any:
        return client

    activities = StrandedRunActivities(_ctx(scanner, runs), runs_client=_runs_client)
    result = await ActivityEnvironment().run(
        activities.sweep_stranded_runs, StrandedRunSweepInput(stranded_after_s=600, limit=50)
    )
    assert (result.failed, result.started) == (1, 1)
    assert runs.transitions == [("ws", "lost", "failed", NEVER_STARTED)]
    assert scanner.asked == [(600, 50)]


async def test_nothing_stranded_never_reaches_temporal() -> None:
    async def _runs_client() -> Any:
        raise AssertionError("no client needed")

    activities = StrandedRunActivities(_ctx(_Scanner([]), _Runs()), runs_client=_runs_client)
    result = await ActivityEnvironment().run(
        activities.sweep_stranded_runs, StrandedRunSweepInput()
    )
    assert (result.failed, result.started) == (0, 0)


async def test_a_worker_without_the_scanner_does_nothing() -> None:
    async def _runs_client() -> Any:
        raise AssertionError("no client needed")

    activities = StrandedRunActivities(_ctx(None, _Runs()), runs_client=_runs_client)
    result = await ActivityEnvironment().run(
        activities.sweep_stranded_runs, StrandedRunSweepInput()
    )
    assert result.failed == 0


async def test_another_temporal_error_is_not_mistaken_for_a_missing_workflow() -> None:
    class _Down(_Handle):
        async def describe(self) -> object:
            raise RPCError("unavailable", RPCStatusCode.UNAVAILABLE, b"")

    class _DownClient(_Client):
        def get_workflow_handle(self, workflow_id: str) -> _Handle:
            return _Down(False)

    runs = _Runs()

    async def _runs_client() -> Any:
        return _DownClient(set())

    activities = StrandedRunActivities(
        _ctx(_Scanner([StrandedRun(workspace_id="ws", run_id="r")]), runs),
        runs_client=_runs_client,
    )
    with pytest.raises(Exception):  # noqa: B017 - the error boundary decides the type
        await ActivityEnvironment().run(activities.sweep_stranded_runs, StrandedRunSweepInput())
    assert runs.transitions == []  # never failed on a guess


async def test_the_worker_takes_its_activity_limit_from_the_settings() -> None:
    """R2: `create_worker` passes `EngineSettings.max_concurrent_activities`."""
    from tamtree_engine import TQ_DEFAULT
    from tamtree_engine.temporal import create_worker
    from temporalio.contrib.pydantic import pydantic_data_converter
    from temporalio.testing import WorkflowEnvironment

    env = await WorkflowEnvironment.start_time_skipping(data_converter=pydantic_data_converter)
    try:
        ctx = RuntimeContext(
            registry=PluginRegistry(),
            settings=EngineSettings(max_concurrent_activities=7),
            object_store=InMemoryObjectStore(),
        )
        worker = create_worker(env.client, ctx, TQ_DEFAULT)
        assert worker.config()["max_concurrent_activities"] == 7
    finally:
        await env.shutdown()
