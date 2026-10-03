"""§17.13 step suspension (cloud-functions F2.4): what a Wait node's token needs.

A Wait node "until a webhook is called" is resumed through `resume_tokens`
like any suspended step, with two differences that each need a schema change.

**Its token is sealed**, because `$execution.resume_url` shows the same URL to
an earlier step (the one that sends it) and to the Wait (which waits on it) —
so the worker must be able to open it again. Sealing uses the workspace DEK,
and `EnvelopeCrypto` mints a workspace's first DEK on demand. The engine role
could read DEKs (0006) but not create one, so a workspace that had never
sealed anything could not run a webhook Wait. The worker already holds the root
key and reads every DEK; letting it add the first one grants no new read.
(Decision D-CF12, 2026-09-28.)

**It is minted idempotently** per `(run_id, step_prefix, node_id)`: whichever
of the Wait and the step evaluating `$execution.resume_url` gets there first
creates it, and the other finds it. The partial unique index makes a race
between the two collapse onto one row. `spent` is included, because a
callback can arrive before the Wait is even reached, and the Wait must then
find the spent token rather than mint a second one nobody will call.
"""

from alembic import op

revision = "1790570000"
down_revision = "1790560000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT INSERT ON workspace_keys TO tamtree_engine")
    op.execute(
        "CREATE UNIQUE INDEX resume_tokens_wait_idx"
        " ON resume_tokens (run_id, step_prefix, node_id)"
        " WHERE purpose = 'wait_webhook' AND status IN ('prepared', 'suspended', 'spent')"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS resume_tokens_wait_idx")
    op.execute("REVOKE INSERT ON workspace_keys FROM tamtree_engine")
