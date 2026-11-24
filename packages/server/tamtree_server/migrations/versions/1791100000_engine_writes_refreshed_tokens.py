"""The worker may store an OAuth credential's refreshed tokens.

A step that reads an OAuth credential on the worker refreshes it when the
access token has expired, or when the vendor refused it (SDK 2.5.0), and then
writes the new tokens back. That write ran as `tamtree_engine`, which had
SELECT only on `credentials`, so on a real deployment it failed with
"permission denied for table credentials": first seen on a production deployment in a
YouTube upload step. The tests ran the provider as the app role, which may
write, and so never saw it.

Grants (§10.1): UPDATE on `(data_enc, updated_at)` only. The engine can rewrite
a credential's sealed blob, which it can already read, and nothing else: not its
name, type, workspace or OAuth state, and no INSERT or DELETE. FORCE RLS's
`tenant_isolation` policy still holds the update to the workspace in
`app.workspace_id`.
"""

from alembic import op

revision = "1791100000"
down_revision = "1791000000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT UPDATE (data_enc, updated_at) ON credentials TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (data_enc, updated_at) ON credentials FROM tamtree_engine")
