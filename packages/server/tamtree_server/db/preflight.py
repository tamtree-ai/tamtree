"""D-E5 — the worker refuses to boot against a schema it was not built for.

The motivating incident was an unapplied migration: the code queried a column
the local database did not have, and the fault surfaced one tenant run at a
time as an opaque failure. The activity error boundary now classifies that as
`platform.schema_drift` and reports it — but classifying a fault well is a
consolation prize next to not having it.

A worker that starts is a worker whose queries can run. So before it polls any
task queue, it compares the database's `alembic_version` against the head
revision packaged with the code and exits with one line naming both and the
remedy. That converts the whole `platform.schema_drift` class from "N tenant
runs fail confusingly over the next hour" into "the deploy did not start".

The boundary stays the net for drift that appears while a worker is *up* — a
migration applied mid-flight, a partial deploy — which the preflight cannot
see by construction.

Asymmetry with the API server is deliberate (pinned default, T2.5): the worker
exits, the API warns. A worker executing tenant runs against the wrong schema
corrupts state; an API that can still serve reads while a migration is in
flight is the difference between a rolling deploy and an outage.
"""

import logging
import os
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from tamtree_server.db._heads import HEADS

__all__ = [
    "SKIP_ENV_VAR",
    "SchemaDriftError",
    "check_schema_revision",
    "head_revision",
    "packaged_heads",
]

logger = logging.getLogger("tamtree.db")

#: Escape hatch for deliberately-skewed local work — writing a migration, or
#: bisecting against an old database. Never set in a deployment.
SKIP_ENV_VAR = "TAMTREE_SKIP_SCHEMA_CHECK"

_MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


class SchemaDriftError(RuntimeError):
    """The database is not at the revision this code was built against."""


def packaged_heads(migrations_dir: Path | None = None) -> tuple[str, ...] | None:
    """Every head of the packaged migration chain, or None if the scripts cannot
    be read at all — a syntax error, a missing directory, duplicate revision ids.

    The two failures are worth telling apart, which is why this exists next to
    `head_revision`: "read fine, two heads" is an unmerged migration branch a
    developer can fix in one line, while None is "cannot conclude anything".
    The preflight treats both as reasons to stand down; `tamtree db upgrade`
    treats the first as an error worth naming (T3).

    alembic is imported here, not at module level: this reads the scripts, and
    only `tamtree db upgrade`, the heads generator and the tests need that. A
    booting role reads the generated `_heads.HEADS` instead (MO5).
    """
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config()
    config.set_main_option("script_location", str(migrations_dir or _MIGRATIONS_DIR))
    try:
        return tuple(ScriptDirectory.from_config(config).get_heads())
    except Exception:
        logger.warning("could not read the packaged migration scripts", exc_info=True)
        return None


def head_revision(migrations_dir: Path | None = None) -> str | None:
    """The head revision packaged with this code, or None if it cannot be read.

    Unreadable means "cannot conclude drift", which must never be grounds for
    refusing to boot — a preflight that fails closed on its own bug is worse
    than the drift it guards against.

    With no `migrations_dir` this is the generated `_heads.HEADS`, so a booting
    role never loads alembic (MO5). A directory, given explicitly, is read.
    """
    if migrations_dir is None:
        heads: tuple[str, ...] | None = HEADS
    else:
        heads = packaged_heads(migrations_dir)
    if heads is None:
        return None
    if len(heads) != 1:
        # Multiple heads means an unmerged migration branch; that is a repo
        # problem to fix, not a reason to hold a deploy hostage.
        logger.warning("migrations have %d heads, skipping the schema preflight", len(heads))
        return None
    return heads[0]


async def _database_revision(engine: AsyncEngine, table: str = "alembic_version") -> str | None:
    """The single revision in `table`, or None. `table` is the core's version
    table or an application extension's, already checked to be a plain name."""
    async with engine.connect() as conn:
        rows = (await conn.execute(text(f"SELECT version_num FROM {table}"))).scalars().all()
    if len(rows) != 1:
        return None
    return str(rows[0])


async def check_schema_revision(
    engine: AsyncEngine,
    *,
    component: str,
    fatal: bool,
    migrations_dir: Path | None = None,
) -> None:
    """Compare the database's revision to the code's head.

    Raises `SchemaDriftError` on a mismatch when `fatal`, else logs one
    warning. Anything that prevents *concluding* a mismatch — an unreachable
    database, an unreadable migration tree, a missing `alembic_version` — is a
    warning either way: the caller's next query will fail loudly on its own,
    and a preflight that cannot tell must not be the thing that stops a deploy.
    """
    if os.environ.get(SKIP_ENV_VAR):
        logger.warning(
            "%s: schema preflight skipped by %s — the database may not match this code",
            component,
            SKIP_ENV_VAR,
        )
        return

    expected = head_revision(migrations_dir)
    if expected is None:
        return

    try:
        actual = await _database_revision(engine)
    except Exception as exc:
        logger.warning(
            "%s: could not read alembic_version (%s); skipping preflight", component, exc
        )
        return

    if actual == expected:
        return

    remedy = "run `uv run tamtree db upgrade` and restart"
    if actual is None:
        message = (
            f"the {component}'s database has no single alembic_version row, so its schema "
            f"cannot be confirmed to match this build (expected {expected}); {remedy}"
        )
    else:
        message = (
            f"the {component}'s database is at migration {actual} but this build expects "
            f"{expected}. Queries against the missing schema would fail one tenant run at a "
            f"time (D-E5); {remedy}. Set {SKIP_ENV_VAR}=1 to start anyway."
        )
    if fatal:
        raise SchemaDriftError(message)
    logger.warning("%s", message)
