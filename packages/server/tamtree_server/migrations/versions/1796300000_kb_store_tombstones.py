"""Clean deletes: a vector-store collection Tamtree failed to drop is
remembered and retried (knowledge indexing 2.4).

Deleting a knowledge base, cancelling a rebuild and retiring a generation
after a swap each drop a collection in the customer's store, and the store may
be down. The drop runs after the database change has committed, so the KB (or
the generation) is gone either way; a failed one used to leave the collection
behind with nothing pointing at it. `kb_store_tombstones` records it — the
connection, the store, the collection's index key and why — and the stranded
sweep retries it until the drop succeeds or the connection is gone.

No foreign key to the connection: a tombstone must not stop anyone deleting a
connection, and one whose connection is gone is reported, not retried.
Additive; the previous release never reads it.
"""

from alembic import op

revision = "1796300000"
down_revision = "1796200000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE kb_store_tombstones (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          connection_id uuid,
          vector_store text NOT NULL DEFAULT '',
          index_key text NOT NULL,
          kb_id uuid,
          reason text NOT NULL CHECK (reason IN ('kb_deleted', 'retired', 'cancelled')),
          attempts integer NOT NULL DEFAULT 1,
          last_error text NOT NULL DEFAULT '',
          created_at timestamptz NOT NULL DEFAULT now(),
          last_attempt_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX kb_store_tombstones_ws_idx"
        " ON kb_store_tombstones (workspace_id, last_attempt_at)"
    )
    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE kb_store_tombstones ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE kb_store_tombstones FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON kb_store_tombstones USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON kb_store_tombstones"
        " TO tamtree_app, tamtree_engine, tamtree_ai"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS kb_store_tombstones")
