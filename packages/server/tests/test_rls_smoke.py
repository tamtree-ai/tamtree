"""P0.5 acceptance: RLS smoke — cross-workspace access returns 0 rows even as
tamtree_app; a session without app.workspace_id sees 0 rows (not an error)."""

import uuid

import pytest
from sqlalchemy import CursorResult, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db import (
    create_session_factory,
    ensure_default_workspace,
    workspace_session,
)


async def _seed_two_workspaces(admin_engine: AsyncEngine) -> tuple[str, str]:
    """Create workspaces A and B, one user in each, and one key each (as superuser)."""
    ws_a, ws_b = str(uuid.uuid4()), str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        for ws_id, slug in ((ws_a, f"acme-{ws_a[:8]}"), (ws_b, f"globex-{ws_b[:8]}")):
            await conn.execute(
                text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
                {"id": ws_id, "slug": slug},
            )
            user_id = str(uuid.uuid4())
            await conn.execute(
                text("INSERT INTO users (id, email) VALUES (:id, :email)"),
                {"id": user_id, "email": f"owner-{ws_id[:8]}@example.com"},
            )
            await conn.execute(
                text(
                    "INSERT INTO workspace_memberships (workspace_id, user_id, role) "
                    "VALUES (:ws, :u, 'owner')"
                ),
                {"ws": ws_id, "u": user_id},
            )
            await conn.execute(
                text(
                    "INSERT INTO workspace_keys (workspace_id, dek_wrapped, root_key_version) "
                    "VALUES (:ws, :dek, 1)"
                ),
                {"ws": ws_id, "dek": b"\x00" * 32},
            )
    return ws_a, ws_b


async def test_cross_workspace_select_returns_zero_rows(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    ws_a, ws_b = await _seed_two_workspaces(admin_engine)
    factory = create_session_factory(app_engine)

    async with workspace_session(factory, ws_a) as session:
        memberships = await session.execute(text("SELECT workspace_id FROM workspace_memberships"))
        rows = memberships.all()
        assert rows, "workspace A must see its own membership"
        assert all(str(row.workspace_id) == ws_a for row in rows)

        keys = (
            await session.execute(
                text("SELECT workspace_id FROM workspace_keys WHERE workspace_id = :b"),
                {"b": ws_b},
            )
        ).all()
        assert keys == []


async def test_cross_workspace_update_affects_zero_rows(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    ws_a, ws_b = await _seed_two_workspaces(admin_engine)
    factory = create_session_factory(app_engine)

    async with workspace_session(factory, ws_a) as session:
        result = await session.execute(
            text("UPDATE workspace_memberships SET role = 'viewer' WHERE workspace_id = :b"),
            {"b": ws_b},
        )
        assert isinstance(result, CursorResult)
        assert result.rowcount == 0

    async with workspace_session(factory, ws_b) as session:
        untouched = (
            (
                await session.execute(
                    text("SELECT role FROM workspace_memberships WHERE workspace_id = :b"),
                    {"b": ws_b},
                )
            )
            .scalars()
            .all()
        )
        assert untouched == ["owner"]


async def test_missing_workspace_context_yields_zero_rows_not_error(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    await _seed_two_workspaces(admin_engine)
    factory = create_session_factory(app_engine)

    async with factory() as session:
        rows = (await session.execute(text("SELECT * FROM workspace_memberships"))).all()
        assert rows == []
        keys = (await session.execute(text("SELECT * FROM workspace_keys"))).all()
        assert keys == []


async def test_cross_workspace_insert_is_rejected(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    ws_a, ws_b = await _seed_two_workspaces(admin_engine)
    factory = create_session_factory(app_engine)

    async with admin_engine.begin() as conn:
        user_id = str(uuid.uuid4())
        await conn.execute(
            text("INSERT INTO users (id, email) VALUES (:id, :email)"),
            {"id": user_id, "email": "intruder@example.com"},
        )

    with pytest.raises(ProgrammingError, match="row-level security"):
        async with workspace_session(factory, ws_a) as session:
            await session.execute(
                text(
                    "INSERT INTO workspace_memberships (workspace_id, user_id, role) "
                    "VALUES (:ws, :u, 'owner')"
                ),
                {"ws": ws_b, "u": user_id},
            )


async def test_app_role_is_not_owner_and_cannot_bypass_rls(app_engine: AsyncEngine) -> None:
    async with app_engine.connect() as conn:
        role = (
            await conn.execute(
                text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
            )
        ).one()
        assert role.rolsuper is False
        assert role.rolbypassrls is False
        owner = (
            await conn.execute(
                text("SELECT tableowner FROM pg_tables WHERE tablename = 'workspace_memberships'")
            )
        ).scalar_one()
        assert owner != "tamtree_app"


async def test_default_workspace_bootstrap_is_idempotent(app_engine: AsyncEngine) -> None:
    first = await ensure_default_workspace(app_engine)
    second = await ensure_default_workspace(app_engine)
    assert first == second

    async with app_engine.connect() as conn:
        count = (
            await conn.execute(text("SELECT count(*) FROM workspaces WHERE slug = 'default'"))
        ).scalar_one()
        assert count == 1
