from pathlib import Path

import pytest
import tamtree_server
from alembic.config import Config
from alembic.script import ScriptDirectory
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

    config = Config()
    config.set_main_option(
        "script_location", str(Path(tamtree_server.__file__).parent / "migrations")
    )
    assert version == ScriptDirectory.from_config(config).get_current_head()


def test_worker_rejects_unknown_queue() -> None:
    with pytest.raises(SystemExit, match="unknown task queue 'tq-bogus'"):
        main(["worker", "--queues", "tq-bogus"])
