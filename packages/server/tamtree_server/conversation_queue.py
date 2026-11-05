"""The conversation message queue (chat midturn message, planning
`2026-11-04-chat-run-grouping`, design `02-message-queue-design.md`).

A chat turn is its own run. Before this, a message that arrived while a turn
was still running went to that turn's workflow as a signal it had no place to
put, and the caller got that turn's run id back. Now every message is a
`conversation_messages` row (migration 1793300000), and routing hands it to
exactly one of three places:

- **resumed**: a crew parked on a person accepts it as the `send_human_input`
  Update, and it answers the running turn;
- **started**: no workflow is live, so it starts a fresh turn;
- **queued**: the crew is busy, closing, or didn't answer in time, so it waits
  as `pending` behind a pre-created `queued` run, which `advance_conversation`
  starts when the turn in front of it ends.

Everything here runs inside the caller's transaction, under the `FOR UPDATE`
on the conversation row that routing already takes. That lock is the only
serialization, and it is per conversation.

Only the consumer marks a message `delivered` — the turn's start or resume
activity, in a compare-and-swap from `pending` — never routing. That is what
makes the ambiguous Update timeout safe (design §3).
"""

import contextlib
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_engine import CrewRunInput, CrewWorkflow, HumanMessage
from tamtree_engine.lifecycle import TERMINAL_STATUSES
from tamtree_kernel.ids import uuid7
from temporalio.client import Client
from temporalio.exceptions import WorkflowAlreadyStartedError

from tamtree_server.api_errors import ApiError

# Design §3, confirmed 2026-11-05: at most this many messages wait behind a
# conversation's running turn. The one cap bounds every per-conversation cost.
QUEUE_MAX = 5
# How long routing waits on a live crew's answer to the Update, holding the
# conversation's row lock. A timeout queues the message (design §3).
UPDATE_TIMEOUT = timedelta(seconds=2)

Disposition = Literal["started", "resumed", "queued"]


@dataclass(frozen=True)
class RoutedMessage:
    """What routing did with one message: the run that answers it, the
    message's own id, and which of the three paths it took."""

    run_id: str
    message_id: str
    disposition: Disposition


def crew_workflow_id(conversation_id: str, run_id: str) -> str:
    """The deterministic workflow id for a conversation's turn."""
    return f"conv-{conversation_id}-{run_id}"


async def find_routed(
    conn: AsyncConnection, conversation_id: str, client_message_id: str
) -> RoutedMessage | None:
    """A retried POST (same `client_message_id`) gets the first outcome back
    rather than a second turn."""
    row = (
        await conn.execute(
            text(
                "SELECT id, run_id, disposition FROM conversation_messages"
                " WHERE conversation_id = :c AND client_message_id = :k"
            ),
            {"c": conversation_id, "k": client_message_id},
        )
    ).first()
    if row is None:
        return None
    if row.run_id is None or row.disposition is None:
        # The run it answered has since been deleted (retention); there is
        # no outcome left to replay, and a second turn would be a duplicate.
        raise ApiError(409, "conflict", f"message {client_message_id} was already handled")
    return RoutedMessage(
        run_id=str(row.run_id), message_id=str(row.id), disposition=row.disposition
    )


async def count_queued(conn: AsyncConnection, conversation_id: str) -> int:
    """Messages waiting behind the conversation's turn: `pending` with a
    queued run. A started or resumed message is pending only until its turn
    consumes it, so it is not part of the queue."""
    return int(
        (
            await conn.execute(
                text(
                    "SELECT count(*) FROM conversation_messages"
                    " WHERE conversation_id = :c AND status = 'pending'"
                    " AND disposition = 'queued'"
                ),
                {"c": conversation_id},
            )
        ).scalar_one()
    )


async def insert_message(
    conn: AsyncConnection,
    *,
    workspace_id: str,
    conversation_id: str,
    message: HumanMessage,
    client_message_id: str | None,
) -> str:
    """Record the message as `pending`, at the conversation's next `seq`."""
    seq = (
        await conn.execute(
            text(
                "UPDATE conversations SET next_message_seq = next_message_seq + 1"
                " WHERE id = :id RETURNING next_message_seq - 1"
            ),
            {"id": conversation_id},
        )
    ).scalar_one()
    message_id = str(uuid7())
    await conn.execute(
        text(
            "INSERT INTO conversation_messages"
            " (id, workspace_id, conversation_id, seq, client_message_id, kind, payload)"
            " VALUES (:id, :ws, :c, :seq, :k, :kind, CAST(:payload AS jsonb))"
        ),
        {
            "id": message_id,
            "ws": workspace_id,
            "c": conversation_id,
            "seq": seq,
            "k": client_message_id,
            "kind": "decision" if message.decision is not None else "message",
            "payload": message.model_dump_json(),
        },
    )
    return message_id


