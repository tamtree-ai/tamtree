import asyncio
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
import tamtree_server
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db import create_engine
from testcontainers.postgres import PostgresContainer

MIGRATIONS_DIR = Path(tamtree_server.__file__).parent / "migrations"
APP_ROLE_PASSWORD = "app-test-password"  # test-container-only


@pytest.fixture(scope="session")
def pg_container() -> Iterator[PostgresContainer]:
    with PostgresContainer(
        "postgres:16-alpine", username="test", password="test", dbname="test"
    ) as container:
        yield container


def _url(container: PostgresContainer, user: str, password: str) -> str:
    host = container.get_container_host_ip()
    port = container.get_exposed_port(5432)
    return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/test"


@pytest.fixture(scope="session")
def admin_url(pg_container: PostgresContainer) -> str:
    return _url(pg_container, "test", "test")


@pytest.fixture(scope="session")
def migrated_db(pg_container: PostgresContainer, admin_url: str) -> str:
    """Run migration 0001 and give the tamtree_app role a login for tests."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", admin_url)
    command.upgrade(config, "head")

    async def enable_login() -> None:
        engine = create_engine(admin_url)
        async with engine.begin() as conn:
            await conn.execute(
                text(f"ALTER ROLE tamtree_app WITH LOGIN PASSWORD '{APP_ROLE_PASSWORD}'")
            )
        await engine.dispose()

    asyncio.run(enable_login())
    return admin_url


@pytest.fixture(scope="session")
def app_url(pg_container: PostgresContainer, migrated_db: str) -> str:
    """Connection URL for the non-owner, NOBYPASSRLS application role."""
    return _url(pg_container, "tamtree_app", APP_ROLE_PASSWORD)


@pytest.fixture
async def admin_engine(migrated_db: str) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(migrated_db)
    yield engine
    await engine.dispose()


@pytest.fixture
async def app_engine(app_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(app_url)
    yield engine
    await engine.dispose()
