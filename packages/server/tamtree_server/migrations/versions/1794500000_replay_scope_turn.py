"""conversation-debugging L1: a crew turn tried on the draft.

"Try on the draft" re-runs one turn of a crew conversation against the
current draft, on a fresh synthetic thread that replays the turns before it
(H1), and shows the old and new replies side by side. The new run records its
source the way a replay does — `replay_of_run_id` is the turn — with
`replay_scope = 'turn'`, which this widens the check to allow.

A `turn` run belongs to no conversation and is scratch work: the studio's run
lists leave it out (decision P2-b), and the turn's inspector finds it by
`replay_of_run_id`. Existing rows are unchanged.
"""

from alembic import op

revision = "1794500000"
down_revision = "1794400000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE runs DROP CONSTRAINT runs_replay_scope_check")
    op.execute(
        "ALTER TABLE runs ADD CONSTRAINT runs_replay_scope_check"
        " CHECK (replay_scope IS NULL OR replay_scope IN ('step', 'from', 'turn'))"
    )


def downgrade() -> None:
    op.execute("DELETE FROM runs WHERE replay_scope = 'turn'")
    op.execute("ALTER TABLE runs DROP CONSTRAINT runs_replay_scope_check")
    op.execute(
        "ALTER TABLE runs ADD CONSTRAINT runs_replay_scope_check"
        " CHECK (replay_scope IS NULL OR replay_scope IN ('step', 'from'))"
    )
