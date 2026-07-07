"""P4.8 skills (WS3, D6): versioned SKILL.md modules with quarantine-until-scanned."""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

TABLES = ("skills", "skill_versions")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute("CREATE TYPE skill_scan_status AS ENUM ('pending', 'clean', 'quarantined')")

    op.execute(
        """
        CREATE TABLE skills (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          active_version_id uuid,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, name)
        )
        """
    )
    op.execute("CREATE INDEX skills_workspace_id_idx ON skills (workspace_id)")

    op.execute(
        """
        CREATE TABLE skill_versions (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          skill_id uuid NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
          version int NOT NULL,
          content_md text NOT NULL DEFAULT '',
          description text NOT NULL DEFAULT '',
          scan_status skill_scan_status NOT NULL DEFAULT 'pending',
          scan_findings jsonb NOT NULL DEFAULT '[]',
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (skill_id, version)
        )
        """
    )
    op.execute("CREATE INDEX skill_versions_workspace_id_idx ON skill_versions (workspace_id)")
    op.execute(
        """
        ALTER TABLE skills
          ADD CONSTRAINT skills_active_version_fk
          FOREIGN KEY (active_version_id) REFERENCES skill_versions(id)
          ON DELETE SET NULL
        """
    )

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON skills, skill_versions TO tamtree_app")
    op.execute("GRANT SELECT ON skills, skill_versions TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    op.execute("DROP TYPE IF EXISTS skill_scan_status")
