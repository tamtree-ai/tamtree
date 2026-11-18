"""R1 (architecture review F1): fail the runs whose workflow never started.

Every request-side entry point admits a run in two steps: commit a `runs` row
`queued`, then call Temporal `start_workflow`. They cannot be one step. When
the second fails (Temporal unreachable, the API pod killed in between, a
timeout), the row stays `queued`: it shows as queued forever and holds one of
the workspace's concurrency slots (`concurrency.py` counts `queued` and
`running`). A few minutes of Temporal outage under load could leave a workspace
unable to start anything.

This sweep, in `tamtree-system`, finds those rows (`StrandedRunScanner`) and,
for each one with no workflow behind its deterministic id, marks it `failed`
with an error that says what happened, so the slot is freed and the person who
started it sees why. A row whose workflow exists is left alone: the worker just
has not picked it up yet.

Failing rather than restarting is deliberate. Restarting needs the start
payload each entry point builds its own way (pipeline or crew, run options,
replays), which is the duplication R6's single `start_run` removes; the
restart belongs there.
"""

import logging
from collections.abc import Awaitable, Callable

from temporalio import activity
from temporalio.client import Client
from temporalio.service import RPCError, RPCStatusCode

from tamtree_engine.activities.boundary import run_error_boundary
from tamtree_engine.models import StrandedRunSweepInput, StrandedRunSweepResult
from tamtree_engine.runtime import RuntimeContext

logger = logging.getLogger("tamtree.stranded_runs")

#: What the run's banner says. The person can simply run it again.
NEVER_STARTED = {
    "code": "start_failed",
    "message": (
        "This run was accepted but never started, because the workflow engine could not be"
        " reached. Nothing ran. Start it again."
    ),
}


async def _workflow_exists(client: Client, workflow_id: str) -> bool:
    try:
        await client.get_workflow_handle(workflow_id).describe()
    except RPCError as error:
        if error.status != RPCStatusCode.NOT_FOUND:
            raise
        return False
    return True


class StrandedRunActivities:
    """`runs_client` reaches the runs namespace, where run workflows live; the
    sweep itself runs in `tamtree-system`."""

    def __init__(
        self, ctx: RuntimeContext, *, runs_client: Callable[[], Awaitable[Client]]
    ) -> None:
        self._ctx = ctx
        self._runs_client = runs_client
        self._client: Client | None = None

    async def _runs(self) -> Client:
        if self._client is None:
            self._client = await self._runs_client()
        return self._client

    @activity.defn
    @run_error_boundary
    async def sweep_stranded_runs(self, inp: StrandedRunSweepInput) -> StrandedRunSweepResult:
        scanner, runs = self._ctx.stranded_runs, self._ctx.runs
        if scanner is None or runs is None:
            return StrandedRunSweepResult()
        stranded = await scanner.stranded_runs(older_than_s=inp.stranded_after_s, limit=inp.limit)
        if not stranded:
            return StrandedRunSweepResult()
        client = await self._runs()
        failed = started = 0
        for run in stranded:
            activity.heartbeat()
            if await _workflow_exists(client, f"run-{run.run_id}"):
                started += 1
                continue
            # `transition_run` re-reads the row under FOR UPDATE and ignores a
            # transition that is no longer valid, so a run that started (or
            # ended) since the scan is left as it is.
            await runs.transition_run(run.workspace_id, run.run_id, "failed", error=NEVER_STARTED)
            failed += 1
        if failed:
            logger.warning("failed %d queued runs whose workflow never started", failed)
        return StrandedRunSweepResult(failed=failed, started=started)
