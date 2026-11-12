"""SEC-C1 / §10.1: the grants matrix for `tamtree_app`, the role the API
actually connects as.

The API process builds exactly one engine, on `runtime_database_url()` — so
every request-path write is a `tamtree_app` write. §10.1's ownership map was
written as if only workers wrote `runs`/`conversations`/`flow_versions`/
`triggers`, which left admission (start a run, open a chat thread, publish a
flow) ungranted; migration 0053 closes that. These tests run the real statements
under the real role so the gap cannot silently reopen — the rest of the suite
connects as the schema owner, where a missing grant is invisible.

The negatives matter as much as the positives: admission is not a licence to
write execution state. The app role must still be denied a run's lifecycle
`status`, a published version's `definition`, and any row's `workspace_id`.
"""

import json
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db import create_session_factory, workspace_session

# (table, verb) the request path performs table-wide.
TABLE_GRANTS = (
    ("conversations", "INSERT"),
    ("conversations", "DELETE"),
    ("runs", "INSERT"),
    ("runs", "DELETE"),
    ("flows", "INSERT"),
    ("flows", "DELETE"),
    ("flow_versions", "INSERT"),
    ("triggers", "INSERT"),
    ("triggers", "DELETE"),
    ("trigger_state", "INSERT"),
    ("webhooks", "INSERT"),
    ("webhooks", "DELETE"),
    ("change_proposals", "INSERT"),
    ("code_package_sets", "INSERT"),
    ("promotion_gates", "SELECT"),
    ("promotion_gates", "INSERT"),
    ("promotion_gates", "UPDATE"),
    ("promotion_gates", "DELETE"),
    # Chat run grouping B1: routing records every message it is sent.
    ("conversation_messages", "SELECT"),
    ("conversation_messages", "INSERT"),
)

# (table, column) the request path assigns on UPDATE. Column-scoped on purpose:
# a verb-wide grant here would hand the API authority §10.1 denies it.
COLUMN_UPDATE_GRANTS = (
    ("conversations", "current_workflow_id"),
    ("conversations", "last_active_at"),
    ("conversations", "updated_at"),
    ("conversations", "end_user_id"),
    # Chat run grouping B1: a message's `seq`, taken under the row lock, and
    # its outcome, set when routing queues or cancels it.
    ("conversations", "next_message_seq"),
    ("conversation_messages", "disposition"),
    ("conversation_messages", "run_id"),
    ("conversation_messages", "status"),
    ("conversation_messages", "status_reason"),
    # Engine API B1: the end-user merge re-points it, as for conversations.
    ("runs", "end_user_id"),
    ("flows", "name"),
    ("flows", "folder_id"),
    ("flows", "is_active"),
    ("flows", "active_version_id"),
    ("flows", "updated_at"),
    ("flows", "draft_definition"),
    ("triggers", "temporal_schedule_id"),
    ("change_proposals", "status"),
    ("change_proposals", "applied_at"),
    ("code_package_sets", "status"),
    ("code_package_sets", "error"),
)

# What admission must never reach: execution state and tenancy.
DENIED_COLUMN_UPDATES = (
    ("runs", "status"),
    ("runs", "workspace_id"),
    # Engine API B1: what the caller said when it started the run; set once.
    ("runs", "metadata"),
    ("run_steps", "status"),
    ("flow_versions", "definition"),
    ("flow_versions", "status"),
    ("conversations", "workspace_id"),
    ("flows", "workspace_id"),
    # What the person sent, and where it sits in the conversation, are fixed.
    ("conversation_messages", "payload"),
    ("conversation_messages", "seq"),
    ("conversation_messages", "workspace_id"),
)


async def _seed_workspace(admin_engine: AsyncEngine) -> str:
    ws_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ws_id, "slug": f"ws-{ws_id[:8]}"},
        )
    return ws_id


@pytest.mark.parametrize(("table", "verb"), TABLE_GRANTS)
async def test_app_role_holds_request_path_table_grant(
    app_engine: AsyncEngine, table: str, verb: str
) -> None:
    async with app_engine.connect() as conn:
        held = (
            await conn.execute(
                text("SELECT has_table_privilege('tamtree_app', :t, :v)"),
                {"t": table, "v": verb},
            )
        ).scalar_one()
    assert held, f"tamtree_app needs {verb} on {table}"


