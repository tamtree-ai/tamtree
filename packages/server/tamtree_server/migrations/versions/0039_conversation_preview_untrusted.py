"""P10.11/CW6: an editor-preview untrusted-channel marker on conversations.

`conversations.preview_untrusted` lets the studio test chat run a thread as an
untrusted channel (SEC-F3) without a synthetic end-user identity — the run's
`untrusted_channel` is `end_user_id IS NOT NULL OR preview_untrusted`, so
side-effecting tools route through the §6.8 approval gate exactly as a real
customer channel would. No new grants: `tamtree_engine` already holds
table-level INSERT/UPDATE on `conversations` (0007), and table-level grants
cover new columns.
"""

from alembic import op

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE conversations ADD COLUMN preview_untrusted boolean NOT NULL DEFAULT false"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE conversations DROP COLUMN preview_untrusted")
