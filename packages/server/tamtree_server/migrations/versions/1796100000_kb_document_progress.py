"""A document's ingest progress, for Studio's documents table (knowledge
indexing 4.2).

`ingest_progress` holds what an in-flight ingest has reported about itself:
`started_at` when the pass began, `pieces_done` and `pieces_total` as it
embeds. Studio shows "1,200 / 3,400 passages" from it, and how long a document
has been at it. A jsonb object rather than columns, because it is reported
best-effort by the pipeline and read only for display: nothing filters or
joins on it, and a field added later needs no migration.

Additive: `NOT NULL DEFAULT '{}'`, so the previous release never reads it and
its inserts still succeed.
"""

from alembic import op

revision = "1796100000"
down_revision = "1796000000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE kb_documents ADD COLUMN ingest_progress jsonb NOT NULL DEFAULT '{}'::jsonb"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE kb_documents DROP COLUMN ingest_progress")