@pytest.mark.parametrize(("table", "column"), COLUMN_UPDATE_GRANTS)
async def test_app_role_holds_request_path_column_grant(
    app_engine: AsyncEngine, table: str, column: str
) -> None:
    async with app_engine.connect() as conn:
        held = (
            await conn.execute(
                text("SELECT has_column_privilege('tamtree_app', :t, :c, 'UPDATE')"),
                {"t": table, "c": column},
            )
        ).scalar_one()
    assert held, f"tamtree_app needs UPDATE ({column}) on {table}"


@pytest.mark.parametrize(("table", "column"), DENIED_COLUMN_UPDATES)
async def test_app_role_is_denied_execution_state_columns(
    app_engine: AsyncEngine, table: str, column: str
) -> None:
    async with app_engine.connect() as conn:
        held = (
            await conn.execute(
                text("SELECT has_column_privilege('tamtree_app', :t, :c, 'UPDATE')"),
                {"t": table, "c": column},
            )
        ).scalar_one()
    assert not held, f"tamtree_app must not hold UPDATE ({column}) on {table}"


async def test_app_role_opens_a_chat_thread_and_admits_its_run(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    """The exact statements behind `POST /api/conversations` and the chat
    message that starts a crew run — the pair that failed with
    InsufficientPrivilegeError before 0053."""
    ws_id = await _seed_workspace(admin_engine)
    factory = create_session_factory(app_engine)
    flow_id, conversation_id, run_id = (str(uuid.uuid4()) for _ in range(3))

    async with workspace_session(factory, ws_id) as session:
        await session.execute(
            text(
                "INSERT INTO flows (id, workspace_id, name, flow_type)"
                " VALUES (:id, :ws, 'chat-flow', 'crew')"
            ),
            {"id": flow_id, "ws": ws_id},
        )
        await session.execute(
            text(
                "INSERT INTO conversations (id, workspace_id, flow_id, preview_untrusted)"
                " VALUES (:id, :ws, :flow, false)"
            ),
            {"id": conversation_id, "ws": ws_id, "flow": flow_id},
        )
        await session.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status,"
                " trigger_type, conversation_id)"
                " VALUES (:id, :ws, :flow, 1, 'queued', 'chat', :conversation)"
            ),
            {"id": run_id, "ws": ws_id, "flow": flow_id, "conversation": conversation_id},
        )
        await session.execute(
            text(
                "UPDATE conversations SET current_workflow_id = :wf,"
                " last_active_at = now(), updated_at = now() WHERE id = :id"
            ),
            {"wf": f"conv-{conversation_id}-{run_id}", "id": conversation_id},
        )

    async with workspace_session(factory, ws_id) as session:
        pointer = (
            await session.execute(
                text("SELECT current_workflow_id FROM conversations WHERE id = :id"),
                {"id": conversation_id},
            )
        ).scalar_one()
    assert pointer == f"conv-{conversation_id}-{run_id}"


