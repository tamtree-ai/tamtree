"""Chat run grouping B1: `conversation_messages`, the durable inbox (migration
1793300000, design `02-message-queue-design.md` §1).

The app-role grants sit in `test_app_role_admission_grants.py` with the rest of
its matrix. These cover the worker's side, which marks a message delivered or
retires it, and the table's own guarantees: one row per client retry, one
`seq` per position, a conversation's messages gone with it, and no reading
across workspaces.
"""

import json
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_server.db import create_session_factory, workspace_session

ENGINE_COLUMN_UPDATES = ("disposition", "run_id", "status", "status_reason", "delivered_at")
ENGINE_DENIED_UPDATES = ("payload", "seq", "workspace_id")


async def _seed_chat(admin_engine: AsyncEngine) -> tuple[str, str, str]:
    """A workspace, a crew flow, and one conversation on it."""
    ws_id, flow_id, conversation_id = (str(uuid.uuid4()) for _ in range(3))
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ws_id, "slug": f"ws-{ws_id[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO flows (id, workspace_id, name, flow_type)"
                " VALUES (:id, :ws, 'chat-flow', 'crew')"
            ),
            {"id": flow_id, "ws": ws_id},
        )
        await conn.execute(
            text(
                "INSERT INTO conversations (id, workspace_id, flow_id, preview_untrusted)"
                " VALUES (:id, :ws, :flow, false)"
            ),
            {"id": conversation_id, "ws": ws_id, "flow": flow_id},
        )
    return ws_id, flow_id, conversation_id


async def _insert_message(
    conn: AsyncConnection, ws_id: str, conversation_id: str, seq: int, **columns: object
) -> str:
    message_id = str(uuid.uuid4())
    values = {
        "id": message_id,
        "ws": ws_id,
        "conversation": conversation_id,
        "seq": seq,
        "kind": "message",
        "payload": json.dumps({"content": f"message {seq}"}),
        "client_message_id": None,
        "run_id": None,
        **columns,
    }
    await conn.execute(
        text(
            "INSERT INTO conversation_messages"
            " (id, workspace_id, conversation_id, seq, kind, payload, client_message_id, run_id)"
            " VALUES (:id, :ws, :conversation, :seq, :kind, CAST(:payload AS jsonb),"
            " :client_message_id, :run_id)"
        ),
        values,
    )
    return message_id


@pytest.mark.parametrize("column", ENGINE_COLUMN_UPDATES)
async def test_engine_role_can_retire_a_message(
    engine_role_engine: AsyncEngine, column: str
) -> None:
    async with engine_role_engine.connect() as conn:
        held = (
            await conn.execute(
                text(
                    "SELECT has_column_privilege('tamtree_engine',"
                    " 'conversation_messages', :c, 'UPDATE')"
                ),
                {"c": column},
            )
        ).scalar_one()
    assert held, f"tamtree_engine needs UPDATE ({column}) on conversation_messages"


@pytest.mark.parametrize("column", ENGINE_DENIED_UPDATES)
async def test_engine_role_cannot_rewrite_what_was_sent(
    engine_role_engine: AsyncEngine, column: str
) -> None:
    async with engine_role_engine.connect() as conn:
        held = (
            await conn.execute(
                text(
                    "SELECT has_column_privilege('tamtree_engine',"
                    " 'conversation_messages', :c, 'UPDATE')"
                ),
                {"c": column},
            )
        ).scalar_one()
    assert not held, f"tamtree_engine must not hold UPDATE ({column}) on conversation_messages"


