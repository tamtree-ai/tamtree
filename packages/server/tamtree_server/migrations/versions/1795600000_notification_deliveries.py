"""user-profile follow-up: notification mail, and the record of what was sent.

`notifications.py` emails a member when a run is waiting for their approval, or
when a flow's run fails. `notification_deliveries` holds one row per (member,
notification): the sweep inserts it *before* sending, so two API replicas
sweeping at once never send the same mail twice. A send that fails is marked
`failed` and is not retried; notification mail is best-effort.

`subject_key` names what the mail is about: the `awaiting_human` event's id
for an approval (a run that parks twice asks twice), and `<flow id>:<hour>` for
failures (at most one failure mail per flow per member per hour).

The partial index keeps the sweep's failed-run probe off the full `runs` table;
it is built `CONCURRENTLY` (release-safety rule for `runs`).
"""

from alembic import op

revision = "1795600000"
down_revision = "1795500000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE notification_deliveries (
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          kind text NOT NULL CHECK (kind IN ('approval', 'run_failed')),
          subject_key text NOT NULL,
          run_id uuid,
          status text NOT NULL DEFAULT 'sending'
            CHECK (status IN ('sending', 'sent', 'failed')),
          error text,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (workspace_id, user_id, kind, subject_key)
        )
        """
    )
    op.execute(
        "CREATE INDEX notification_deliveries_created_idx"
        " ON notification_deliveries (workspace_id, created_at)"
    )
    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE notification_deliveries ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE notification_deliveries FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON notification_deliveries USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON notification_deliveries TO tamtree_app")
    # `runs` is large and hot: built CONCURRENTLY, outside the transaction;
    # IF NOT EXISTS lets a retry after an interrupted build finish it.
    with op.get_context().autocommit_block():
        op.execute(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS runs_failed_completed_idx"
            " ON runs (workspace_id, completed_at) WHERE status = 'failed'"
        )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS runs_failed_completed_idx")
    op.execute("DROP TABLE IF EXISTS notification_deliveries")
