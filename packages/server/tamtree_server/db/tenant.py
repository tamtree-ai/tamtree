"""The one place a transaction learns its tenant (§10.3, R4).

Row-Level Security reads `current_setting('app.workspace_id', true)`, so tenant
isolation rests on one statement at the start of every transaction. That
statement used to be written out at each call site (35 private `_tx` helpers
and ~150 inline copies). It now lives here, and
`tests/test_tenant_tx_single_home.py` fails if `set_config('app.` appears in
`tamtree_server` anywhere outside `db/`.

Why one home matters: anything a transaction must carry (the acting user for
the ACL policies, a statement timeout, a trace attribute) becomes a one-file
change instead of a 167-site one. And a missed copy fails quietly, as an empty
list, because the policies read the setting with `missing_ok`.

Every setting is transaction-local (`is_local = true`): it ends with the
transaction, so a pooled connection never carries one tenant into the next.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession

__all__ = ["APP_SETTINGS", "set_app_setting", "set_tenant", "tenant_tx"]

#: The `app.*` settings a policy or trigger reads. A name outside this set is
#: a typo that would otherwise set something nothing reads.
APP_SETTINGS = frozenset(
    {
        "workspace_id",  # every tenant policy
        "user_id",  # per-user rows (memberships, profile, ACL grants)
        "widget_id",  # a public widget's own config row
        "webhook_path",  # webhook trigger lookup before the workspace is known
        "webhook_capture_token",  # webhook capture sessions
        "resume_token_hash",  # an approval resume link before the workspace is known
    }
)

_SET_TENANT = text("SELECT set_config('app.workspace_id', :ws, true)")
_SET_TENANT_AND_USER = text(
    "SELECT set_config('app.workspace_id', :ws, true), set_config('app.user_id', :user, true)"
)
_SET_ONE = text("SELECT set_config(:name, :value, true)")


async def set_tenant(
    conn: AsyncConnection | AsyncSession, workspace_id: str, *, user_id: str | None = None
) -> None:
    """Scope the open transaction on `conn` to `workspace_id` (and, if given,
    the acting `user_id`) for the rest of the transaction."""
    if user_id is None:
        await conn.execute(_SET_TENANT, {"ws": workspace_id})
    else:
        await conn.execute(_SET_TENANT_AND_USER, {"ws": workspace_id, "user": user_id})


async def set_app_setting(conn: AsyncConnection | AsyncSession, name: str, value: str) -> None:
    """Set one transaction-local `app.<name>` that a policy reads before (or
    instead of) the workspace being known: a webhook path, a widget id, a
    resume-token hash, the acting user."""
    if name not in APP_SETTINGS:
        raise ValueError(f"app.{name} is not a setting any policy reads")
    await conn.execute(_SET_ONE, {"name": f"app.{name}", "value": value})


@asynccontextmanager
async def tenant_tx(
    engine: AsyncEngine, workspace_id: str, *, user_id: str | None = None
) -> AsyncIterator[AsyncConnection]:
    """One transaction on `engine`, scoped to `workspace_id` before the caller
    runs anything in it. Commits on clean exit, rolls back on an exception."""
    async with engine.begin() as conn:
        await set_tenant(conn, workspace_id, user_id=user_id)
        yield conn