async def test_app_role_records_a_message_under_its_workspace(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    """The statements routing runs: take the next `seq` under the lock, insert
    the message, then queue it."""
    ws_id, _, conversation_id = await _seed_chat(admin_engine)
    factory = create_session_factory(app_engine)
    async with workspace_session(factory, ws_id) as session:
        seq = (
            await session.execute(
                text(
                    "UPDATE conversations SET next_message_seq = next_message_seq + 1"
                    " WHERE id = :id RETURNING next_message_seq - 1"
                ),
                {"id": conversation_id},
            )
        ).scalar_one()
        conn = await session.connection()
        message_id = await _insert_message(conn, ws_id, conversation_id, seq)
        await session.execute(
            text("UPDATE conversation_messages SET disposition = 'queued' WHERE id = :id"),
            {"id": message_id},
        )
    assert seq == 1
    async with workspace_session(factory, ws_id) as session:
        row = (
            await session.execute(
                text("SELECT status, disposition FROM conversation_messages WHERE id = :id"),
                {"id": message_id},
            )
        ).one()
    assert (row.status, row.disposition) == ("pending", "queued")


async def test_a_retried_client_message_id_is_one_row(admin_engine: AsyncEngine) -> None:
    ws_id, _, conversation_id = await _seed_chat(admin_engine)
    async with admin_engine.begin() as conn:
        await _insert_message(conn, ws_id, conversation_id, 1, client_message_id="c-1")
    with pytest.raises(IntegrityError):
        async with admin_engine.begin() as conn:
            await _insert_message(conn, ws_id, conversation_id, 2, client_message_id="c-1")


async def test_two_messages_cannot_share_a_seq(admin_engine: AsyncEngine) -> None:
    ws_id, _, conversation_id = await _seed_chat(admin_engine)
    async with admin_engine.begin() as conn:
        await _insert_message(conn, ws_id, conversation_id, 1)
    with pytest.raises(IntegrityError):
        async with admin_engine.begin() as conn:
            await _insert_message(conn, ws_id, conversation_id, 1)


async def test_a_message_is_inline_or_offloaded_never_both(admin_engine: AsyncEngine) -> None:
    ws_id, _, conversation_id = await _seed_chat(admin_engine)
    with pytest.raises(IntegrityError):
        async with admin_engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO conversation_messages"
                    " (id, workspace_id, conversation_id, seq, kind)"
                    " VALUES (:id, :ws, :c, 1, 'message')"
                ),
                {"id": str(uuid.uuid4()), "ws": ws_id, "c": conversation_id},
            )


async def test_erasing_a_conversation_takes_its_messages(admin_engine: AsyncEngine) -> None:
    """P6.8: erasure deletes the subject's conversations; their messages hold
    the subject's own words, so they go by cascade."""
    ws_id, _, conversation_id = await _seed_chat(admin_engine)
    async with admin_engine.begin() as conn:
        await _insert_message(conn, ws_id, conversation_id, 1)
        await conn.execute(
            text("DELETE FROM conversations WHERE id = :id"), {"id": conversation_id}
        )
        left = (
            await conn.execute(
                text("SELECT count(*) FROM conversation_messages WHERE conversation_id = :id"),
                {"id": conversation_id},
            )
        ).scalar_one()
    assert left == 0


async def test_deleting_a_run_keeps_the_message(admin_engine: AsyncEngine) -> None:
    """A run swept by retention leaves the message it answered, unlinked."""
    ws_id, flow_id, conversation_id = await _seed_chat(admin_engine)
    run_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status,"
                " trigger_type, conversation_id)"
                " VALUES (:id, :ws, :flow, 1, 'queued', 'chat', :c)"
            ),
            {"id": run_id, "ws": ws_id, "flow": flow_id, "c": conversation_id},
        )
        message_id = await _insert_message(conn, ws_id, conversation_id, 1, run_id=run_id)
        await conn.execute(text("DELETE FROM runs WHERE id = :id"), {"id": run_id})
        linked = (
            await conn.execute(
                text("SELECT run_id FROM conversation_messages WHERE id = :id"),
                {"id": message_id},
            )
        ).scalar_one()
    assert linked is None


async def test_another_workspace_cannot_read_a_message(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    ws_id, _, conversation_id = await _seed_chat(admin_engine)
    other_ws, _, _ = await _seed_chat(admin_engine)
    async with admin_engine.begin() as conn:
        await _insert_message(conn, ws_id, conversation_id, 1)
    factory = create_session_factory(app_engine)
    async with workspace_session(factory, other_ws) as session:
        seen = (
            await session.execute(
                text("SELECT count(*) FROM conversation_messages WHERE conversation_id = :c"),
                {"c": conversation_id},
            )
        ).scalar_one()
    assert seen == 0
