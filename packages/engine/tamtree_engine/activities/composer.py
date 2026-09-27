"""§20.3 composer activities: `run_composer_turn` and `fail_composer_turn`.

The agent itself runs behind the `ComposerRunner` seam (§20.2 rule 3 keeps
langchain inside `packages/ai`), so this module owns only what is
Temporal-shaped: dict-in/dict-out marshalling, heartbeating, and the terminal
event that guarantees the panel's SSE stream closes even when the runner dies
before it can emit anything itself.
"""

from datetime import UTC, datetime

from tamtree_kernel.events import RunFailedEvent
from temporalio import activity

from tamtree_engine.activities.boundary import (
    run_error_boundary,
    worker_misconfigured,
)
from tamtree_engine.models import ComposerTurnFail, ComposerTurnInput, ComposerTurnResult
from tamtree_engine.runtime import RuntimeContext
from tamtree_engine.stores import ComposerRunner

__all__ = ["ComposerActivities"]


class ComposerActivities:
    """Class-based activities receiving the boot-time RuntimeContext (§6.5)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx

    def _runner(self) -> ComposerRunner:
        if self._ctx.composer is None:
            raise worker_misconfigured("a composer runner")
        return self._ctx.composer

    @activity.defn
    @run_error_boundary
    async def run_composer_turn(self, inp: ComposerTurnInput) -> ComposerTurnResult:
        """One composer turn (§20.3). The runner reads the turn's input document
        from the object store, streams `flow_edit`s as it edits, and closes with
        `composer_done` + `run_complete`; what comes back here is counters only.

        Not retried (see `ComposerWorkflow`) — there is no checkpoint, so a
        second attempt would re-spend tokens to redo work the user already saw."""
        result = await self._runner().run_turn(
            inp.model_dump(mode="json"), heartbeat=activity.heartbeat
        )
        return ComposerTurnResult.model_validate(result)

    @activity.defn
    @run_error_boundary
    async def fail_composer_turn(self, inp: ComposerTurnFail) -> None:
        """Terminate the turn's stream after a crash the runner could not report
        itself — no input document, no resolvable model profile, a worker lost
        mid-turn. Mirrors `finalize_run`'s failure branch: publish `run_failed`,
        then start the post-terminal TTL, so a panel tailing the stream always
        sees an end instead of hanging on an open connection.

        Idempotent enough for at-least-once delivery: a duplicate only appends a
        second terminal event to a stream the client has already stopped reading."""
        if self._ctx.events is None:
            return
        await self._ctx.events.publish(
            RunFailedEvent(
                run_id=inp.turn_id,
                seq=0,
                ts=datetime.now(UTC),
                error_code="composer_failed",
                message=inp.message,
            ),
            workspace_id=inp.workspace_id,
        )
        await self._ctx.events.close_run(inp.turn_id)
