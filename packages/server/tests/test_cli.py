import pytest
from sqlalchemy import text
from tamtree_server.cli import main
from tamtree_server.db import create_engine


def test_db_upgrade_is_idempotent(migrated_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_DATABASE_URL", migrated_db)
    assert main(["db", "upgrade"]) == 0


async def test_db_upgrade_stamped_head(migrated_db: str) -> None:
    engine = create_engine(migrated_db)
    async with engine.connect() as conn:
        version = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
    await engine.dispose()
    assert version == "0001"
