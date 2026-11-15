"""run-detail-usefulness W2: a step's output preview.

The run tree's step rows printed the node type's catalog blurb ("Sets or edits
fields on every item…"), which says what *kind* of step it is and nothing about
what this run's step did. `output_preview` keeps a few fields of the first item
the step produced, capped by `capped_output_preview`, so the row can say what
came out without fetching the output document.

Nullable and unfilled for existing rows: a run recorded before this shipped has
no preview, and the row falls back to the blurb.
"""

from alembic import op

revision = "1794600000"
down_revision = "1794500000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE run_steps ADD COLUMN output_preview JSONB")


def downgrade() -> None:
    op.execute("ALTER TABLE run_steps DROP COLUMN output_preview")
