"""`run_steps.origin`: whether a step executed or replayed pinned data.

A pinned step never runs — `_precomplete_pinned` writes its pinned items as
the output doc and records an ordinary `succeeded` row with no cost. Nothing on
the row said so, so a run replaying pins read `free` next to steps that had cost
real money in the run the pins came from (run `01a0d34d`,
`changes/2026-09-25-metered-spend-contract`).

Every existing row defaults to `executed`. Pinned rows written before this
cannot be told apart reliably, so no backfill is attempted.
"""

from alembic import op

revision = "1789820000"
down_revision = "1789735243"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE run_steps ADD COLUMN origin text NOT NULL DEFAULT 'executed'")
    op.execute(
        "ALTER TABLE run_steps ADD CONSTRAINT run_steps_origin_check"
        " CHECK (origin IN ('executed', 'pinned'))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE run_steps DROP CONSTRAINT run_steps_origin_check")
    op.execute("ALTER TABLE run_steps DROP COLUMN origin")
