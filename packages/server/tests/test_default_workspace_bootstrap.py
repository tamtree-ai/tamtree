"""R3 (architecture review F6): serving processes read the default workspace
on their runtime role; only the migration step (or a dev box) creates it."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db import (
    DEFAULT_WORKSPACE_SLUG,
    ensure_default_workspace,
    find_default_workspace,
    resolve_default_workspace,
)


async def test_an_existing_default_is_read_without_the_owner(
    admin_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    expected = await ensure_default_workspace(admin_engine)
    found = await resolve_default_workspace(app_engine, owner_url="", may_create=False)
    assert found == expected
    assert await find_default_workspace(app_engine) == expected


async def test_prod_never_creates_it_from_a_serving_process(
    admin_engine: AsyncEngine, app_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    import tamtree_server.db.bootstrap as bootstrap

    async def missing(_engine: AsyncEngine) -> None:
        return None

    monkeypatch.setattr(bootstrap, "find_default_workspace", missing)
    owner_url = str(admin_engine.url.render_as_string(hide_password=False))
    assert (
        await resolve_default_workspace(app_engine, owner_url=owner_url, may_create=False) is None
    )
    # Outside prod it falls back to one short-lived owner connection.
    created = await resolve_default_workspace(app_engine, owner_url=owner_url, may_create=True)
    async with admin_engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT id FROM workspaces WHERE slug = :s"), {"s": DEFAULT_WORKSPACE_SLUG}
            )
        ).one()
    assert created == row.id