async def settle(
    conn: AsyncConnection, message_id: str, *, disposition: Disposition, run_id: str
) -> RoutedMessage:
    """Record how routing handled the message and which run answers it."""
    await conn.execute(
        text("UPDATE conversation_messages SET disposition = :d, run_id = :r WHERE id = :id"),
        {"d": disposition, "r": run_id, "id": message_id},
    )
    return RoutedMessage(run_id=run_id, message_id=message_id, disposition=disposition)


async def start_crew_turn(
    temporal: Client,
    *,
    run_id: str,
    flow_id: str,
    flow_version: int,
    workspace_id: str,
    conversation_id: str,
    end_user_id: Any,
    preview_untrusted: bool,
    task_queue: str,
    message: HumanMessage,
    message_id: str,
) -> str:
    """Start the `CrewWorkflow` that answers `message` as run `run_id`, and
    return its workflow id. A retry finds it already started, which is fine:
    the id is deterministic."""
    workflow_id = crew_workflow_id(conversation_id, run_id)
    with contextlib.suppress(WorkflowAlreadyStartedError):
        await temporal.start_workflow(
            CrewWorkflow.run,
            CrewRunInput(
                run_id=run_id,
                flow_id=flow_id,
                flow_version=flow_version,
                workspace_id=workspace_id,
                conversation_id=conversation_id,
                # SEC-F3: an end-user identity (a real customer channel) or
                # the editor-preview marker makes the run untrusted-channel;
                # API-key traffic is trusted.
                untrusted_channel=end_user_id is not None or preview_untrusted,
                # P6.4: carry the end user so the crew recalls their memory
                # (block ⑤) and extraction runs at finalize.
                end_user_id=str(end_user_id) if end_user_id is not None else None,
                # §6.12 scenario 3: if the thread holds a pending interrupt
                # from a torn-down workflow, the fresh workflow resumes it
                # with this payload.
                resume_value=message.resume_payload(),
                input_message_id=message_id,
            ),
            id=workflow_id,
            task_queue=task_queue,
        )
    return workflow_id


async def advance_conversation(
    conn: AsyncConnection,
    temporal: Client,
    conversation_id: str,
    *,
    expected_workflow_id: str | None,
) -> str | None:
    """Start the conversation's oldest queued turn, or clear its pointer when
    nothing is waiting (design §4). Returns the run started, if any.

    A compare-and-swap on the pointer: if it no longer names
    `expected_workflow_id`, another advance or a message already moved it,
    and this does nothing. A queued message whose run was cancelled is retired
    on the way past.
    """
    conversation = (
        await conn.execute(
            text(
                "SELECT current_workflow_id, end_user_id, preview_untrusted"
                " FROM conversations WHERE id = :id FOR UPDATE"
            ),
            {"id": conversation_id},
        )
    ).first()
    if conversation is None or conversation.current_workflow_id != expected_workflow_id:
        return None
    while True:
        queued = (
            await conn.execute(
                text(
                    "SELECT m.id, m.payload, r.id AS run_id, r.status, r.workspace_id,"
                    " r.flow_id, r.flow_version, f.task_queue"
                    " FROM conversation_messages m"
                    " LEFT JOIN runs r ON r.id = m.run_id"
                    " LEFT JOIN flows f ON f.id = r.flow_id"
                    " WHERE m.conversation_id = :c AND m.status = 'pending'"
                    " AND m.disposition = 'queued'"
                    " ORDER BY m.seq LIMIT 1"
                ),
                {"c": conversation_id},
            )
        ).first()
        if queued is None:
            await conn.execute(
                text(
                    "UPDATE conversations SET current_workflow_id = NULL, updated_at = now()"
                    " WHERE id = :id"
                ),
                {"id": conversation_id},
            )
            return None
        if queued.run_id is None or queued.status in TERMINAL_STATUSES:
            # The person cancelled the queued turn before it could start. (A
            # run already `running` is this advance's own retry after the
            # start landed: start it again, which is a no-op.)
            await conn.execute(
                text(
                    "UPDATE conversation_messages"
                    " SET status = 'cancelled', status_reason = 'run_cancelled'"
                    " WHERE id = :id"
                ),
                {"id": queued.id},
            )
            continue
        run_id = str(queued.run_id)
        workflow_id = await start_crew_turn(
            temporal,
            run_id=run_id,
            flow_id=str(queued.flow_id),
            flow_version=int(queued.flow_version),
            workspace_id=str(queued.workspace_id),
            conversation_id=conversation_id,
            end_user_id=conversation.end_user_id,
            preview_untrusted=conversation.preview_untrusted,
            task_queue=str(queued.task_queue),
            message=HumanMessage.model_validate(queued.payload),
            message_id=str(queued.id),
        )
        await conn.execute(
            text(
                "UPDATE conversations SET current_workflow_id = :workflow_id,"
                " last_active_at = now(), updated_at = now() WHERE id = :id"
            ),
            {"workflow_id": workflow_id, "id": conversation_id},
        )
        return run_id
