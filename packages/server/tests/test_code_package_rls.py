"""ST-9 (TI-1): cross-tenant isolation on `code_package_sets`.

The table carries the §10.3 RLS template, so a package set a workspace declared
is tenant data even though the on-disk cache it points at is shared (TI-3). This
pins that the declaration cannot leak: workspace B cannot read, update, or claim
workspace A's package sets, and a session with no workspace context sees none.

`code_package_sets` is owned by `tamtree_engine` (the flow-save role); the
`tamtree_app` role has SELECT only. Both roles are `NOBYPASSRLS`, so the policy
binds even the owner.
"""

import uuid

import pytest
from sqlalchemy import CursorResult, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

pytestmark = pytest.mark.code_security


async def _seed_workspaces(admin_engine: AsyncEngine) -> tuple[str, str]:
    ws_a, ws_b = str(uuid.uuid4()), str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        for ws_id in (ws_a, ws_b):
            await conn.execute(
                text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :s, :s)"),
                {"id": ws_id, "s": f"ws-{ws_id[:8]}"},
            )
    return ws_a, ws_b


async def _set_context(conn: AsyncConnection, workspace_id: str | None) -> None:
    await conn.execute(
        text("SELECT set_config('app.workspace_id', :ws, true)"),
        {"ws": workspace_id or ""},
    )


async def _insert_set(conn: AsyncConnection, workspace_id: str, set_hash: str) -> None:
    await conn.execute(
        text(
            "INSERT INTO code_package_sets (workspace_id, set_hash, language, spec, status)"
            " VALUES (:ws, :h, 'python', CAST(:spec AS jsonb), 'ready')"
        ),
        {"ws": workspace_id, "h": set_hash, "spec": '[{"name": "requests"}]'},
    )


async def test_st_9_workspace_b_cannot_read_workspace_as_package_set(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws_a, ws_b = await _seed_workspaces(admin_engine)
    async with engine_role_engine.begin() as conn:
        await _set_context(conn, ws_a)
        await _insert_set(conn, ws_a, "hash-a")

    async with engine_role_engine.begin() as conn:
        await _set_context(conn, ws_b)
        rows = (await conn.execute(text("SELECT set_hash FROM code_package_sets"))).all()
    assert rows == []  # B sees none of A's sets, even as the owning role


async def test_st_9_workspace_b_cannot_update_workspace_as_package_set(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws_a, ws_b = await _seed_workspaces(admin_engine)
    async with engine_role_engine.begin() as conn:
        await _set_context(conn, ws_a)
        await _insert_set(conn, ws_a, "hash-a")

    async with engine_role_engine.begin() as conn:
        await _set_context(conn, ws_b)
        result = await conn.execute(
            text("UPDATE code_package_sets SET status = 'failed' WHERE set_hash = 'hash-a'")
        )
        assert isinstance(result, CursorResult)
        assert result.rowcount == 0  # the row is invisible, so nothing changes

    async with engine_role_engine.begin() as conn:
        await _set_context(conn, ws_a)
        status = (
            await conn.execute(
                text("SELECT status FROM code_package_sets WHERE set_hash = 'hash-a'")
            )
        ).scalar_one()
    assert status == "ready"  # A's set is untouched


async def test_st_9_a_set_cannot_be_inserted_for_another_workspace(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    # RLS WITH CHECK: even the owning role, in workspace B's context, cannot
    # write a row that claims workspace A — the classic body-vs-context attack.
    ws_a, ws_b = await _seed_workspaces(admin_engine)
    async with engine_role_engine.begin() as conn:
        await _set_context(conn, ws_b)
        with pytest.raises(ProgrammingError):
            await _insert_set(conn, ws_a, "smuggled")


async def test_st_9_no_workspace_context_sees_no_sets(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws_a, _ = await _seed_workspaces(admin_engine)
    async with engine_role_engine.begin() as conn:
        await _set_context(conn, ws_a)
        await _insert_set(conn, ws_a, "hash-a")

    async with engine_role_engine.begin() as conn:
        await _set_context(conn, None)
        rows = (await conn.execute(text("SELECT set_hash FROM code_package_sets"))).all()
    assert rows == []  # a missing context is zero rows, not everything


async def test_st_9_the_app_role_also_cannot_cross_tenants(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    # The status surface runs as `tamtree_app` (SELECT only). It must be just as
    # confined as the engine role.
    ws_a, ws_b = await _seed_workspaces(admin_engine)
    async with engine_role_engine.begin() as conn:
        await _set_context(conn, ws_a)
        await _insert_set(conn, ws_a, "hash-a")

    async with app_engine.begin() as conn:
        await _set_context(conn, ws_b)
        rows = (await conn.execute(text("SELECT set_hash FROM code_package_sets"))).all()
    assert rows == []
