"""Default-workspace bootstrap on first start (P0.5). Idempotent and race-safe."""

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

DEFAULT_WORKSPACE_SLUG = "default"


async def ensure_default_workspace(engine: AsyncEngine) -> uuid.UUID:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO workspaces (name, slug) VALUES ('Default', :slug) "
                "ON CONFLICT (slug) DO NOTHING"
            ),
            {"slug": DEFAULT_WORKSPACE_SLUG},
        )
        row = (
            await conn.execute(
                text("SELECT id FROM workspaces WHERE slug = :slug"),
                {"slug": DEFAULT_WORKSPACE_SLUG},
            )
        ).one()
    workspace_id: uuid.UUID = row.id
    return workspace_id


async def find_default_workspace(engine: AsyncEngine) -> uuid.UUID | None:
    """The default workspace's id, read on any role (no write)."""
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT id FROM workspaces WHERE slug = :slug"),
                {"slug": DEFAULT_WORKSPACE_SLUG},
            )
        ).one_or_none()
    return None if row is None else row.id


async def resolve_default_workspace(
    engine: AsyncEngine, *, owner_url: str, may_create: bool
) -> uuid.UUID | None:
    """R3 (architecture review F6): what a serving process (API, webhook)
    calls at boot instead of holding the schema owner's connection.

    `tamtree db upgrade`, which runs as the owner in the migration job, creates
    the default workspace; a serving process only reads it on its runtime role.
    `may_create` (every environment but prod) keeps `make dev` and the test
    apps working on a database nobody has upgraded through the CLI: it opens
    one short-lived owner connection, creates the row, and closes it."""
    found = await find_default_workspace(engine)
    if found is not None or not may_create or not owner_url:
        return found
    from tamtree_server.db.engine import create_engine

    owner = create_engine(owner_url)
    try:
        return await ensure_default_workspace(owner)
    finally:
        await owner.dispose()
