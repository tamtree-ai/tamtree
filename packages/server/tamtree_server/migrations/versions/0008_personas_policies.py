"""P4.7 personas + policies (WS3): versioned markdown entities with RLS."""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

TABLES = ("personas", "persona_versions", "policies", "policy_versions")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute("CREATE TYPE policy_enforcement AS ENUM ('advisory', 'mandatory')")

    op.execute(
        """
        CREATE TABLE personas (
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
    op.execute("CREATE INDEX personas_workspace_id_idx ON personas (workspace_id)")

    op.execute(
        """
        CREATE TABLE persona_versions (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          persona_id uuid NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
          version int NOT NULL,
          content_md text NOT NULL DEFAULT '',
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (persona_id, version)
        )
        """
    )
    op.execute("CREATE INDEX persona_versions_workspace_id_idx ON persona_versions (workspace_id)")
    op.execute(
        """
        ALTER TABLE personas
          ADD CONSTRAINT personas_active_version_fk
          FOREIGN KEY (active_version_id) REFERENCES persona_versions(id)
          ON DELETE SET NULL
        """
    )

    op.execute(
        """
        CREATE TABLE policies (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          enforcement policy_enforcement NOT NULL DEFAULT 'advisory',
          active_version_id uuid,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, name)
        )
        """
    )
    op.execute("CREATE INDEX policies_workspace_id_idx ON policies (workspace_id)")

    op.execute(
        """
        CREATE TABLE policy_versions (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          policy_id uuid NOT NULL REFERENCES policies(id) ON DELETE CASCADE,
          version int NOT NULL,
          content_md text NOT NULL DEFAULT '',
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (policy_id, version)
        )
        """
    )
    op.execute("CREATE INDEX policy_versions_workspace_id_idx ON policy_versions (workspace_id)")
    op.execute(
        """
        ALTER TABLE policies
          ADD CONSTRAINT policies_active_version_fk
          FOREIGN KEY (active_version_id) REFERENCES policy_versions(id)
          ON DELETE SET NULL
        """
    )

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO tamtree_app")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    op.execute("DROP TYPE IF EXISTS policy_enforcement")
