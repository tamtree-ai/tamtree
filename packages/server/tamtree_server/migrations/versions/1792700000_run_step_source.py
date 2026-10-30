"""`run_steps.source` / `source_run_id` / `stale`: where a step's output came from.

resume-plan R6 (D4). A resumed run mixes steps that executed with steps that
stood in for themselves: a past run's recorded output, a test case's mock, a
pin. `origin` says only `executed` or `pinned`, so the run page could not say
"Script: reused from #e8f61d", nor that it was reused although its settings or
input had changed since.

`source` is set on a precompleted row only: `recorded`, `case` or `pinned`.
An executed row leaves it NULL; whether it sent or previewed is already on
`sent.dry_run`. `origin` is unchanged, so `pinned_steps` and every reader of it
keep their meaning. `source_run_id` is the run a `recorded` output came from, a
plain uuid like `runs.replay_of_run_id` (retention may delete that run).
`stale` marks an output reused although the step or its input differed from
that run. Existing rows read as NULL / false. The engine's whole-table grant on
`run_steps` covers the columns.
"""

from alembic import op

revision = "1792700000"
down_revision = "1792600000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE run_steps ADD COLUMN source text")
    op.execute(
        "ALTER TABLE run_steps ADD CONSTRAINT run_steps_source_check"
        " CHECK (source IS NULL OR source IN ('recorded', 'case', 'pinned'))"
    )
    op.execute("ALTER TABLE run_steps ADD COLUMN source_run_id uuid")
    op.execute("ALTER TABLE run_steps ADD COLUMN stale boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS stale")
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS source_run_id")
    op.execute("ALTER TABLE run_steps DROP CONSTRAINT IF EXISTS run_steps_source_check")
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS source")
