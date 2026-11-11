"""Database access for an extension: the request's dependencies, a transaction
scoped to one workspace, and the SQL that makes a new table tenant-isolated.

Every table that holds a workspace's data carries a `workspace_id` column and a
row-level-security policy keyed on the `app.workspace_id` setting, which
`workspace_tx` sets for the length of one transaction. A table without the
policy is readable across workspaces by any runtime role granted on it, so an
extension's migration runs `tenant_table_sql` for every table it creates.
"""

import re

from tamtree_server.deps import IngressDepsDep, V1Deps, base_deps, workspace_tx

__all__ = ["IngressDepsDep", "V1Deps", "base_deps", "tenant_table_sql", "workspace_tx"]

_IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
_PRIVILEGE = re.compile(r"^(SELECT|INSERT|UPDATE|DELETE)(, (SELECT|INSERT|UPDATE|DELETE))*$")

# The runtime roles: the API connects as the first, the workers as the others.
_API_ROLE = "tamtree_app"
_WORKER_ROLES = "tamtree_engine, tamtree_ai"


def tenant_table_sql(
    table: str,
    *,
    api: str = "SELECT, INSERT, UPDATE, DELETE",
    workers: str = "SELECT",
) -> list[str]:
    """The statements that put `table` behind workspace isolation and grant the
    runtime roles on it, for a migration to execute in order after `CREATE
    TABLE`. The table must have a `workspace_id uuid` column.

    `api` and `workers` are privilege lists (`"SELECT, INSERT"`); pass `""` to
    grant a side nothing. The policy is the one every core tenant table carries,
    so `workspace_tx` scopes an extension's tables exactly as it scopes the
    core's.
    """
    if not _IDENTIFIER.fullmatch(table):
        raise ValueError(f"not a plain table name: {table!r}")
    for privileges in (api, workers):
        if privileges and not _PRIVILEGE.fullmatch(privileges):
            raise ValueError(f"not a privilege list: {privileges!r}")
    statements = [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        f"CREATE POLICY tenant_isolation ON {table} USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
    ]
    if api:
        statements.append(f"GRANT {api} ON {table} TO {_API_ROLE}")
    if workers:
        statements.append(f"GRANT {workers} ON {table} TO {_WORKER_ROLES}")
    return statements
