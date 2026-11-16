"""authz-framework A5 migration: `membership_role` holds `none` (AD8)."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

pytestmark = pytest.mark.asyncio


async def test_membership_role_has_none(admin_engine: AsyncEngine) -> None:
    async with admin_engine.begin() as conn:
        labels = (
            (
                await conn.execute(
                    text(
                        "SELECT e.enumlabel FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid"
                        " WHERE t.typname = 'membership_role' ORDER BY e.enumsortorder"
                    )
                )
            )
            .scalars()
            .all()
        )
    assert set(labels) == {"owner", "admin", "editor", "viewer", "none"}
