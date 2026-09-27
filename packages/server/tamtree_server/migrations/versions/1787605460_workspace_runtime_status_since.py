"""D16 batch 3 — the reconciler's two missing privileges: when a status began,
and the right to remove a row it has finished tearing down.

`workspace_runtimes` landed with the ledger's columns but with nothing writing
them; the reconciler (`app_runtime_reconciler.py`) is that writer, and running it
turned up two gaps the table could not answer.

**`status_since`.** `updated_at` moves on every tick, so it cannot say how long
a runtime has been stuck. Without that, `failed` — a state the CHECK constraint
declares — is a state nothing can ever produce, because "provisioning has not
succeeded for long enough that someone should look" is unaskable. It is a
separate column rather than a reinterpretation of `updated_at` because the two
answer different questions and a reader that confuses them gets a plausible
wrong number rather than an error.

**DELETE for `tamtree_engine`.** The original grant gave the engine role a
column-scoped UPDATE and nothing more, on the principle that the reconciler
observes and the admin surface decides. Deprovisioning breaks the symmetry: the
admin surface asks for the release by marking the row `deprovisioning`, but only
the reconciler knows the pod is actually gone — and "no row" has to keep meaning
"nothing is running for this tenant" (see 1787519060). Leaving the delete to the
API would mean either the API deleting a row while the pod still runs, or a
tombstone status that every reader must then learn to ignore. The narrower grant
is the one that describes the actual division of knowledge.
"""

from alembic import op

revision = "1787605460"
down_revision = "1787519060"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE workspace_runtimes
          ADD COLUMN status_since timestamptz NOT NULL DEFAULT now()
        """
    )
    # Backfill is the default for existing rows: every row that predates this
    # column was written by hand or by the admin surface within this branch's
    # lifetime, and `now()` is a truthful "we started counting here" rather than
    # a fabricated history.
    op.execute("GRANT UPDATE (status_since) ON workspace_runtimes TO tamtree_engine")
    op.execute("GRANT DELETE ON workspace_runtimes TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE DELETE ON workspace_runtimes FROM tamtree_engine")
    op.execute("ALTER TABLE workspace_runtimes DROP COLUMN IF EXISTS status_since")
