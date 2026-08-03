"""P8.1 (D-K12) per-workspace vector-store connections.

Remote storage is configured today by one set of process-wide environment
variables, which means an operator picks one endpoint for every tenant on the
instance and a workspace cannot bring its own. This table is the replacement: a
named connection per workspace, with its credential in the §7 store and its
vendor-specific settings in `params`.

**`provider` carries no CHECK constraint and no enumerating comment**, and that
is the whole point rather than an oversight. An earlier draft of this plan wrote
`provider text NOT NULL, -- 'qdrant' | 'pinecone' | 'milvus'`, which is a schema
change per new vendor — precisely the failure mode BC5 exists to prevent — and
which had already drifted before anyone shipped it (OpenSearch was missing from
the comment while the same plan added the adapter). Validity is a **registry
lookup in the API layer**: an unknown provider is a 422 listing what is
registered. A migration must never need editing because someone installed a
plugin.

`params` is likewise unconstrained here and validated against the adapter's own
`ExtensionManifest` (G2). Core does not know what a region, an index name or a
collection prefix is; it knows how to validate a `ParamField` list, which it
already does for every node.

`knowledge_bases.vector_store_connection_id` is nullable, and NULL is the
default and the pre-P8 behaviour exactly (BC1): the `vector_store` column keeps
its current meaning, and the legacy `TAMTREE_QDRANT_URL` path continues to work
untouched. A KB opts into a connection; nothing is migrated onto one.

`ON DELETE RESTRICT` on that reference rather than SET NULL: silently repointing
a populated knowledge base at the built-in store would leave it searching an
empty collection while reporting success. The API turns the constraint into a
409 naming the knowledge bases that are using it.
"""

from alembic import op

revision = "0080"
down_revision = "0079"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE vector_store_connections (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          -- Validated against the plugin registry at write time (D-K12/BC5).
          provider text NOT NULL,
          -- NULL for a store that needs no credential — a local container on a
          -- trusted network is a real deployment, and requiring a placeholder
          -- credential for it would teach people to create empty ones.
          credential_id uuid REFERENCES credentials(id) ON DELETE SET NULL,
          params jsonb NOT NULL DEFAULT '{}'::jsonb,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          CONSTRAINT vector_store_connections_name_key UNIQUE (workspace_id, name)
        )
        """
    )

    op.execute("ALTER TABLE vector_store_connections ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE vector_store_connections FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON vector_store_connections USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    # The worker reads them: `ServerIngestor` resolves a KB's adapter on the
    # ingest path, which runs as `tamtree_engine`. Writes stay with the API.
    op.execute("GRANT SELECT ON vector_store_connections TO tamtree_app, tamtree_engine")
    op.execute("GRANT INSERT, UPDATE, DELETE ON vector_store_connections TO tamtree_app")

    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN vector_store_connection_id uuid"
        " REFERENCES vector_store_connections(id) ON DELETE RESTRICT"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS vector_store_connection_id")
    op.execute("DROP TABLE IF EXISTS vector_store_connections")
