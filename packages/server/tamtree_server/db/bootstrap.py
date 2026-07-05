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
