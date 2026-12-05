"""Engine factory and the §10.3 tenant session scope.

Every request/activity session must run its queries inside a transaction that
has `app.workspace_id` set locally — the RLS `tenant_isolation` policy filters
on it. `SET LOCAL` is transaction-scoped, so the setting is applied at
transaction begin (not at pool checkout, where it would not survive the
implicit BEGIN); `set_config(..., is_local => true)` is the bind-parameter-safe
spelling of `SET LOCAL`.
"""

import logging
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from tamtree_server.db.tenant import set_tenant

logger = logging.getLogger("tamtree.db")


def create_engine(
    database_url: str,
    *,
    pool_size: int = 5,
    max_overflow: int = 10,
    pool_timeout_s: float = 30,
    server_settings: Mapping[str, str] | None = None,
) -> AsyncEngine:
    """R2 (architecture review F2): the pool is sized on purpose, not by
    SQLAlchemy's defaults (which these defaults equal). The serving processes
    pass `Settings.db_pool_*`; the worker's activity concurrency defaults from
    the same numbers (`Settings.worker_activity_concurrency`), so the two are
    never set apart by accident.

    `server_settings` are Postgres settings every connection of the pool
    starts with (`Settings.db_session_settings`: statement and
    idle-in-transaction timeouts, JIT). They are startup parameters, so they
    hold for the whole session and a transaction can still override one with
    `SET LOCAL`. Only the asyncpg driver takes them; any other driver is
    refused rather than silently running without the guardrails."""
    connect_args: dict[str, object] = {}
    if server_settings:
        if make_url(database_url).get_driver_name() != "asyncpg":
            raise ValueError("server_settings need a postgresql+asyncpg:// URL")
        connect_args["server_settings"] = dict(server_settings)
    return create_async_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_timeout=pool_timeout_s,
        connect_args=connect_args,
    )


async def require_non_superuser(engine: AsyncEngine, *, component: str, env: str) -> None:
    """SEC-C1 boot guard (§10.1): refuse to serve requests as a role that
    bypasses Row-Level Security. A superuser or ``BYPASSRLS`` role makes the
    whole RLS tenant-isolation layer inert — the exact regression that shipped
    once (the runtime connected as the `tamtree` superuser). Mirrors the SEC-A3
    boot-refusal pattern: hard-fail in prod, warn loudly elsewhere so dev/CI on
    a single superuser still boots. No-op if the runtime engine is unreachable
    (dev before `make infra`); the caller already treats boot DB access as
    best-effort."""
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
            )
        ).one()
    if not (row.rolsuper or row.rolbypassrls):
        return
    message = (
        f"the {component} connects to Postgres as a role that bypasses RLS "
        f"(rolsuper={row.rolsuper}, rolbypassrls={row.rolbypassrls}); tenant "
        f"isolation would have no database backstop. Point its runtime URL at a "
        f"NOBYPASSRLS role (tamtree_app / tamtree_engine) — see deploy/ (SEC-C1)."
    )
    if env == "prod":
        raise RuntimeError(message)
    logger.warning("%s — allowed only because TAMTREE_ENV=%s", message, env)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@asynccontextmanager
async def workspace_session(
    factory: async_sessionmaker[AsyncSession], workspace_id: str
) -> AsyncIterator[AsyncSession]:
    """Yield a session whose transaction carries `app.workspace_id = workspace_id`."""
    async with factory() as session, session.begin():
        await set_tenant(session, workspace_id)
        yield session
