"""P7.6 tamtree-system Temporal Schedules, ensured idempotently at API boot.

The `OnlineEvalWorkflow` sampling tick runs on a fixed interval Schedule in
the tamtree-system namespace (overlap policy SKIP — a slow tick is never
doubled; the workflow's lookback covers the gap). The API lifespan calls
`ensure_online_eval_schedule` best-effort right after connecting the system
client: creating a Schedule is the one-time registration the §10.4
partition workflow will eventually share, and the API process is the single
place that already owns system-namespace bootstrap (KB ingest dispatch,
promotion dispatch)."""

import contextlib
from datetime import timedelta

from tamtree_engine import TQ_DEFAULT, OnlineEvalTickInput
from tamtree_engine.workflows import OnlineEvalWorkflow
from temporalio.client import (
    Client,
    Schedule,
    ScheduleActionStartWorkflow,
    ScheduleAlreadyRunningError,
    ScheduleIntervalSpec,
    ScheduleOverlapPolicy,
    SchedulePolicy,
    ScheduleSpec,
)

__all__ = ["ONLINE_EVAL_SCHEDULE_ID", "ensure_online_eval_schedule"]

ONLINE_EVAL_SCHEDULE_ID = "tamtree-online-eval"

_TICK_MINUTES = 60
# Lookback doubles the interval so a skipped tick leaves no unsampled gap;
# the sampler's anti-join keeps the overlap idempotent.
_LOOKBACK_HOURS = 2.0


async def ensure_online_eval_schedule(client: Client) -> None:
    """Create the hourly online-eval Schedule if it does not exist yet
    (already-registered means an earlier boot won the one-time setup)."""
    with contextlib.suppress(ScheduleAlreadyRunningError):
        await client.create_schedule(
            ONLINE_EVAL_SCHEDULE_ID,
            Schedule(
                action=ScheduleActionStartWorkflow(
                    OnlineEvalWorkflow.run,
                    OnlineEvalTickInput(lookback_hours=_LOOKBACK_HOURS),
                    id="online-eval-tick",
                    task_queue=TQ_DEFAULT,
                ),
                spec=ScheduleSpec(
                    intervals=[ScheduleIntervalSpec(every=timedelta(minutes=_TICK_MINUTES))]
                ),
                policy=SchedulePolicy(overlap=ScheduleOverlapPolicy.SKIP),
            ),
        )
