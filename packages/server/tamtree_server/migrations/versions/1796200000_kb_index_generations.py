"""Index generations: a knowledge base's index is versioned (knowledge
indexing 2.2, ADR "build new, then swap").

`kb_index_generations` holds one row per collection a knowledge base has in
its vector store: the connection it lives in, the embedding profile and model
that made its vectors, their width and metric, and whether it is the one that
answers (`active`), one being built by a rebuild (`building`), or one on its
way out (`retiring`). At most one of each of the first two per KB, by partial
unique index. `knowledge_bases.active_generation` names the one search reads;
`kb_documents.generation_id` the one that holds each document.

Generation 0 of every existing vector-store KB is backfilled from the KB's own
columns, and its indexed documents point at it. Generation 0's index key is
the KB's id, so every existing collection keeps its name.

Additive. The previous release never reads these. A KB it creates during the
rollout has no generation row; core treats that as an implicit generation 0
and writes the row on the KB's first ingest. `kb_documents` is hot: the column
is a nullable add with no default and no index, which is a catalog-only change.
"""

from alembic import op

revision = "1796200000"
down_revision = "1796100000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE kb_index_generations (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          kb_id uuid NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
          generation integer NOT NULL CHECK (generation >= 0),
          connection_id uuid REFERENCES vector_store_connections(id),
          embed_profile text NOT NULL DEFAULT '',
          embed_model text NOT NULL DEFAULT '',
          dim integer NOT NULL DEFAULT 0,
          metric text NOT NULL DEFAULT 'cosine',
          state text NOT NULL CHECK (state IN ('building', 'active', 'retiring')),
          documents_total integer NOT NULL DEFAULT 0,
          documents_done integer NOT NULL DEFAULT 0,
          documents_failed integer NOT NULL DEFAULT 0,
          started_at timestamptz NOT NULL DEFAULT now(),
          finished_at timestamptz,
          UNIQUE (kb_id, generation)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX kb_index_generations_one_active"
        " ON kb_index_generations (kb_id) WHERE state = 'active'"
    )
    op.execute(
        "CREATE UNIQUE INDEX kb_index_generations_one_building"
        " ON kb_index_generations (kb_id) WHERE state = 'building'"
    )
    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE kb_index_generations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE kb_index_generations FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON kb_index_generations USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    # The ingest and retrieval workers write and read it too, as they do
    # `kb_documents`.
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON kb_index_generations"
        " TO tamtree_app, tamtree_engine, tamtree_ai"
    )

    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN active_generation integer NOT NULL DEFAULT 0"
    )
    op.execute(
        "ALTER TABLE kb_documents ADD COLUMN generation_id uuid"
        " REFERENCES kb_index_generations(id) ON DELETE SET NULL"
    )

    op.execute(
        """
        INSERT INTO kb_index_generations (workspace_id, kb_id, generation, connection_id,
          embed_profile, embed_model, dim, metric, state, finished_at)
        SELECT workspace_id, id, 0, vector_store_connection_id, embed_profile, embed_model,
          embed_dim, distance_metric, 'active', now()
        FROM knowledge_bases WHERE backing = 'vector_store'
        """
    )
    op.execute(
        """
        UPDATE kb_documents d SET generation_id = g.id
        FROM kb_index_generations g
        WHERE g.kb_id = d.kb_id AND g.generation = 0 AND d.chunk_count > 0
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE kb_documents DROP COLUMN generation_id")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN active_generation")
    op.execute("DROP TABLE IF EXISTS kb_index_generations")
