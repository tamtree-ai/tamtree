"""D16 batch 4 — `release_channel`: which agent build this workspace gets first.

Pipeline A stage 8 rolls a new agent digest by telling the control plane to
converge on it, and the plan's rule for hosted is canary-by-workspace: a labeled
set gets the new agent, and the rest follow only after it has been healthy there
for a soak window. This column is that label.

**Desired state, not observed.** It sits with `cpu_millis` and
`idle_gc_seconds` on the admin's side of the table, so `tamtree_app` writes it
and `tamtree_engine` — the reconciler — only reads. That division is the one the
table was designed around and the reason the reconciler cannot move a workspace
between channels to make its own job easier.

Two values and a CHECK, for the same reason `status` is text with a CHECK: every
reader treats anything it does not recognise as `stable`, which is the
conservative half of the pair. A third channel later is one `DROP/ADD
CONSTRAINT`.

**Why the pacing is not in this column.** The soak — "the digest has been
healthy on the canary fleet for N hours" — is computed by the reconciler from
`status`, `image_digest` and `status_since`, which it already reads. Recording a
"promoted at" timestamp here would be a second statement of a fact the ledger
already carries, and the two would disagree the first time a canary was rolled
back.
"""

from alembic import op

revision = "1787778260"
down_revision = "1787691860"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE workspace_runtimes ADD COLUMN release_channel text NOT NULL DEFAULT 'stable'"
    )
    op.execute(
        "ALTER TABLE workspace_runtimes ADD CONSTRAINT workspace_runtimes_channel_check"
        " CHECK (release_channel IN ('stable', 'canary'))"
    )
    # The canary fleet is read as a set every time a promotion is in flight, and
    # it is a handful of rows in a table of thousands. Partial, because the
    # steady state is `stable` and an index over that half would be the table.
    op.execute(
        "CREATE INDEX workspace_runtimes_canary_idx ON workspace_runtimes (workspace_id)"
        " WHERE release_channel = 'canary'"
    )
    # No new GRANT: `tamtree_app` already holds UPDATE on the whole row, and the
    # engine's column-scoped grant deliberately does not list this one.


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS workspace_runtimes_canary_idx")
    op.execute(
        "ALTER TABLE workspace_runtimes DROP CONSTRAINT IF EXISTS workspace_runtimes_channel_check"
    )
    op.execute("ALTER TABLE workspace_runtimes DROP COLUMN IF EXISTS release_channel")
