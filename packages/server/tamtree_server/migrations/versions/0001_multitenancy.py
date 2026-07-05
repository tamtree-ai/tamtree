"""P0.5 multi-tenancy baseline: workspaces, users, memberships, workspace_keys;
RLS template (§10.3) ENABLE+FORCE with the tenant_isolation policy; tamtree_app
role (non-owner, NOBYPASSRLS); write grants per the §10.1 ownership map.

The policy uses current_setting('app.workspace_id', true) (missing_ok) so a
session without a workspace context sees 0 rows instead of erroring — the
P0.5 acceptance behavior.
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TENANT_SCOPED_TABLES = ("workspace_memberships", "workspace_keys")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    op.execute(
        """
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'tamtree_app') THEN
            CREATE ROLE tamtree_app NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
          END IF;
        END
        $$;
        """
    )

    op.execute("CREATE TYPE membership_role AS ENUM ('owner', 'admin', 'editor', 'viewer')")

    op.execute(
        """
        CREATE TABLE workspaces (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          name text NOT NULL,
          slug text NOT NULL UNIQUE,
          settings jsonb NOT NULL DEFAULT '{}'::jsonb,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )

    op.execute(
        """
        CREATE TABLE users (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          email citext NOT NULL UNIQUE,
          password_hash text,
          display_name text,
          token_version int NOT NULL DEFAULT 1,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )

    op.execute(
        """
        CREATE TABLE workspace_memberships (
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          role membership_role NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (workspace_id, user_id)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE workspace_keys (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          dek_wrapped bytea NOT NULL,
          root_key_version int NOT NULL,
          active bool NOT NULL DEFAULT true,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX workspace_keys_workspace_id_idx ON workspace_keys (workspace_id)")

    for table in TENANT_SCOPED_TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    op.execute("GRANT USAGE ON SCHEMA public TO tamtree_app")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE "
        "ON workspaces, users, workspace_memberships, workspace_keys TO tamtree_app"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS workspace_keys")
    op.execute("DROP TABLE IF EXISTS workspace_memberships")
    op.execute("DROP TABLE IF EXISTS users")
    op.execute("DROP TABLE IF EXISTS workspaces")
    op.execute("DROP TYPE IF EXISTS membership_role")
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'tamtree_app') THEN
            EXECUTE 'DROP OWNED BY tamtree_app';
            DROP ROLE tamtree_app;
          END IF;
        END
        $$;
        """
    )
