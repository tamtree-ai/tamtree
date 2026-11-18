"""An application extension's own migrations: `tamtree db upgrade` runs them
after the core's, in a separate Alembic environment with a separate version
table, and `--core-only` leaves them out. Uses the test kit's fake extension,
whose one revision creates `x_fake_things`."""

import asyncio
import logging
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
import tamtree_server
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from tamtree_kernel.application import ExtensionMigrations
from tamtree_server.cli import main
from tamtree_server.db import head_revision
from tamtree_server.db.extension_migrations import (
    ExtensionMigrationError,
    _core_reaches,
    check_extension_revision,
    extension_heads,
    validate_extension_migrations,
)
from tamtree_testkit.application import (
    FAKE_VERSION_TABLE,
    FakeApplicationExtension,
    fake_extension_migrations,
    installed_application_extension,
)

CORE_DIR = Path(tamtree_server.__file__).parent / "migrations"


def _core_head() -> str:
    head = head_revision()
    assert head is not None
    return head


def _admin(url: str, sql: str) -> None:
    async def run() -> None:
        engine = create_async_engine(url, isolation_level="AUTOCOMMIT")
        try:
            async with engine.connect() as conn:
                await conn.execute(text(sql))
        finally:
            await engine.dispose()

    asyncio.run(run())


def _scalars(url: str, sql: str) -> list[str]:
    async def run() -> list[str]:
        engine = create_async_engine(url)
        try:
            async with engine.connect() as conn:
                return [str(row) for row in (await conn.execute(text(sql))).scalars().all()]
        finally:
            await engine.dispose()

    return asyncio.run(run())


