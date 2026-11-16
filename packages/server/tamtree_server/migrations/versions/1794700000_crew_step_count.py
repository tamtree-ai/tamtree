"""run-detail-usefulness C4: a crew run's step count, as its step tree counts it.

Decision 3: a crew's step is a row of its step tree: each model call, each
delegation, each tool call. `step_count` on the runs list counted `run_steps`
rows, which for a crew are one usage row per agent, so the list said 5 over a
tree of 8. The tree's rows come from the trace (`run_events`), and the trace is
pruned by retention, so the count is stored on the run when its terminal event
is written (`PersistentRunEventSink`) rather than counted at read time.

Nullable: a workflow run has none (its steps are its rows), and so does a crew
run whose trace is gone. Backfilled here for finished crew runs that still have
a trace.
"""

from alembic import op

revision = "1794700000"
down_revision = "1794600000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE runs ADD COLUMN crew_step_count INTEGER")
    op.execute(
        "UPDATE runs r SET crew_step_count = counted.n"
        " FROM (SELECT e.run_id, count(*) AS n FROM run_events e"
        "  WHERE e.event IN ('llm_call', 'act') GROUP BY e.run_id) counted,"
        " flows f"
        " WHERE counted.run_id = r.id AND f.id = r.flow_id AND f.flow_type = 'crew'"
        " AND r.status IN ('succeeded', 'failed', 'cancelled')"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE runs DROP COLUMN crew_step_count")
