"""An application extension's own migrations (`ExtensionMigrations`).

The core keeps one linear migration chain and refuses a second head, so an
extension cannot add revisions to it. Instead it brings a whole Alembic
environment of its own — its own scripts, its own version table — and
`tamtree db upgrade` runs that after the core's. The core's chain, its
`alembic_version` row and the generated `_heads` never see it.

Two rules hold the pair together:

- the extension names the core revision its tables build on (`requires_core`),
  and its migrations run only against a database at or past it;
- its version table is not the core's, so neither run can move the other's
  revision.

alembic is imported inside the functions: a booting API or worker with no
extension, or one that owns no tables, never loads it (MO5).
"""

import asyncio
import logging
import os
import re
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_kernel.application import ApplicationExtension, ExtensionMigrations

from tamtree_server.db.engine import create_engine
from tamtree_server.db.preflight import SKIP_ENV_VAR, _database_revision

if TYPE_CHECKING:
    from alembic.script import ScriptDirectory

__all__ = [
    "CORE_VERSION_TABLE",
    "VERSION_TABLE_OPTION",
    "ExtensionMigrationError",
    "check_extension_revision",
    "extension_heads",
    "upgrade_extension",
    "validate_extension_migrations",
]

logger = logging.getLogger("tamtree.db")

CORE_VERSION_TABLE = "alembic_version"
#: The Alembic config option that carries the version table to the extension's
#: `env.py` (read by `tamtree_server.ext.db.run_extension_migrations`).
VERSION_TABLE_OPTION = "tamtree_version_table"

_CORE_MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"
_IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


class ExtensionMigrationError(RuntimeError):
    """The extension's migrations cannot be run as declared."""


def validate_extension_migrations(name: str, migrations: ExtensionMigrations) -> None:
    table = migrations.version_table
    if not _IDENTIFIER.fullmatch(table):
        raise ExtensionMigrationError(
            f"application extension {name!r}: version table {table!r} is not a plain table name"
        )
    if table == CORE_VERSION_TABLE:
        raise ExtensionMigrationError(
            f"application extension {name!r}: its version table must not be the core's "
            f"({CORE_VERSION_TABLE})"
        )
    if not Path(migrations.script_location).is_dir():
        raise ExtensionMigrationError(
            f"application extension {name!r}: no migrations directory at "
            f"{migrations.script_location}"
        )


def _script(location: Path) -> "ScriptDirectory":
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config()
    config.set_main_option("script_location", str(location))
    return ScriptDirectory.from_config(config)


def extension_heads(migrations: ExtensionMigrations) -> tuple[str, ...]:
    """The head revision(s) of the extension's own chain."""
    return tuple(_script(Path(migrations.script_location)).get_heads())


def _core_reaches(database_revision: str, requires_core: str, core_dir: Path) -> bool:
    """Whether `requires_core` is `database_revision` or one of its ancestors
    in the core chain."""
    script = _script(core_dir)
    return any(
        revision.revision == requires_core
        for revision in script.iterate_revisions(database_revision, "base")
    )


async def _read_revision(database_url: str, table: str) -> str | None:
    engine = create_engine(database_url)
    try:
        return await _database_revision(engine, table)
    finally:
        await engine.dispose()


def upgrade_extension(
    database_url: str,
    name: str,
    migrations: ExtensionMigrations,
    *,
    core_migrations_dir: Path | None = None,
) -> None:
    """Run the extension's migrations to its head. Call after the core upgrade.

    Raises `ExtensionMigrationError` — before touching the database — when the
    declaration is unusable, the extension's chain has no single head, or the
    database's core revision is behind `requires_core`.
    """
    from alembic import command
    from alembic.config import Config

    validate_extension_migrations(name, migrations)
    core_dir = core_migrations_dir or _CORE_MIGRATIONS_DIR
    who = f"application extension {name!r}"

    try:
        heads = extension_heads(migrations)
    except Exception as exc:
        raise ExtensionMigrationError(
            f"{who}: its migration scripts cannot be read: {exc}"
        ) from exc
    if len(heads) != 1:
        listed = ", ".join(sorted(heads)) or "none"
        raise ExtensionMigrationError(
            f"{who}: its migrations have {len(heads)} heads ({listed}); "
            "an extension keeps one linear chain"
        )

    try:
        core_revision = asyncio.run(_read_revision(database_url, CORE_VERSION_TABLE))
    except Exception as exc:
        raise ExtensionMigrationError(
            f"{who}: could not read the database's core revision: {exc}"
        ) from exc
    if core_revision is None:
        raise ExtensionMigrationError(
            f"{who}: the database has no single {CORE_VERSION_TABLE} row; "
            "run the core migrations first"
        )
    try:
        reached = _core_reaches(core_revision, migrations.requires_core, core_dir)
    except Exception as exc:
        raise ExtensionMigrationError(
            f"{who}: the database is at core migration {core_revision}, which this server "
            f"build does not know: {exc}"
        ) from exc
    if not reached:
        raise ExtensionMigrationError(
            f"{who} builds on core migration {migrations.requires_core}, and the database "
            f"(at {core_revision}) has not reached it. Install the server build the "
            "extension was made for, run `tamtree db upgrade` again, or pass --core-only "
            "to leave the extension's tables alone."
        )

    config = Config()
    config.set_main_option("script_location", str(migrations.script_location))
    config.set_main_option("sqlalchemy.url", database_url)
    config.set_main_option(VERSION_TABLE_OPTION, migrations.version_table)
    command.upgrade(config, "head")


async def check_extension_revision(
    engine: AsyncEngine, extension: ApplicationExtension | None, *, component: str
) -> None:
    """Warn when the extension's tables are not at the revision its code
    expects. Never fatal, in either process: the core preflight decides whether
    a worker starts, and anything that prevents concluding drift here is a
    warning for the reason it is there.
    """
    if extension is None or os.environ.get(SKIP_ENV_VAR):
        return
    try:
        migrations = extension.migrations()
        if migrations is None:
            return
        validate_extension_migrations(extension.name, migrations)
        heads = extension_heads(migrations)
    except Exception as exc:
        logger.warning(
            "%s: could not read application extension %s's migrations (%s); skipping its preflight",
            component,
            extension.name,
            exc,
        )
        return
    if len(heads) != 1:
        logger.warning(
            "%s: application extension %s's migrations have %d heads, skipping its preflight",
            component,
            extension.name,
            len(heads),
        )
        return
    try:
        actual = await _database_revision(engine, migrations.version_table)
    except Exception as exc:
        logger.warning(
            "%s: could not read %s (%s). If application extension %s's migrations were "
            "never applied, run `uv run tamtree db upgrade` and restart",
            component,
            migrations.version_table,
            exc,
            extension.name,
        )
        return
    if actual == heads[0]:
        return
    logger.warning(
        "%s: application extension %s's tables are at migration %s but this build expects "
        "%s; run `uv run tamtree db upgrade` and restart",
        component,
        extension.name,
        actual or "none",
        heads[0],
    )
