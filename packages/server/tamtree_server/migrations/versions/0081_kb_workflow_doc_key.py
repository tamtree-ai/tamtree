"""P9.1 (D-K11) — `doc_key` idempotency for workflow-written documents.

`tamtree.knowledge_upsert` addresses a document by a caller-chosen `doc_key`:
the same key upserted twice must *replace* that document's chunks, which is what
makes a pipeline safe to put on a schedule. Without a constraint that identity
lives only in the service's read-then-write, and two overlapping runs of the same
workflow each find nothing and each insert — one key, two documents, retrieval
returning both. It is a race, so it would not appear in a test and would appear
in production.

This index is that identity, so the write becomes one `ON CONFLICT … DO UPDATE`
and concurrency is Postgres's problem rather than a lock we would have to invent.

**Partial, and on an expression.** Partial because `source_kind = 'workflow'` is
the only kind that has a `doc_key` at all — an uploaded or crawled document has
no such field, and `source_config->>'doc_key'` is NULL for every one of them, so
including them would be an index over nothing that still costs every ingest a
write. On an expression because the key lives inside the existing `source_config`
jsonb: a dedicated column would be a fifth provenance field on a table that
already carries four (`ingest_stage`, `parent_document_id`, `source_version`,
`warning`), for a value only one source kind ever sets.

Additive (BC2): a new index, no column, no data rewritten. No new GRANTs — 0013
already gives `tamtree_engine` INSERT and UPDATE on `kb_documents`, which is what
the worker writes through.
"""

from alembic import op

revision = "0081"
down_revision = "0080"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE UNIQUE INDEX kb_documents_workflow_doc_key_key ON kb_documents"
        " (workspace_id, kb_id, (source_config->>'doc_key'))"
        " WHERE source_kind = 'workflow'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS kb_documents_workflow_doc_key_key")
