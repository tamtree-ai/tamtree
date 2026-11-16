""" "Agents may run code" is on by default (planning `2026-11-11-code-execution-independent`, D2).

Code execution is built into the app (ADR 0026), so `code_run` works out of the
box. The workspace switch stays as an admin's off-switch, but now defaults to
true, and every existing workspace is switched on. On 2026-11-11 no workspace on
the hosted instance had ever changed the switch (no `workspace.update` audit row
names it), so every `false` was the old default, not a choice.

Downgrade restores the old default only. It cannot tell which workspaces were
switched on here, so it leaves the values as they are.
"""

from alembic import op

revision = "1793700000"
down_revision = "1793600000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE workspaces ALTER COLUMN agents_may_run_code SET DEFAULT true")
    op.execute("UPDATE workspaces SET agents_may_run_code = true WHERE NOT agents_may_run_code")


def downgrade() -> None:
    op.execute("ALTER TABLE workspaces ALTER COLUMN agents_may_run_code SET DEFAULT false")
