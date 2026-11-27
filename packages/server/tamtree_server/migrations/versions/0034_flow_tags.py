"""P9.3 flow organization: the `flow_tags` join table + control-plane grants.

`projects`, `folders`, and `tags` have existed since 0002 with zero API;
P9.3 adds the CRUD surface plus flow assignment (`flows.folder_id` +
tags). Flows and their organization are written on the studio control
plane, which runs under the engine role (0027/0029 precedent), so the
three organization tables gain engine DML alongside their 0002 app grants.

Core scope note (§8): projects/folders/tags are organizational only —
project-level ACLs are ee/.
"""

from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE flow_tags (
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          tag_id uuid NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (flow_id, tag_id)
        )
        """
    )
    op.execute("CREATE INDEX flow_tags_workspace_id_idx ON flow_tags (workspace_id)")
    op.execute("CREATE INDEX flow_tags_tag_id_idx ON flow_tags (tag_id)")
    for statement in RLS_TEMPLATE:
        op.execute(statement.format(table="flow_tags"))
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON flow_tags TO tamtree_app, tamtree_engine")
    op.execute("GRANT INSERT, UPDATE, DELETE ON projects, folders, tags TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE INSERT, UPDATE, DELETE ON projects, folders, tags FROM tamtree_engine")
    op.execute("DROP TABLE IF EXISTS flow_tags")
