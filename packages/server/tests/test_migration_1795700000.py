"""ee-separation M2: per-workspace trace export left the core with its table.

The enterprise edition's own chain holds `ee_observability_connectors` now; the
core's migrated schema has no connectors table at all.
"""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

pytestmark = pytest.mark.asyncio


async def test_the_core_has_no_connectors_table(admin_engine: AsyncEngine) -> None:
    async with admin_engine.begin() as conn:
        found = (
            await conn.execute(text("SELECT to_regclass('observability_connectors')"))
        ).scalar()
    assert found is None