async def test_app_role_publishes_a_flow_and_registers_its_triggers(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    """Publish is API-side: stage the immutable version, move the flow's active
    pointer, then register the trigger/webhook rows — and deregister on delete."""
    ws_id = await _seed_workspace(admin_engine)
    factory = create_session_factory(app_engine)
    flow_id, version_id, trigger_id = (str(uuid.uuid4()) for _ in range(3))
    definition = json.dumps({"nodes": [], "connections": []})

    async with workspace_session(factory, ws_id) as session:
        await session.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, 'publish-me')"),
            {"id": flow_id, "ws": ws_id},
        )
        await session.execute(
            text(
                "INSERT INTO flow_versions"
                " (id, workspace_id, flow_id, version, definition, status)"
                " VALUES (:id, :ws, :flow, 1, CAST(:definition AS jsonb), 'published')"
            ),
            {"id": version_id, "ws": ws_id, "flow": flow_id, "definition": definition},
        )
        await session.execute(
            text(
                "UPDATE flows SET active_version_id = :version, name = 'published-flow',"
                " is_active = true, updated_at = now() WHERE id = :id"
            ),
            {"version": version_id, "id": flow_id},
        )
        await session.execute(
            text(
                "INSERT INTO triggers (id, workspace_id, flow_id, type, config)"
                " VALUES (:id, :ws, :flow, 'webhook', '{}'::jsonb)"
            ),
            {"id": trigger_id, "ws": ws_id, "flow": flow_id},
        )
        await session.execute(
            text("INSERT INTO trigger_state (trigger_id, workspace_id) VALUES (:tid, :ws)"),
            {"tid": trigger_id, "ws": ws_id},
        )
        await session.execute(
            text(
                "INSERT INTO webhooks (id, workspace_id, flow_id, path)"
                " VALUES (:id, :ws, :flow, :path)"
            ),
            {"id": str(uuid.uuid4()), "ws": ws_id, "flow": flow_id, "path": f"hook-{flow_id[:8]}"},
        )
        await session.execute(
            text("UPDATE triggers SET temporal_schedule_id = :sid WHERE id = :id"),
            {"sid": f"tamtree-trigger-{trigger_id}", "id": trigger_id},
        )

    # Deleting the flow deregisters both, then drops the flow itself.
    async with workspace_session(factory, ws_id) as session:
        await session.execute(
            text("DELETE FROM triggers WHERE flow_id = :flow AND workspace_id = :ws"),
            {"flow": flow_id, "ws": ws_id},
        )
        await session.execute(
            text("DELETE FROM webhooks WHERE flow_id = :flow AND workspace_id = :ws"),
            {"flow": flow_id, "ws": ws_id},
        )
        await session.execute(
            text("UPDATE flows SET active_version_id = NULL WHERE id = :id"), {"id": flow_id}
        )
        await session.execute(text("DELETE FROM flows WHERE id = :id"), {"id": flow_id})

    async with workspace_session(factory, ws_id) as session:
        remaining = (
            await session.execute(
                text("SELECT count(*) FROM flows WHERE id = :id"), {"id": flow_id}
            )
        ).scalar_one()
    assert remaining == 0


async def test_app_role_attaches_reads_and_detaches_a_promotion_gate(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    """The `promotion_gates` statements behind the studio gate endpoints and
    publish's gate lookup — `upsert_gate` (`PUT .../gates/{suite_id}`, an
    `INSERT ... ON CONFLICT DO UPDATE`), `gate_suites` (publish's join read),
    and `remove_gate` (`DELETE`). 0027 granted this table to `tamtree_engine`/
    `tamtree_ai` only; `tamtree_app` — the role the API actually connects as —
    had no grant at all, so every one of these 500'd (fixed by 0058)."""
    ws_id = await _seed_workspace(admin_engine)
    factory = create_session_factory(app_engine)
    flow_id, suite_id, case_id = (str(uuid.uuid4()) for _ in range(3))

    async with workspace_session(factory, ws_id) as session:
        await session.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, 'gated-flow')"),
            {"id": flow_id, "ws": ws_id},
        )
        await session.execute(
            text("INSERT INTO eval_suites (id, workspace_id, name) VALUES (:id, :ws, 'suite-a')"),
            {"id": suite_id, "ws": ws_id},
        )
        await session.execute(
            text("INSERT INTO eval_cases (id, workspace_id, suite_id) VALUES (:id, :ws, :suite)"),
            {"id": case_id, "ws": ws_id, "suite": suite_id},
        )
        # upsert_gate: INSERT ... ON CONFLICT DO UPDATE (needs SELECT to
        # detect the conflict, not just INSERT/UPDATE — the 0057 precedent).
        await session.execute(
            text(
                "INSERT INTO promotion_gates (workspace_id, flow_id, suite_id, threshold)"
                " VALUES (:ws, :flow, :suite, 0.8)"
                " ON CONFLICT (flow_id, suite_id) DO UPDATE SET threshold = EXCLUDED.threshold"
            ),
            {"ws": ws_id, "flow": flow_id, "suite": suite_id},
        )
        await session.execute(
            text(
                "INSERT INTO promotion_gates (workspace_id, flow_id, suite_id, threshold)"
                " VALUES (:ws, :flow, :suite, 0.95)"
                " ON CONFLICT (flow_id, suite_id) DO UPDATE SET threshold = EXCLUDED.threshold"
            ),
            {"ws": ws_id, "flow": flow_id, "suite": suite_id},
        )

    async with workspace_session(factory, ws_id) as session:
        # gate_suites: publish's gate lookup, joined against eval_suites/eval_cases.
        threshold = (
            await session.execute(
                text(
                    "SELECT g.threshold FROM promotion_gates g"
                    " JOIN eval_suites s ON s.id = g.suite_id"
                    " WHERE g.flow_id = :flow"
                    " AND EXISTS (SELECT 1 FROM eval_cases c WHERE c.suite_id = s.id)"
                ),
                {"flow": flow_id},
            )
        ).scalar_one()
    assert float(threshold) == 0.95

    async with workspace_session(factory, ws_id) as session:
        # remove_gate
        await session.execute(
            text("DELETE FROM promotion_gates WHERE flow_id = :flow AND suite_id = :suite"),
            {"flow": flow_id, "suite": suite_id},
        )

    async with workspace_session(factory, ws_id) as session:
        remaining = (
            await session.execute(
                text("SELECT count(*) FROM promotion_gates WHERE flow_id = :flow"),
                {"flow": flow_id},
            )
        ).scalar_one()
    assert remaining == 0


