"""conversation-debugging L3: feedback left in the studio.

`feedback` was end-user feedback only (`POST /v1/runs/{id}/feedback`), and the
Feedback page reads every row as that. L3 lets a builder put a thumb and a
note on a turn while debugging it, in the same table, so the rows have to say
which they are:

- `source`: `end_user` (every existing row, and the default: the `/v1` route)
  or `studio` (`POST /api/runs/{id}/feedback`). Kept beside the author because
  `author_user_id` is nulled when the user is deleted, and a studio row must
  not then read as a user's.
- `author_user_id`: the studio member who left it; NULL for `end_user` rows.

Studio rows never auto-seed an eval case (decision P2-a): a builder saves a
case on purpose. Table-level grants (`0028`) already cover the new columns.
"""

from alembic import op

revision = "1794400000"
down_revision = "1794300000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE feedback ADD COLUMN source text NOT NULL DEFAULT 'end_user'"
        " CONSTRAINT feedback_source_check CHECK (source IN ('end_user', 'studio'))"
    )
    op.execute(
        "ALTER TABLE feedback ADD COLUMN author_user_id uuid"
        " REFERENCES users(id) ON DELETE SET NULL"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE feedback DROP COLUMN IF EXISTS author_user_id")
    op.execute("ALTER TABLE feedback DROP COLUMN IF EXISTS source")
