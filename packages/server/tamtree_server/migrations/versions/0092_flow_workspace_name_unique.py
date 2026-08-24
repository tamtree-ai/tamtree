"""Unique workflow names per workspace.

Flows listed as indistinguishable "New pipeline" rows because
`(workspace_id, name)` was only indexed, not unique. Agents, skills, and
personas already refuse a clash; workflows now match.

Existing duplicates are renamed before the constraint lands: the oldest row
keeps the name, later ones take `"Name (2)"`, `"Name (3)"`, … skipping any
label already used in that workspace (same rule as template install).
"""

from alembic import op

revision = "0092"
down_revision = "1787200000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A one-shot `name || suffix(id)` collides here: flow ids are uuid7, so
    # extras created in the same beat share a timestamp prefix. Loop instead.
    op.execute(
        """
        DO $$
        DECLARE
          r RECORD;
          candidate TEXT;
          n INT;
        BEGIN
          FOR r IN
            SELECT id, workspace_id, name
            FROM (
              SELECT id,
                     workspace_id,
                     name,
                     ROW_NUMBER() OVER (
                       PARTITION BY workspace_id, name
                       ORDER BY created_at, id
                     ) AS rn
              FROM flows
            ) ranked
            WHERE rn > 1
            ORDER BY workspace_id, name, id
          LOOP
            n := 2;
            candidate := r.name || ' (' || n || ')';
            WHILE EXISTS (
              SELECT 1 FROM flows
              WHERE workspace_id = r.workspace_id AND name = candidate
            ) LOOP
              n := n + 1;
              candidate := r.name || ' (' || n || ')';
            END LOOP;
            UPDATE flows SET name = candidate WHERE id = r.id;
          END LOOP;
        END
        $$;
        """
    )
    op.execute("DROP INDEX IF EXISTS flows_workspace_id_name_idx")
    op.execute(
        "ALTER TABLE flows ADD CONSTRAINT flows_workspace_id_name_key"
        " UNIQUE (workspace_id, name)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE flows DROP CONSTRAINT IF EXISTS flows_workspace_id_name_key")
    op.execute("CREATE INDEX flows_workspace_id_name_idx ON flows (workspace_id, name)")
