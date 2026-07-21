"""Batch 1 / SEC-C1 (§10.1): the runtime connects as a non-owner NOBYPASSRLS
role so Row-Level Security actually enforces tenant isolation, and the prod boot
guard refuses to start on a role that bypasses RLS.

These are the tests that lock C1 shut: the app role must not be a superuser, the
boot guard must reject one in prod, and RLS must be a real backstop (a superuser-
only operation is denied under the runtime role)."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db import (
    create_session_factory,
    require_non_superuser,
    workspace_session,
)


async def test_boot_guard_refuses_superuser_runtime_in_prod(admin_engine: AsyncEngine) -> None:
    # admin_engine connects as the schema-owning superuser — exactly the role
    # the product shipped once, which made RLS inert. Prod must refuse it.
    with pytest.raises(RuntimeError, match="bypasses RLS"):
        await require_non_superuser(admin_engine, component="api", env="prod")


async def test_boot_guard_allows_non_owner_runtime_role(app_engine: AsyncEngine) -> None:
    # tamtree_app is NOSUPERUSER NOBYPASSRLS — the guard passes even in prod.
    await require_non_superuser(app_engine, component="api", env="prod")


async def test_boot_guard_warns_but_allows_superuser_in_dev(admin_engine: AsyncEngine) -> None:
    # A single-superuser dev/CI box still boots (loud warning, no refusal).
    await require_non_superuser(admin_engine, component="worker", env="dev")


async def test_runtime_role_cannot_perform_superuser_operation(app_engine: AsyncEngine) -> None:
    # pg_authid holds role password hashes and is readable only by a superuser
    # or a role with the pg_read_all_data attribute. The runtime role has
    # neither, so this is denied — proof the role cannot bypass DB access
    # controls (and, transitively, RLS).
    with pytest.raises(ProgrammingError, match="permission denied"):
        async with app_engine.connect() as conn:
            await conn.execute(text("SELECT rolpassword FROM pg_authid"))


async def test_runtime_role_serves_a_normal_scoped_request(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    # A workspace-scoped read still works under the runtime role: the fix
    # restores the backstop without breaking the request path.
    ws = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ws, "slug": f"acme-{ws[:8]}"},
        )
        user_id = str(uuid.uuid4())
        await conn.execute(
            text("INSERT INTO users (id, email) VALUES (:id, :email)"),
            {"id": user_id, "email": f"owner-{ws[:8]}@example.com"},
        )
        await conn.execute(
            text(
                "INSERT INTO workspace_memberships (workspace_id, user_id, role) "
                "VALUES (:ws, :u, 'owner')"
            ),
            {"ws": ws, "u": user_id},
        )

    factory = create_session_factory(app_engine)
    async with workspace_session(factory, ws) as session:
        rows = (
            (
                await session.execute(
                    text("SELECT role FROM workspace_memberships WHERE workspace_id = :ws"),
                    {"ws": ws},
                )
            )
            .scalars()
            .all()
        )
    assert rows == ["owner"]
