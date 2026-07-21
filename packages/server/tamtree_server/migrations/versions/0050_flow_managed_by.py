"""DP-B/B4 `managed_by: code`: record a flow's provenance.

A flow compiled from a code project (`tamtree compile` → `tamtree push`) is
code-managed — the repo is its source of truth (Terraform/IaC discipline). The
column lets the studio warn and require an explicit override before hand-edits,
and a push re-stamps it. Nullable: every existing flow (studio-authored) stays
`NULL` (= studio-managed), and the value is only ever `'code'` today.

**Grant:** the engine role holds table-level DML on `flows` (0002), so its writes
already cover the new column. The app role's flow UPDATE is *column-scoped*
(0037: `draft_definition, flow_type, task_queue`) — Git-sync import (`push`) runs
as the app role and stamps `managed_by`, so extend that grant to the new column.
No index: `managed_by` is only read alongside the flow row it belongs to.
"""

from alembic import op

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE flows ADD COLUMN managed_by text NULL CHECK (managed_by IN ('code'))"
    )
    op.execute("GRANT UPDATE (managed_by) ON flows TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (managed_by) ON flows FROM tamtree_app")
    op.execute("ALTER TABLE flows DROP COLUMN managed_by")
