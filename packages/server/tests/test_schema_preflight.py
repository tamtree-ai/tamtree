"""T2.5 / D-E5 — the worker refuses to boot against a schema it was not built for.

The incident this whole subproject came from was an unapplied migration. The
error boundary classifies that well; this makes it not happen. The tests worth
having are about *when the preflight declines to have an opinion* — a guard
that fails closed on its own uncertainty is worse than the drift it guards
against.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import cast

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db.preflight import (
    SKIP_ENV_VAR,
    SchemaDriftError,
    check_schema_revision,
    head_revision,
)

pytestmark = pytest.mark.asyncio


async def _write_revision(engine: AsyncEngine, revision: str | None) -> str | None:
    async with engine.begin() as conn:
        previous = (
            await conn.execute(text("SELECT version_num FROM alembic_version"))
        ).scalar_one_or_none()
        await conn.execute(text("DELETE FROM alembic_version"))
        if revision is not None:
            await conn.execute(
                text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {"v": revision}
            )
    return None if previous is None else str(previous)


@asynccontextmanager
async def at_revision(engine: AsyncEngine, revision: str | None) -> AsyncIterator[str]:
    """Pretend the database is at `revision`, then put it back.

    The container is session-scoped and shared, so restoring has to survive a
    failing assertion — a test that leaves `alembic_version` empty breaks every
    test after it, which is a worse bug than the one being tested for.
    """
    previous = await _write_revision(engine, revision)
    try:
        yield previous or ""
    finally:
        await _write_revision(engine, previous)


# -- the happy path -----------------------------------------------------------


async def test_the_packaged_head_is_readable() -> None:
    head = head_revision()
    assert head is not None
    assert head.isdigit()  # this repo numbers its revisions


async def test_a_migrated_database_boots(admin_engine: AsyncEngine) -> None:
    await check_schema_revision(admin_engine, component="worker", fatal=True)


# -- drift (the point) --------------------------------------------------------


async def test_an_unmigrated_database_stops_the_worker(admin_engine: AsyncEngine) -> None:
    async with at_revision(admin_engine, "0001") as previous:
        with pytest.raises(SchemaDriftError) as raised:
            await check_schema_revision(admin_engine, component="worker", fatal=True)

    message = str(raised.value)
    assert "0001" in message  # where it is
    assert previous in message  # where it should be
    assert "tamtree db upgrade" in message  # what to do about it
    assert SKIP_ENV_VAR in message  # how to start anyway


async def test_the_api_only_warns(
    admin_engine: AsyncEngine, caplog: pytest.LogCaptureFixture
) -> None:
    """An API serving reads through a migration is a rolling deploy; an API
    that refuses to start is an outage."""
    async with at_revision(admin_engine, "0001"):
        await check_schema_revision(admin_engine, component="api", fatal=False)
    assert any("0001" in record.getMessage() for record in caplog.records)


async def test_an_empty_alembic_version_is_drift(admin_engine: AsyncEngine) -> None:
    """A database with no revision row has never been migrated at all."""
    async with at_revision(admin_engine, None):
        with pytest.raises(SchemaDriftError):
            await check_schema_revision(admin_engine, component="worker", fatal=True)


# -- as the roles that actually run it ----------------------------------------
#
# Every test above connects as the migration owner, which is the one role the
# preflight never runs as: the API checks as `tamtree_app` and the worker as
# `tamtree_engine`. `alembic_version` is alembic's own table and had no grant to
# either, so the real boot path took the "cannot conclude" branch on every start
# — the worker's fatal guard silently degraded to a warning. Reading it as the
# runtime roles is the assertion that was missing.


@pytest.fixture(params=["app_engine", "engine_role_engine"])
def runtime_engine(request: pytest.FixtureRequest) -> AsyncEngine:
    """The API's role and the worker's role, both non-owner (§10.1)."""
    # `getfixturevalue` is untyped (`Any`), and returning it bare trips mypy's
    # no-any-return under this file's declared return type.
    return cast(AsyncEngine, request.getfixturevalue(request.param))


async def test_a_runtime_role_can_read_the_revision(
    runtime_engine: AsyncEngine, caplog: pytest.LogCaptureFixture
) -> None:
    await check_schema_revision(runtime_engine, component="worker", fatal=True)
    assert not any("skipping preflight" in record.getMessage() for record in caplog.records)


async def test_drift_stops_a_worker_connected_as_its_own_role(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The whole point: the fatal guard has to fire on the connection the worker
    boots with, not just on the owner's."""
    async with at_revision(admin_engine, "0001"):
        with pytest.raises(SchemaDriftError):
            await check_schema_revision(engine_role_engine, component="worker", fatal=True)


async def test_a_runtime_role_cannot_rewrite_the_revision(runtime_engine: AsyncEngine) -> None:
    """SELECT only. A role that could stamp `alembic_version` could silence its
    own drift guard; alembic writes it as the owner during `db upgrade`."""
    from sqlalchemy.exc import ProgrammingError

    with pytest.raises(ProgrammingError):
        async with runtime_engine.begin() as conn:
            await conn.execute(text("UPDATE alembic_version SET version_num = '0001'"))


# -- the escape hatch ---------------------------------------------------------


async def test_the_override_starts_a_skewed_worker(
    admin_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Deliberate local skew — writing a migration, bisecting — must not need
    the guard removed."""
    monkeypatch.setenv(SKIP_ENV_VAR, "1")
    async with at_revision(admin_engine, "0001"):
        await check_schema_revision(admin_engine, component="worker", fatal=True)
    # ...but it says so, so a confusing failure later has a breadcrumb.
    assert any(SKIP_ENV_VAR in record.getMessage() for record in caplog.records)


# -- refusing to have an opinion ----------------------------------------------


async def test_an_unreachable_database_does_not_stop_the_boot(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The next query will fail loudly on its own; a preflight that cannot
    read the database must not be what stops a deploy."""
    from tamtree_server.db import create_engine

    unreachable = create_engine("postgresql+asyncpg://nobody:nobody@127.0.0.1:1/none")
    try:
        await check_schema_revision(unreachable, component="worker", fatal=True)
    finally:
        await unreachable.dispose()
    assert any("skipping preflight" in record.getMessage() for record in caplog.records)


async def test_an_unreadable_migration_tree_does_not_stop_the_boot(
    admin_engine: AsyncEngine,
) -> None:
    """A preflight that fails closed on its own bug is worse than the drift."""
    from pathlib import Path

    assert head_revision(Path("/nonexistent/migrations")) is None
    await check_schema_revision(
        admin_engine,
        component="worker",
        fatal=True,
        migrations_dir=Path("/nonexistent/migrations"),
    )
