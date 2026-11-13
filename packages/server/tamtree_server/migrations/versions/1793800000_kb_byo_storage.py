"""knowledge-plugins A3 (ADR D1): knowledge lives only in the store the customer brings.

Start fresh, with no legacy path: no knowledge base is live (Malith,
2026-10-28), so rather than migrate chunk rows into stores nobody has configured,
this deletes every knowledge base and removes the tables that held knowledge
*content* in Tamtree.

- **`DELETE FROM knowledge_bases`.** The FKs cascade: `kb_documents`,
  `kb_chunks`, the graph tables and `agent_knowledge` rows go with it. An agent
  version that pinned a KB loses the pin, which is the honest answer — the KB is
  gone.
- **Drop `kb_chunks`** (0013), its HNSW indexes (0017) going with it. Chunk
  text, metadata and vectors live only in the customer's store from here on.
- **Drop the GraphRAG-lite tables** (0082) and `knowledge_bases.graph_enabled` /
  `graph_profile`. Graph retrieval is the `graph-lightrag` provider plugin's.
- **Drop the `vector_store` default** (`'pgvector'`, 0017), and its NOT NULL. A
  KB names its store on purpose now; a default would quietly decide where a
  customer's data goes. NULL is the honest value for a KB with no vector store
  at all — one backed by a provider, or one still unbound.
- **`kb_documents.token_count`, `metadata_keys`.** What Studio counted and
  offered as filter keys by reading `kb_chunks` it now reads off the document:
  the metadata key *names* seen at ingest, never their values.
- **`backing`, `provider`, `provider_config`** on `knowledge_bases`. `backing`
  is nullable because a template-carried KB arrives unbound and refuses ingest
  and search until someone binds it (ADR D1, decision 1). The CHECK pairs each
  backing with the thing it needs: a connection, or a provider name.

`CREATE EXTENSION vector` stays in 0018: agent long-term memory still uses it.

The downgrade restores **columns and tables only**. The knowledge bases and
their chunks were deleted, and nothing here can bring them back.
"""

from alembic import op

revision = "1793800000"
# Re-parented onto main's 1792700000 (run step source) when origin/main was
# merged into feat/knowledge-plugins (a5545d8f): the history must stay one
# unbranched chain (test_migrations_linear), and this branch had not shipped.
down_revision = "1793700000"
branch_labels = None
depends_on = None

_GRAPH_TABLES = ("kb_chunk_entities", "kb_relations", "kb_entities")

_RLS = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute("DELETE FROM knowledge_bases")

    # Dropping a table drops its policies, grants and indexes with it.
    for table in _GRAPH_TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table}")
    op.execute("DROP TABLE IF EXISTS kb_chunks")

    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS graph_enabled")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS graph_profile")
    op.execute("ALTER TABLE knowledge_bases ALTER COLUMN vector_store DROP DEFAULT")
    op.execute("ALTER TABLE knowledge_bases ALTER COLUMN vector_store DROP NOT NULL")

    op.execute("ALTER TABLE kb_documents ADD COLUMN token_count integer NOT NULL DEFAULT 0")
    op.execute(
        "ALTER TABLE kb_documents ADD COLUMN metadata_keys text[] NOT NULL DEFAULT '{}'::text[]"
    )

    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN backing text"
        " CONSTRAINT knowledge_bases_backing_known"
        " CHECK (backing IN ('vector_store', 'provider'))"
    )
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN provider text")
    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN provider_config jsonb NOT NULL DEFAULT '{}'::jsonb"
    )
    op.execute(
        "ALTER TABLE knowledge_bases ADD CONSTRAINT knowledge_bases_backing_complete CHECK ("
        " (backing IS DISTINCT FROM 'vector_store' OR vector_store_connection_id IS NOT NULL)"
        " AND (backing IS DISTINCT FROM 'provider' OR provider IS NOT NULL))"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE knowledge_bases DROP CONSTRAINT IF EXISTS knowledge_bases_backing_complete"
    )
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS provider_config")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS provider")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS backing")
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS metadata_keys")
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS token_count")

    op.execute("ALTER TABLE knowledge_bases ALTER COLUMN vector_store SET DEFAULT 'pgvector'")
    op.execute("UPDATE knowledge_bases SET vector_store = 'pgvector' WHERE vector_store IS NULL")
    op.execute("ALTER TABLE knowledge_bases ALTER COLUMN vector_store SET NOT NULL")
    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN graph_enabled boolean NOT NULL DEFAULT false"
    )
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN graph_profile text NOT NULL DEFAULT ''")

    # 0013's kb_chunks and 0082's graph tables, schema only. 0017's HNSW
    # indexes are not recreated: they were a pgvector-adapter optimisation, and
    # an emptied table with no adapter writing to it has nothing to index.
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
    op.execute(
        """
        CREATE TABLE kb_entities (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          kb_id uuid NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
          name text NOT NULL,
          canonical text NOT NULL,
          type text NOT NULL,
          description text NOT NULL DEFAULT '',
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (kb_id, canonical, type)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE kb_relations (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          kb_id uuid NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
          source_entity_id uuid NOT NULL REFERENCES kb_entities(id) ON DELETE CASCADE,
          target_entity_id uuid NOT NULL REFERENCES kb_entities(id) ON DELETE CASCADE,
          label text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (kb_id, source_entity_id, target_entity_id, label)
        )
        """
    )
    op.execute("CREATE INDEX kb_relations_target_idx ON kb_relations (target_entity_id)")
    op.execute(
        """
        CREATE TABLE kb_chunk_entities (
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          kb_id uuid NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
          document_id uuid NOT NULL REFERENCES kb_documents(id) ON DELETE CASCADE,
          chunk_id uuid NOT NULL,
          entity_id uuid NOT NULL REFERENCES kb_entities(id) ON DELETE CASCADE,
          PRIMARY KEY (chunk_id, entity_id)
        )
        """
    )
    op.execute("CREATE INDEX kb_chunk_entities_entity_idx ON kb_chunk_entities (entity_id)")
    op.execute("CREATE INDEX kb_chunk_entities_document_idx ON kb_chunk_entities (document_id)")

    for table in ("kb_chunks", *_GRAPH_TABLES):
        for statement in _RLS:
            op.execute(statement.format(table=table))
        op.execute(f"GRANT SELECT, DELETE ON {table} TO tamtree_app")
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO tamtree_engine, tamtree_ai")
