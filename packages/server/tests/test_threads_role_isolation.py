"""Batch 3 / H1 (§10.3 §19.4): the `threads` schema is a distinct trust zone.
Migration 0046 creates role `tamtree_threads`, owns the `threads` schema by it,
and revokes it from PUBLIC — so only the ai-worker's thread-store connection can
reach conversation state. The api role (`tamtree_app`) is denied outright.
"""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db import create_engine

THREADS_PASSWORD = "threads-test-password"  # test-container-only


@pytest.fixture
async def threads_engine(migrated_db: str, admin_url: str) -> AsyncIterator[AsyncEngine]:
    """A login for the dedicated tamtree_threads role (migration created it
    NOLOGIN). Mirrors the conftest app/engine role fixtures."""
    admin = create_engine(admin_url)
    async with admin.begin() as conn:
        await conn.execute(
            text(f"ALTER ROLE tamtree_threads WITH LOGIN PASSWORD '{THREADS_PASSWORD}'")
        )
    await admin.dispose()
    url = (
        make_url(admin_url)
        .set(username="tamtree_threads", password=THREADS_PASSWORD)
        .render_as_string(hide_password=False)
    )
    engine = create_engine(url)
    yield engine
    await engine.dispose()


async def test_threads_schema_is_owned_by_tamtree_threads(admin_engine: AsyncEngine) -> None:
    async with admin_engine.connect() as conn:
        owner = (
            await conn.execute(
                text("SELECT nspowner::regrole::text FROM pg_namespace WHERE nspname = 'threads'")
            )
        ).scalar_one()
    assert owner == "tamtree_threads"


async def test_dedicated_role_can_create_and_read_thread_tables(
    threads_engine: AsyncEngine,
) -> None:
    # The ai-worker connects as tamtree_threads and AsyncPostgresSaver.setup()
    # creates the checkpointer tables in `threads` — the role owns the schema,
    # so this succeeds.
    async with threads_engine.begin() as conn:
        await conn.execute(
            text("CREATE TABLE IF NOT EXISTS threads.checkpoints (thread_id text, payload text)")
        )
        await conn.execute(
            text("INSERT INTO threads.checkpoints (thread_id, payload) VALUES ('ws:conv', 'x')")
        )
    async with threads_engine.connect() as conn:
        count = (await conn.execute(text("SELECT count(*) FROM threads.checkpoints"))).scalar_one()
    assert count == 1


async def test_app_role_is_denied_the_threads_schema(
    threads_engine: AsyncEngine, app_engine: AsyncEngine
) -> None:
    # Ensure the table exists (owned by tamtree_threads).
    async with threads_engine.begin() as conn:
        await conn.execute(
            text("CREATE TABLE IF NOT EXISTS threads.checkpoints (thread_id text, payload text)")
        )

    # The api role has no USAGE on the threads schema — reaching conversation
    # state from the api trust zone is exactly what H1 closes.
    with pytest.raises(ProgrammingError, match="permission denied"):
        async with app_engine.connect() as conn:
            await conn.execute(text("SELECT * FROM threads.checkpoints"))


async def test_engine_role_is_denied_the_threads_schema(
    threads_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    async with threads_engine.begin() as conn:
        await conn.execute(
            text("CREATE TABLE IF NOT EXISTS threads.checkpoints (thread_id text, payload text)")
        )
    # Even the worker's own tamtree_engine role can't reach the thread store —
    # only the dedicated tamtree_threads connection can.
    with pytest.raises(ProgrammingError, match="permission denied"):
        async with engine_role_engine.connect() as conn:
            await conn.execute(text("SELECT * FROM threads.checkpoints"))
