"""SEC-C1 follow-up: give `tamtree_engine` the writes the worker actually performs.

Two `InsufficientPrivilegeError`s on a plain `make worker` against a dev box
running the non-owner role split — both the same shape as 0053: §10.1 assigned a
table to a role that no process runs as, or granted verbs that the statement
needs more of.

**`idempotency_keys` (0011).** §10.1 files this under the *ai* package and 0011
granted it to `tamtree_ai` + `tamtree_app`. But there is no ai process: the AI
harness runs **inside the worker**, so `tool_runtime.execute` reaches
`PostgresIdempotencyStore` on the worker's engine, i.e. as `tamtree_engine` —
and `provision-roles` never mints a login for `tamtree_ai` at all (Compose,
Helm and `make worker` all point the worker at `TAMTREE_ENGINE_DATABASE_URL`).
Every side-effecting tool call therefore failed its dedup lookup and took the
activity down with it. The grant follows the store's two statements: the `get`
SELECT and the `put` upsert. No DELETE — nothing in the worker path expires
keys; `expires_at` is filtered on read.

**`plugin_set_boot_reports` (0055).** 0055 deliberately withheld SELECT from the
engine ("a worker must not make decisions from it, only report facts") and
granted INSERT + UPDATE for the boot upsert. Postgres does not allow that
combination: `INSERT ... ON CONFLICT (component) DO UPDATE` reads the target
relation to arbitrate the conflict, so it requires table-level SELECT — a
column-scoped `SELECT (component)` is not enough (the check is made against the
relation before any column ACL). Without it the worker's boot report was dropped
on every start, which is exactly the signal DP-H/H11 exists to produce, so a
worker running a divergent plugin set looked identical to one that had never
booted.

The withheld read that mattered is still withheld: `plugin_set_revisions`, the
operator's *desired* state, remains app-role-only. The engine can now see the
two boot-report rows — facts components wrote about themselves — and nothing
else.
"""

from alembic import op

revision = "0057"
down_revision = "0056"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT, INSERT, UPDATE ON idempotency_keys TO tamtree_engine")
    op.execute("GRANT SELECT ON plugin_set_boot_reports TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON plugin_set_boot_reports FROM tamtree_engine")
    op.execute("REVOKE SELECT, INSERT, UPDATE ON idempotency_keys FROM tamtree_engine")
