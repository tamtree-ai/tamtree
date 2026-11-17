"""search-box S2: `recent_items`, what each member opened last (O4, server-side).

The ⌘K palette fills from these before anything is typed. They are per member
and per workspace, so they follow the member across devices. Only the key is
stored: titles and links come from `search_documents` (or `runs`) when read,
so a rename shows at once, and a deleted thing drops out without a cleanup job.

The server keeps the newest 30 per member when it records an open; the API
returns at most 20. Runtime roles read and write it under the usual tenant
policy; nothing else writes it.
"""

from alembic import op

revision = "1794900000"
down_revision = "1794800000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE recent_items (
          workspace_id uuid        NOT NULL REFERENCES workspaces (id) ON DELETE CASCADE,
          user_id      uuid        NOT NULL REFERENCES users (id) ON DELETE CASCADE,
          kind         text        NOT NULL,  -- a search kind, or 'run'
          entity_id    text        NOT NULL,
          opened_at    timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (workspace_id, user_id, kind, entity_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX recent_items_member_opened"
        " ON recent_items (workspace_id, user_id, opened_at DESC)"
    )
    op.execute("ALTER TABLE recent_items ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE recent_items FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON recent_items USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON recent_items TO tamtree_app, tamtree_engine"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS recent_items")
