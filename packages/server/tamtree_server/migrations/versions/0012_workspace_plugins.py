"""P5.7 workspace plugin enablement — admin can disable community node plugins."""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE workspace_plugins (
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          plugin_name text NOT NULL,
          enabled bool NOT NULL DEFAULT true,
          updated_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (workspace_id, plugin_name)
        )
        """
    )
    op.execute(
        "CREATE INDEX workspace_plugins_workspace_id_idx ON workspace_plugins (workspace_id)"
    )
    op.execute(
        """
        ALTER TABLE workspace_plugins ENABLE ROW LEVEL SECURITY
        """
    )
    op.execute(
        """
        ALTER TABLE workspace_plugins FORCE ROW LEVEL SECURITY
        """
    )
    op.execute(
        """
        CREATE POLICY tenant_isolation ON workspace_plugins USING
        (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON workspace_plugins TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS workspace_plugins")
