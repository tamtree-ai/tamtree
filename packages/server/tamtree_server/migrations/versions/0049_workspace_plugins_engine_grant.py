"""workspace_plugins: the SELECT the worker role lacked.

`PostgresPluginGate.disabled_plugins` (§17.8) is read once per step by the
Temporal worker so an in-flight run stops using a node whose plugin was turned
off mid-run. That worker connects as `tamtree_engine` (§10.1), but 0012 only
granted CRUD on `workspace_plugins` to `tamtree_app` — so `run_node` failed
with `permission denied for table workspace_plugins`. Grant the worker role the
single-column read the gate needs; write DML stays app-only (admin toggles the
plugin through the API). The read runs under the same RLS tenant context as
every other engine query, so tenant isolation is unchanged.
"""

from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON workspace_plugins TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON workspace_plugins FROM tamtree_engine")
