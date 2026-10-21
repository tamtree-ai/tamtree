"""`runs.replay_of_run_id` / `replay_scope` / `replay_step`: a run's lineage.

Step Workbench 1.3. "Continue from here" and `/v1/runs/{id}/replay` start a
new run whose earlier steps take a past run's recorded outputs. Nothing on the
new run said which run that was, so the runs panel could not say "from run
#418", and a builder could not tell a replay from a fresh test run.

`replay_of_run_id` is a plain uuid, not a foreign key: the source run may be
deleted by retention while its replays are still worth reading, and a dangling
id that says "from a run that no longer exists" is the honest answer then.
`replay_scope` is `step` or `from` (the `RunOptions.scope` the run used) and
`replay_step` the node it started at. Existing rows stay NULL.

Grants: the columns ride the table's existing grants (the API inserts runs,
the engine reads them).
"""

from alembic import op

revision = "1791205000"
down_revision = "1791200000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE runs ADD COLUMN replay_of_run_id uuid")
    op.execute("ALTER TABLE runs ADD COLUMN replay_scope text")
    op.execute("ALTER TABLE runs ADD COLUMN replay_step text")
    op.execute(
        "ALTER TABLE runs ADD CONSTRAINT runs_replay_scope_check"
        " CHECK (replay_scope IS NULL OR replay_scope IN ('step', 'from'))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE runs DROP CONSTRAINT runs_replay_scope_check")
    op.execute("ALTER TABLE runs DROP COLUMN replay_step")
    op.execute("ALTER TABLE runs DROP COLUMN replay_scope")
    op.execute("ALTER TABLE runs DROP COLUMN replay_of_run_id")
