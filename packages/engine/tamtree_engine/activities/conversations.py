"""Chat midturn message B4 (design `02-message-queue-design.md` §5): the
conversation-queue recovery sweep, run in `tamtree-system`.

A turn starts the next queued one itself, at its ending (B3). That advance can
be missed — the workflow was terminated, the advance ran out of retries, or the
worker died between the start and the commit — and then a message waits behind
a turn that will never come back. The sweep is the safety net, not the normal
path: a nonzero `recovered` is worth a look.
"""

import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from tamtree_kernel.events import MessageStatusEvent
from temporalio import activity
from temporalio.client import Client, WorkflowExecutionStatus
from temporalio.service import RPCError, RPCStatusCode

from tamtree_engine.activities.boundary import run_error_boundary
from tamtree_engine.models import ConversationQueueSweepInput, ConversationQueueSweepResult
from tamtree_engine.runtime import RuntimeContext

logger = logging.getLogger("tamtree.conversation_queue")


async def _still_running(client: Client, workflow_id: str) -> bool:
    try:
        description = await client.get_workflow_handle(workflow_id).describe()
    except RPCError as error:
        if error.status != RPCStatusCode.NOT_FOUND:
            raise
        return False
    return description.status == WorkflowExecutionStatus.RUNNING


class ConversationQueueActivities:
    """`runs_client` reaches the runs namespace, where conversation turns
    live; the sweep itself runs in `tamtree-system`."""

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
    async def sweep_conversation_queues(
        self, inp: ConversationQueueSweepInput
    ) -> ConversationQueueSweepResult:
        sweeper = self._ctx.conversation_queue
        if sweeper is None:
            return ConversationQueueSweepResult()
        gone = await sweeper.expire_waiting(older_than_s=inp.ttl_s, limit=inp.limit)
        if self._ctx.events is not None:
            for message in gone:
                # B5: a client still showing it as **Queued** can say so.
                await self._ctx.events.publish(
                    MessageStatusEvent(
                        run_id=message.run_id,
                        seq=0,
                        ts=datetime.now(UTC),
                        message_id=message.message_id,
                        status="expired",
                    ),
                    workspace_id=message.workspace_id,
                )
        expired = len(gone)
        stranded = await sweeper.stranded(older_than_s=inp.stranded_after_s, limit=inp.limit)
        if not stranded:
            return ConversationQueueSweepResult(expired=expired)
        client = await self._runs()
        recovered = still_running = 0
        for conversation in stranded:
            activity.heartbeat()
            if conversation.pointer is not None and await _still_running(
                client, conversation.pointer
            ):
                # A long turn with a message behind it: its own ending moves on.
                still_running += 1
                continue
            if await sweeper.recover(conversation, temporal=client) is not None:
                recovered += 1
        if recovered:
            logger.warning("started %d queued chat turns whose advance was missed", recovered)
        return ConversationQueueSweepResult(
            expired=expired, recovered=recovered, still_running=still_running
        )
