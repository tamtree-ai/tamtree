"""Fix H11 (0055) — `tamtree_engine` couldn't upsert its own boot report.

`INSERT ... ON CONFLICT (component) DO UPDATE` needs `SELECT` on the target
table to detect the conflict, not just `INSERT`/`UPDATE` — 0055 only granted
the latter two to `tamtree_engine`, so every worker boot failed with
`InsufficientPrivilegeError` (fail-open in `record_plugin_set_boot`, so the
boot itself proceeded, but the report was silently dropped and the rollout
view never saw the worker as converged).

Still scoped to `plugin_set_boot_reports` only: the engine role continues to
have no grant at all on `plugin_set_revisions`, so it still cannot read the
desired state — SEC-H1's "a worker must not make decisions from it, only
report facts" is unaffected by this fix.
"""

from alembic import op

revision = "0067"
down_revision = "0066"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON plugin_set_boot_reports TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON plugin_set_boot_reports FROM tamtree_engine")