async def test_app_role_cannot_drive_a_run_through_its_lifecycle(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    """Admission ends at `queued`: moving a run forward is the engine's, and the
    grant layer — not a code review — is what enforces it."""
    ws_id = await _seed_workspace(admin_engine)
    factory = create_session_factory(app_engine)
    flow_id, run_id = str(uuid.uuid4()), str(uuid.uuid4())

    async with workspace_session(factory, ws_id) as session:
        await session.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, 'lifecycle')"),
            {"id": flow_id, "ws": ws_id},
        )
        await session.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, trigger_type)"
                " VALUES (:id, :ws, :flow, 'api')"
            ),
            {"id": run_id, "ws": ws_id, "flow": flow_id},
        )

    with pytest.raises(ProgrammingError, match="permission denied"):
        async with workspace_session(factory, ws_id) as session:
            await session.execute(
                text("UPDATE runs SET status = 'succeeded' WHERE id = :id"), {"id": run_id}
            )

    with pytest.raises(ProgrammingError, match="permission denied"):
        async with workspace_session(factory, ws_id) as session:
            await session.execute(
                text(
                    "INSERT INTO run_steps (run_id, workspace_id, step_index, node_type, status)"
                    " VALUES (:run, :ws, 0, 'set', 'succeeded')"
                ),
                {"run": run_id, "ws": ws_id},
            )


async def test_app_role_admits_a_correlated_run_that_other_tenants_cannot_see(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    """Engine API B1: `metadata` and `end_user_id` are written at admission by
    the app role, and RLS still hides the correlated run from another tenant —
    even one probing for it by the same metadata."""
    ws_id, other_ws = await _seed_workspace(admin_engine), await _seed_workspace(admin_engine)
    factory = create_session_factory(app_engine)
    flow_id, end_user_id, run_id = (str(uuid.uuid4()) for _ in range(3))

    async with workspace_session(factory, ws_id) as session:
        await session.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, 'correlated')"),
            {"id": flow_id, "ws": ws_id},
        )
        await session.execute(
            text("INSERT INTO end_users (id, workspace_id) VALUES (:id, :ws)"),
            {"id": end_user_id, "ws": ws_id},
        )
        await session.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, trigger_type, metadata, end_user_id)"
                " VALUES (:id, :ws, :flow, 'api', CAST(:metadata AS jsonb), :eu)"
            ),
            {
                "id": run_id,
                "ws": ws_id,
                "flow": flow_id,
                "metadata": json.dumps({"customer_id": "c_42"}),
                "eu": end_user_id,
            },
        )

    probe = text("SELECT metadata, end_user_id FROM runs WHERE metadata @> CAST(:match AS jsonb)")
    match = {"match": json.dumps({"customer_id": "c_42"})}
    async with workspace_session(factory, ws_id) as session:
        row = (await session.execute(probe, match)).one()
    assert row.metadata == {"customer_id": "c_42"}
    assert str(row.end_user_id) == end_user_id

    async with workspace_session(factory, other_ws) as session:
        assert (await session.execute(probe, match)).first() is None

    with pytest.raises(ProgrammingError, match="permission denied"):
        async with workspace_session(factory, ws_id) as session:
            await session.execute(
                text("UPDATE runs SET metadata = '{}'::jsonb WHERE id = :id"), {"id": run_id}
            )
