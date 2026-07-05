"""P1.6 acceptance (persistence): status transition tests reject illegal
jumps at the row; step writes are idempotent per (run_id, node_id); the
store operates as the non-owner `tamtree_engine` role under FORCE RLS."""

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import IllegalRunTransition, StepRecord
from tamtree_server.db import create_engine
from tamtree_server.runstore import PostgresRunStore
from testcontainers.postgres import PostgresContainer

ENGINE_ROLE_PASSWORD = "engine-test-password"  # test-container-only


@pytest.fixture(scope="session")
def engine_url(pg_container: PostgresContainer, migrated_db: str) -> str:
    """Login URL for the non-owner, NOBYPASSRLS tamtree_engine role (§10.1)."""

    async def enable_login() -> None:
        engine = create_engine(migrated_db)
        async with engine.begin() as conn:
            await conn.execute(
                text(f"ALTER ROLE tamtree_engine WITH LOGIN PASSWORD '{ENGINE_ROLE_PASSWORD}'")
            )
        await engine.dispose()

    asyncio.run(enable_login())
    host = pg_container.get_container_host_ip()
    port = pg_container.get_exposed_port(5432)
    return f"postgresql+asyncpg://tamtree_engine:{ENGINE_ROLE_PASSWORD}@{host}:{port}/test"


@pytest.fixture
async def engine_role_engine(engine_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(engine_url)
    yield engine
    await engine.dispose()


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