def _tables(url: str) -> set[str]:
    return set(_scalars(url, "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))


def _preflight_warnings(
    url: str, extension: FakeApplicationExtension, caplog: pytest.LogCaptureFixture
) -> list[str]:
    async def run() -> None:
        engine = create_async_engine(url)
        try:
            await check_extension_revision(engine, extension, component="api")
        finally:
            await engine.dispose()

    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="tamtree.db"):
        asyncio.run(run())
    return [record.getMessage() for record in caplog.records]


@pytest.fixture
def empty_db(admin_url: str) -> Iterator[str]:
    """A database of its own in the session's cluster, so the fake extension's
    tables never appear in the one every other test shares."""
    name = f"extmig_{uuid.uuid4().hex[:10]}"
    _admin(admin_url, f"CREATE DATABASE {name}")
    try:
        yield f"{admin_url.rsplit('/', 1)[0]}/{name}"
    finally:
        _admin(admin_url, f"DROP DATABASE {name} WITH (FORCE)")


def test_upgrade_runs_the_core_then_the_extension(
    empty_db: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("TAMTREE_DATABASE_URL", empty_db)
    extension = FakeApplicationExtension(
        migrations=fake_extension_migrations(requires_core=_core_head())
    )
    with installed_application_extension(extension):
        # --core-only: the core's tables, none of the extension's.
        assert main(["db", "upgrade", "--core-only"]) == 0
        tables = _tables(empty_db)
        assert "workspaces" in tables
        assert "x_fake_things" not in tables and FAKE_VERSION_TABLE not in tables
        warnings = _preflight_warnings(empty_db, extension, caplog)
        assert len(warnings) == 1 and "tamtree db upgrade" in warnings[0]

        # The whole upgrade, from where --core-only left it.
        assert main(["db", "upgrade"]) == 0
        assert {"x_fake_things", FAKE_VERSION_TABLE} <= _tables(empty_db)
        assert _scalars(empty_db, f"SELECT version_num FROM {FAKE_VERSION_TABLE}") == ["fake_0001"]
        # The core's revision is its own head: the extension's run moved nothing.
        assert _scalars(empty_db, "SELECT version_num FROM alembic_version") == [_core_head()]
        assert _preflight_warnings(empty_db, extension, caplog) == []

        # The table is tenant-isolated and the boot check's roles can read the
        # extension's revision.
        assert _scalars(
            empty_db,
            "SELECT relforcerowsecurity::text FROM pg_class WHERE relname = 'x_fake_things'",
        ) == ["true"]
        for role in ("tamtree_app", "tamtree_engine"):
            assert _scalars(
                empty_db,
                f"SELECT has_table_privilege('{role}', '{FAKE_VERSION_TABLE}', 'SELECT')::text",
            ) == ["true"]

        assert main(["db", "upgrade"]) == 0  # and again: nothing to do


def test_upgrade_from_empty_applies_both_in_one_run(
    empty_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAMTREE_DATABASE_URL", empty_db)
    extension = FakeApplicationExtension(migrations=fake_extension_migrations(requires_core="0001"))
    with installed_application_extension(extension):
        assert main(["db", "upgrade"]) == 0
    assert {"workspaces", "x_fake_things"} <= _tables(empty_db)


def test_an_extension_ahead_of_the_core_is_refused(
    migrated_db: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("TAMTREE_DATABASE_URL", migrated_db)
    extension = FakeApplicationExtension(
        migrations=fake_extension_migrations(requires_core="9999999999")
    )
    with installed_application_extension(extension):
        assert main(["db", "upgrade"]) == 1
    err = capsys.readouterr().err
    assert "9999999999" in err and "--core-only" in err
    assert "x_fake_things" not in _tables(migrated_db)


def test_without_an_extension_upgrade_is_the_core_alone(
    migrated_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAMTREE_DATABASE_URL", migrated_db)
    with installed_application_extension(None):
        assert main(["db", "upgrade"]) == 0
    with installed_application_extension(FakeApplicationExtension()):  # owns no tables
        assert main(["db", "upgrade"]) == 0
    assert FAKE_VERSION_TABLE not in _tables(migrated_db)


def test_requires_core_is_an_ancestor_check() -> None:
    head = _core_head()
    assert _core_reaches(head, head, CORE_DIR)
    assert _core_reaches(head, "0001", CORE_DIR)
    assert not _core_reaches("0001", head, CORE_DIR)


def test_the_fake_chain_has_one_head() -> None:
    assert extension_heads(fake_extension_migrations("0001")) == ("fake_0001",)


@pytest.mark.parametrize(
    ("version_table", "location"),
    [
        ("alembic_version", None),  # the core's own
        ("Not-A-Table", None),
        ("x_fake_alembic_version", Path("/nonexistent/migrations")),
    ],
)
def test_an_unusable_declaration_is_refused(version_table: str, location: Path | None) -> None:
    base = fake_extension_migrations("0001")
    declared = ExtensionMigrations(
        script_location=location or base.script_location,
        version_table=version_table,
        requires_core="0001",
    )
    with pytest.raises(ExtensionMigrationError):
        validate_extension_migrations("fake", declared)


def test_the_environment_refuses_alembic_run_directly() -> None:
    """Without the version table `tamtree db upgrade` supplies, the revisions
    would be recorded in the core's table."""
    config = Config()
    config.set_main_option(
        "script_location", str(fake_extension_migrations("0001").script_location)
    )
    config.set_main_option("sqlalchemy.url", "postgresql+asyncpg://nobody@localhost:1/none")
    with pytest.raises(RuntimeError, match="tamtree db upgrade"):
        command.upgrade(config, "head")


async def test_the_boot_check_is_silent_without_migrations(
    admin_engine: AsyncEngine, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="tamtree.db"):
        await check_extension_revision(admin_engine, None, component="worker")
        await check_extension_revision(
            admin_engine,
            FakeApplicationExtension(),
            component="worker",
        )
    assert caplog.records == []


async def test_the_boot_check_warns_and_never_raises(
    admin_engine: AsyncEngine, caplog: pytest.LogCaptureFixture
) -> None:
    extension = FakeApplicationExtension(migrations=fake_extension_migrations("0001"))
    with caplog.at_level(logging.WARNING, logger="tamtree.db"):
        await check_extension_revision(admin_engine, extension, component="worker")
    assert len(caplog.records) == 1
    assert FAKE_VERSION_TABLE in caplog.records[0].getMessage()
