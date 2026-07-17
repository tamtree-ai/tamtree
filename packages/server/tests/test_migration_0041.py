"""P12.1 acceptance: migration 0041 — the `polling` trigger_kind and the
`trigger_state` table. The blanket §10.3 sweep in test_migration_0002 already
asserts `trigger_state` has workspace_id + FORCE RLS + the tenant_isolation
policy (it is auto-discovered); this module adds the §10.1 ownership-map
grants (engine SELECT/INSERT/UPDATE, app SELECT, neither DELETE) and a
cross-tenant leakage check that one workspace's engine session cannot read
another workspace's `trigger_state` row (I1).
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db import create_session_factory, workspace_session


async def _seed_workspace(admin_engine: AsyncEngine) -> str:
    ws_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ws_id, "slug": f"ws-{ws_id[:8]}"},
        )
    return ws_id


async def _seed_trigger_state(engine: AsyncEngine, ws_id: str) -> str:
    """Engine role writes flow → trigger → trigger_state under RLS; returns the
    trigger_id (the trigger_state PK)."""
    factory = create_session_factory(engine)
    flow_id, trigger_id = str(uuid.uuid4()), str(uuid.uuid4())
    async with workspace_session(factory, ws_id) as session:
        await session.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, 'poll-smoke')"),
            {"id": flow_id, "ws": ws_id},
        )
        await session.execute(
            text(
                "INSERT INTO triggers (id, workspace_id, flow_id, type)"
                " VALUES (:id, :ws, :flow, 'polling')"
            ),
            {"id": trigger_id, "ws": ws_id, "flow": flow_id},
        )
        await session.execute(
            text("INSERT INTO trigger_state (trigger_id, workspace_id) VALUES (:tid, :ws)"),
            {"tid": trigger_id, "ws": ws_id},
        )
    return trigger_id


async def test_engine_role_writes_and_updates_trigger_state(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The engine role holds SELECT/INSERT/UPDATE (poll activity + registration
    seed)."""
    ws_id = await _seed_workspace(admin_engine)
    trigger_id = await _seed_trigger_state(engine_role_engine, ws_id)

    factory = create_session_factory(engine_role_engine)
    async with workspace_session(factory, ws_id) as session:
        await session.execute(
            text(
                "UPDATE trigger_state SET last_status = 'ok', fired_count = fired_count + 1"
                " WHERE trigger_id = :tid"
            ),
            {"tid": trigger_id},
        )
    async with workspace_session(factory, ws_id) as session:
        row = (
            await session.execute(
                text("SELECT last_status, fired_count FROM trigger_state WHERE trigger_id = :tid"),
                {"tid": trigger_id},
            )
        ).first()
    assert row is not None
    assert row.last_status == "ok"
    assert row.fired_count == 1


async def test_trigger_state_is_workspace_isolated(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """I1 cross-tenant: an engine session in ws-B cannot read ws-A's row."""
    ws_a = await _seed_workspace(admin_engine)
    ws_b = await _seed_workspace(admin_engine)
    trigger_id = await _seed_trigger_state(engine_role_engine, ws_a)

    factory = create_session_factory(engine_role_engine)
    async with workspace_session(factory, ws_b) as session:
        leaked = (
            await session.execute(
                text("SELECT count(*) FROM trigger_state WHERE trigger_id = :tid"),
                {"tid": trigger_id},
            )
        ).scalar_one()
    assert leaked == 0
    async with workspace_session(factory, ws_a) as session:
        own = (
            await session.execute(
                text("SELECT count(*) FROM trigger_state WHERE trigger_id = :tid"),
                {"tid": trigger_id},
            )
        ).scalar_one()
    assert own == 1


async def test_app_role_may_read_but_not_write_trigger_state(
    admin_engine: AsyncEngine, app_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """§10.1: the app role reads trigger_state (phase-2 health UI) but cannot
    write it — writes are engine-owned."""
    ws_id = await _seed_workspace(admin_engine)
    trigger_id = await _seed_trigger_state(engine_role_engine, ws_id)

    app_factory = create_session_factory(app_engine)
    async with workspace_session(app_factory, ws_id) as session:
        count = (
            await session.execute(
                text("SELECT count(*) FROM trigger_state WHERE trigger_id = :tid"),
                {"tid": trigger_id},
            )
        ).scalar_one()
    assert count == 1

    with pytest.raises(ProgrammingError, match="permission denied"):
        async with workspace_session(app_factory, ws_id) as session:
            await session.execute(
                text("UPDATE trigger_state SET last_status = 'nope' WHERE trigger_id = :tid"),
                {"tid": trigger_id},
            )


async def test_no_role_may_delete_trigger_state(
    admin_engine: AsyncEngine, app_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """No DELETE grant: rows die only via the triggers ON DELETE CASCADE."""
    ws_id = await _seed_workspace(admin_engine)
    trigger_id = await _seed_trigger_state(engine_role_engine, ws_id)

    for engine in (app_engine, engine_role_engine):
        with pytest.raises(ProgrammingError, match="permission denied"):
            async with workspace_session(create_session_factory(engine), ws_id) as session:
                await session.execute(
                    text("DELETE FROM trigger_state WHERE trigger_id = :tid"),
                    {"tid": trigger_id},
                )


async def test_deregister_cascade_removes_trigger_state(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Deleting the triggers row (deregistration, engine role) cascades the
    trigger_state row away — the property the deregister path relies on."""
    ws_id = await _seed_workspace(admin_engine)
    trigger_id = await _seed_trigger_state(engine_role_engine, ws_id)

    factory = create_session_factory(engine_role_engine)
    async with workspace_session(factory, ws_id) as session:
        await session.execute(text("DELETE FROM triggers WHERE id = :tid"), {"tid": trigger_id})
    async with workspace_session(factory, ws_id) as session:
        remaining = (
            await session.execute(
                text("SELECT count(*) FROM trigger_state WHERE trigger_id = :tid"),
                {"tid": trigger_id},
            )
        ).scalar_one()
    assert remaining == 0
