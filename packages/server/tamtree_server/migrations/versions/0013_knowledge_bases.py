"""P6.1 knowledge bases (WS3, §17.5): knowledge_bases, kb_documents, kb_chunks.

Retrieval isolation (§7.1): every KB table carries workspace_id + FORCE RLS,
so a `VectorStoreAdapter` that forgets the tenant filter still cannot read
another workspace's chunks — the row-level policy denies it.

Vector column (§17.5): kb_chunks.embedding is a dimensionless pgvector
`vector`, so a single shared table holds KBs whose embedding models emit
different dimensions (fake profile = 8 dims, OpenAI = 1536, ...). Dense
search is exact cosine (`<=>`); a fixed-dimension HNSW ANN index over a
shared dimensionless column isn't expressible, and per-KB index DDL would
need owner privileges the §10.1 worker roles deliberately lack — ANN
indexing lands with the multi-adapter/perf work (P6.3). Keyword search uses
a STORED tsvector generated column with a GIN index (dimension-independent).
"""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

TABLES = ("knowledge_bases", "kb_documents", "kb_chunks")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.execute(
        """
        CREATE TABLE knowledge_bases (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          description text NOT NULL DEFAULT '',
          embed_profile text NOT NULL DEFAULT '',
          embed_dim integer NOT NULL DEFAULT 0,
          chunk_target_tokens integer NOT NULL DEFAULT 800,
          chunk_overlap_pct integer NOT NULL DEFAULT 15,
          retriever_mode text NOT NULL DEFAULT 'hybrid',
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, name)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE kb_documents (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          kb_id uuid NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
          source_kind text NOT NULL,
          source_config jsonb NOT NULL DEFAULT '{}'::jsonb,
          uri text NOT NULL DEFAULT '',
          mime_type text NOT NULL DEFAULT '',
          status text NOT NULL DEFAULT 'pending',
          error text NOT NULL DEFAULT '',
          chunk_count integer NOT NULL DEFAULT 0,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX kb_documents_kb_id_idx ON kb_documents (kb_id)")

    op.execute(
        """
        CREATE TABLE kb_chunks (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          kb_id uuid NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
          document_id uuid NOT NULL REFERENCES kb_documents(id) ON DELETE CASCADE,
          ord integer NOT NULL,
          text text NOT NULL,
          embedding vector,
          metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
          text_search tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX kb_chunks_kb_id_idx ON kb_chunks (kb_id)")
    op.execute("CREATE INDEX kb_chunks_document_id_idx ON kb_chunks (document_id)")
    op.execute("CREATE INDEX kb_chunks_text_search_idx ON kb_chunks USING gin (text_search)")

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    # CRUD surface is the /api studio role; the ingest worker (tamtree_engine /
    # tamtree_ai, §10.1) fills embed_dim, document status, and chunks, and the
    # managed knowledge.search tool reads chunks back.
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON knowledge_bases TO tamtree_app")
    op.execute("GRANT SELECT, UPDATE ON knowledge_bases TO tamtree_engine, tamtree_ai")

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON kb_documents TO tamtree_app")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON kb_documents TO tamtree_engine, tamtree_ai")

    op.execute("GRANT SELECT, DELETE ON kb_chunks TO tamtree_app")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON kb_chunks TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS kb_chunks")
    op.execute("DROP TABLE IF EXISTS kb_documents")
    op.execute("DROP TABLE IF EXISTS knowledge_bases")
