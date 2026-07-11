"""P9.5 SEC-G1/SEC-H1: instance-level audit events.

The boot-time plugin inventory (SEC-G1) is a property of the *instance* —
the plugins in the image apply to every workspace — so pinning its audit row
to any one tenant would be dishonest. `audit_log.workspace_id` becomes
nullable: a NULL workspace marks an instance-level event. The 0024
`tenant_isolation` policy already hides NULL rows from every tenant-scoped
read (`NULL = <ws>` is never true), so instance rows are invisible to the
`GET /api/audit` surface by construction; operators read them with a
role that bypasses RLS (psql as the DB owner/superuser). The new
`instance_events` INSERT policy is what lets the boot writer insert a NULL
row at all under FORCE RLS — policies are OR'd, and the tenant policy's
implicit WITH CHECK can never pass for NULL.
"""

from alembic import op

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE audit_log ALTER COLUMN workspace_id DROP NOT NULL")
    op.execute(
        "CREATE POLICY instance_events ON audit_log FOR INSERT WITH CHECK (workspace_id IS NULL)"
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS instance_events ON audit_log")
    op.execute("DELETE FROM audit_log WHERE workspace_id IS NULL")
    op.execute("ALTER TABLE audit_log ALTER COLUMN workspace_id SET NOT NULL")
