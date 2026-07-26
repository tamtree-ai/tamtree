"""DP-G/G8 — `IngestContext` v2 needs two columns to be real.

`report_stage` and `emit_child` are contract methods, not conveniences, so they
have to land somewhere durable rather than be no-ops a source cannot tell apart
from a working implementation.

- **`ingest_stage`** is where a long fetch says how far it has got. The knowledge
  stack polls it for live progress (knowledge-rag D-K6 reads this column; this
  migration is what creates it). Empty string, never NULL, so a reader never has
  to special-case "not yet reported".
- **`parent_document_id`** is the discovery pattern: one parent document, one
  child per remote object. `ON DELETE CASCADE` because a child has no meaning
  without its parent — dropping the parent must not leave orphaned rows the
  pruning pass would have to find.

The partial unique index is what makes `emit_child` idempotent. A re-fetch that
sees the same remote object must *update* that child, not add a second one, and
the identity of a remote object is its URI within its parent. Partial, so the
constraint applies to children only: two top-level documents in a KB may share a
URI (the same file uploaded twice is two documents), and forcing uniqueness on
them would break an existing, legitimate case.
"""

from alembic import op

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE kb_documents ADD COLUMN ingest_stage text NOT NULL DEFAULT ''")
    op.execute(
        "ALTER TABLE kb_documents ADD COLUMN parent_document_id uuid NULL "
        "REFERENCES kb_documents(id) ON DELETE CASCADE"
    )
    op.execute(
        "CREATE INDEX kb_documents_parent_document_id_idx ON kb_documents (parent_document_id)"
        " WHERE parent_document_id IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX kb_documents_child_uri_key ON kb_documents"
        " (workspace_id, kb_id, parent_document_id, uri)"
        " WHERE parent_document_id IS NOT NULL"
    )
    # No new GRANTs: 0013 already gives tamtree_engine / tamtree_ai UPDATE and
    # INSERT on kb_documents, which is what the ingest worker writes through.


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS kb_documents_child_uri_key")
    op.execute("DROP INDEX IF EXISTS kb_documents_parent_document_id_idx")
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS parent_document_id")
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS ingest_stage")
