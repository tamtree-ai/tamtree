"""WM1/WM8 workspace selection: remember each user's last-used workspace.

Login lands a multi-workspace user in the workspace they last used (else their
oldest membership), and the switch endpoint records the target here. The column
is nullable and `ON DELETE SET NULL`: a fresh account has no last-used
workspace yet, and phase-3 workspace deletion must never strand a dangling
landing pointer (the row survives, the pointer simply clears).

**No grant changes.** `users` is grants-only (not in `0001`'s
`TENANT_SCOPED_TABLES`), and the app role already UPDATEs `users` today — the
password rehash-on-login and the `token_version` revocation bumps both write
this table — so the existing table-level UPDATE grant covers the new column. No
index: the pointer is only ever read via the user's own row (by primary key on
the login/switch path).
"""

from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE users ADD COLUMN last_workspace_id uuid NULL"
        " REFERENCES workspaces(id) ON DELETE SET NULL"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP COLUMN last_workspace_id")
