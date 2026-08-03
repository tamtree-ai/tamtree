"""P10.1 (D-K13) GraphRAG-lite — entities, relations, and chunk↔entity links.

An opt-in knowledge graph per KB, in Postgres, with **no new infrastructure**:
the whole point of "lite" is that a graph store is a second database to run,
back up and keep in sync, and one-hop expansion over a few thousand entities is
a join. A full graph store (community summarization, multi-hop) stays deferred.

**Three tables rather than a jsonb blob on the KB.** Retrieval (P10.2) walks
seed chunk → entities → related entities → their chunks, which is two joins on
indexed columns and nothing a document-shaped column could answer.

`kb_chunk_entities` carries `document_id` beside `chunk_id`, and that is
load-bearing rather than denormalisation for its own sake. A chunk id is minted
per write and handed to the *vector store* — which may be Qdrant or anything
else a workspace brought (P8.1) — so nothing here can enumerate a document's
chunk ids after the fact. Without `document_id` there would be no way to clear
one document's links when its chunks are replaced, which every reingest does.
The FK to `kb_documents` is `ON DELETE CASCADE` so a deleted document can never
leave links behind; entity GC is the write path's job, because "an entity no
longer mentioned anywhere" is only knowable after the links are gone.

`kb_relations` cascades from `kb_entities` in both directions for the same
reason: a relation whose endpoint was garbage-collected is not a relation.

Both new `knowledge_bases` columns default to off/empty, so every existing
knowledge base ingests exactly as it did (BC1) and pays nothing — extraction is
a chat call per handful of chunks, which is real money on a large corpus.
`graph_profile` is `text NOT NULL DEFAULT ''` rather than nullable, matching
`embed_profile` and `rerank_profile`: empty means "the workspace default", which
is the same thing NULL would have meant with an extra state to handle.
"""

from alembic import op

revision = "0082"
down_revision = "0081"
branch_labels = None
depends_on = None

TABLES = ("kb_entities", "kb_relations", "kb_chunk_entities")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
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
    # Expansion walks both ways — "what is related to this entity" has no
    # direction — so the target side needs its own index; the UNIQUE above
    # already covers lookups that lead with the source.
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
    # Seed chunks → their entities (P10.2's first hop), and the write path's
    # "clear this document's links" — the two reads that happen per search and
    # per ingest respectively.
    op.execute("CREATE INDEX kb_chunk_entities_entity_idx ON kb_chunk_entities (entity_id)")
    op.execute("CREATE INDEX kb_chunk_entities_document_idx ON kb_chunk_entities (document_id)")

    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN graph_enabled boolean NOT NULL DEFAULT false"
    )
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN graph_profile text NOT NULL DEFAULT ''")

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    # The worker extracts and garbage-collects (tamtree_engine / tamtree_ai,
    # §10.1). `tamtree_app` reads the graph for the explorer (P10.3) and deletes
    # entities left with no links when a document is removed through the API —
    # it never writes one, because nothing in the API extracts.
    for table in TABLES:
        op.execute(f"GRANT SELECT, DELETE ON {table} TO tamtree_app")
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS kb_chunk_entities")
    op.execute("DROP TABLE IF EXISTS kb_relations")
    op.execute("DROP TABLE IF EXISTS kb_entities")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS graph_profile")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS graph_enabled")
