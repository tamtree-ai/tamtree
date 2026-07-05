"""Engine factory and the §10.3 tenant session scope.

Every request/activity session must run its queries inside a transaction that
has `app.workspace_id` set locally — the RLS `tenant_isolation` policy filters
on it. `SET LOCAL` is transaction-scoped, so the setting is applied at
transaction begin (not at pool checkout, where it would not survive the
implicit BEGIN); `set_config(..., is_local => true)` is the bind-parameter-safe
spelling of `SET LOCAL`.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(database_url, pool_pre_ping=True)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@asynccontextmanager
async def workspace_session(
    factory: async_sessionmaker[AsyncSession], workspace_id: str
) -> AsyncIterator[AsyncSession]:
    """Yield a session whose transaction carries `app.workspace_id = workspace_id`."""
    async with factory() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield session
