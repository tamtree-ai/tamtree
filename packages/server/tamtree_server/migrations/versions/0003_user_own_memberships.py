"""P2.2 session auth: a user may always read their own membership rows.

`workspace_memberships` is FORCE-RLS'd by workspace (0001), but login has to
answer "which workspace does this user belong to" *before* any workspace
context exists. Policies OR together, so this adds a SELECT-only path scoped
by `app.user_id` — set per-transaction by the auth routes only. With neither
setting present the table still reads as 0 rows (the P0.5 acceptance
behavior is unchanged).
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE POLICY user_own_memberships ON workspace_memberships FOR SELECT USING "
        "(user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)"
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS user_own_memberships ON workspace_memberships")
