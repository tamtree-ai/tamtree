"""P6.2 (D-K7): a place for "this ingest worked, but not the way you asked".

`kb_documents.error` already carries the reason a document is in `error`, and
that is the wrong channel for this: a DOM selector that matched nothing does not
fail the ingest, it silently changes what got indexed. The document ends `ready`
with a full page of navigation chrome in it, and today nothing anywhere says so.

One nullable-free `text NOT NULL DEFAULT ''` (BC2), where `''` means "nothing to
say". Cleared and rewritten by each ingest rather than accumulated, for the same
reason `error` is: it describes the current state of the document, not its
history.

The alternative considered and rejected was stuffing the warning into the
document's `source_config` echo. `source_config` is *input* — what the user
asked for — and writing an outcome into it makes a re-ingest's config no longer
the config that was configured. A column that renders is simpler than a
convention that has to be remembered.
"""

from alembic import op

revision = "0076"
down_revision = "0075"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE kb_documents ADD COLUMN warning text NOT NULL DEFAULT ''")


def downgrade() -> None:
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS warning")
