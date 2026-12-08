"""Reserved revision: intentionally empty.

Kept so the chain stays linear (`0063` -> `0064` -> `0065`); a landed
revision's id, filename and parent are frozen (`check_migrations_append_only`).
"""

revision = "0064"
down_revision = "0063"
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
