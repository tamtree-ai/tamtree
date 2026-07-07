"""P1.6 acceptance (persistence): status transition tests reject illegal
jumps at the row; step writes are idempotent per (run_id, node_id); the
store operates as the non-owner `tamtree_engine` role under FORCE RLS."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import IllegalRunTransition, StepRecord
from tamtree_server.runstore import PostgresRunStore


@pytest.fixture
def store(engine_role_engine: AsyncEngine) -> PostgresRunStore:
    return PostgresRunStore(engine_role_engine)


@pytest.fixture
async def seeded_run(admin_engine: AsyncEngine) -> tuple[str, str]:
    """(workspace_id, run_id) — a queued run with its workspace/flow, seeded
    as superuser (the API creates queued runs at P1.8; the worker never does)."""
    ws_id, flow_id, run_id = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ws_id, "slug": f"ws-{ws_id[:8]}"},
        )
        await conn.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, 'test flow')"),
            {"id": flow_id, "ws": ws_id},
        )
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, status, trigger_type)"
                " VALUES (:id, :ws, :flow, 'queued', 'api')"
            ),
            {"id": run_id, "ws": ws_id, "flow": flow_id},
        )
    return ws_id, run_id


async def _run_row(admin_engine: AsyncEngine, run_id: str) -> dict[str, object]:
    async with admin_engine.connect() as conn:
        row = (
            (await conn.execute(text("SELECT * FROM runs WHERE id = :id"), {"id": run_id}))
            .mappings()
            .one()
        )
    return dict(row)


async def test_legal_lifecycle_updates_timestamps(
    store: PostgresRunStore, seeded_run: tuple[str, str], admin_engine: AsyncEngine
) -> None:
    ws_id, run_id = seeded_run
    await store.transition_run(ws_id, run_id, "running")
    row = await _run_row(admin_engine, run_id)
    assert row["status"] == "running"
    assert row["started_at"] is not None
    assert row["completed_at"] is None

    await store.transition_run(ws_id, run_id, "awaiting_human")
    await store.transition_run(ws_id, run_id, "running")
    await store.transition_run(ws_id, run_id, "failed", error={"message": "boom", "node_id": "n1"})
    row = await _run_row(admin_engine, run_id)
    assert row["status"] == "failed"
    assert row["completed_at"] is not None
    assert row["error"] == {"message": "boom", "node_id": "n1"}


async def test_illegal_jump_rejected_at_the_row(
    store: PostgresRunStore, seeded_run: tuple[str, str], admin_engine: AsyncEngine
) -> None:
    ws_id, run_id = seeded_run
    with pytest.raises(IllegalRunTransition):
        await store.transition_run(ws_id, run_id, "succeeded")  # queued -> succeeded
    await store.transition_run(ws_id, run_id, "running")
    await store.transition_run(ws_id, run_id, "succeeded")
    with pytest.raises(IllegalRunTransition):
        await store.transition_run(ws_id, run_id, "running")  # terminal is final
    assert (await _run_row(admin_engine, run_id))["status"] == "succeeded"


async def test_retry_transition_is_idempotent_noop(
    store: PostgresRunStore, seeded_run: tuple[str, str], admin_engine: AsyncEngine
) -> None:
    ws_id, run_id = seeded_run
    await store.transition_run(ws_id, run_id, "running")
    await store.transition_run(ws_id, run_id, "running")  # at-least-once retry
    assert (await _run_row(admin_engine, run_id))["status"] == "running"


async def test_step_writes_upsert_on_run_and_node(
    store: PostgresRunStore, seeded_run: tuple[str, str], admin_engine: AsyncEngine
) -> None:
    ws_id, run_id = seeded_run
    record = StepRecord(
        run_id=run_id,
        workspace_id=ws_id,
        node_id="emit",
        node_type="test.emit",
        step_index=0,
        status="running",
    )
    await store.record_step(record)
    await store.record_step(
        record.model_copy(update={"status": "succeeded", "output_ref": "ref-1", "duration_ms": 12})
    )
    async with admin_engine.connect() as conn:
        rows = (
            await conn.execute(
                text("SELECT status, output_ref, duration_ms FROM run_steps WHERE run_id = :r"),
                {"r": run_id},
            )
        ).all()
    assert [tuple(row) for row in rows] == [("succeeded", "ref-1", 12)]


async def test_wrong_workspace_context_sees_no_run(
    store: PostgresRunStore, seeded_run: tuple[str, str]
) -> None:
    _, run_id = seeded_run
    with pytest.raises(LookupError):  # RLS: other-workspace context -> 0 rows
        await store.transition_run(str(uuid.uuid4()), run_id, "running")


async def test_clear_conversation_is_compare_and_swap(
    store: PostgresRunStore, seeded_run: tuple[str, str], admin_engine: AsyncEngine
) -> None:
    """§6.9 finalize_conversation: only the workflow the pointer still
    names may NULL it — a successor's pointer survives a late finalize."""
    ws_id, _ = seeded_run
    conversation_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        flow = (
            await conn.execute(
                text("SELECT flow_id FROM runs WHERE workspace_id = :ws"), {"ws": ws_id}
            )
        ).first()
        assert flow is not None
        await conn.execute(
            text(
                "INSERT INTO conversations (id, workspace_id, flow_id, current_workflow_id)"
                " VALUES (:id, :ws, :flow, 'conv-x-old')"
            ),
            {"id": conversation_id, "ws": ws_id, "flow": str(flow.flow_id)},
        )

    # A finalize from a workflow the pointer no longer names: no-op.
    await store.clear_conversation(ws_id, conversation_id, workflow_id="conv-x-stale")
    async with admin_engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT current_workflow_id FROM conversations WHERE id = :id"),
                {"id": conversation_id},
            )
        ).first()
    assert row is not None and row.current_workflow_id == "conv-x-old"

    # The named workflow clears it; a retry is an idempotent no-op.
    await store.clear_conversation(ws_id, conversation_id, workflow_id="conv-x-old")
    await store.clear_conversation(ws_id, conversation_id, workflow_id="conv-x-old")
    async with admin_engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT current_workflow_id FROM conversations WHERE id = :id"),
                {"id": conversation_id},
            )
        ).first()
    assert row is not None and row.current_workflow_id is None
