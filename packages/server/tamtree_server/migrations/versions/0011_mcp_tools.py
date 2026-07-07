"""P5.5 MCP + tools (WS2): external MCP servers, synced tool registry,
and Postgres-backed idempotency keys (§17.6, TD2/A2)."""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

TABLES = ("mcp_servers", "tools", "idempotency_keys")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TYPE tool_kind AS ENUM (
          'native', 'mcp_external', 'community', 'workflow'
        )
        """
    )
    op.execute(
        """
        CREATE TYPE tool_review_status AS ENUM (
          'approved', 'pending_review', 'suspended'
        )
        """
    )
    op.execute(
        """
        CREATE TYPE mcp_server_status AS ENUM (
          'healthy', 'error', 'pending_review'
        )
        """
    )

    op.execute(
        """
        CREATE TABLE mcp_servers (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          url text NOT NULL,
          status mcp_server_status NOT NULL DEFAULT 'healthy',
          last_sync_at timestamptz,
          last_error text,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, name)
        )
        """
    )
    op.execute("CREATE INDEX mcp_servers_workspace_id_idx ON mcp_servers (workspace_id)")

    op.execute(
        """
        CREATE TABLE tools (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          description text NOT NULL DEFAULT '',
          kind tool_kind NOT NULL,
          mcp_server_id uuid REFERENCES mcp_servers(id) ON DELETE CASCADE,
          mcp_tool_name text,
          side_effecting bool NOT NULL DEFAULT true,
          egress_allowlist text[] NOT NULL DEFAULT '{}',
          input_schema jsonb NOT NULL DEFAULT '{}',
          approved_snapshot jsonb,
          review_status tool_review_status NOT NULL DEFAULT 'approved',
          flow_id uuid REFERENCES flows(id) ON DELETE SET NULL,
          endpoint text,
          entrypoint text,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, mcp_server_id, mcp_tool_name)
        )
        """
    )
    op.execute("CREATE INDEX tools_workspace_id_idx ON tools (workspace_id)")
    op.execute("CREATE INDEX tools_mcp_server_id_idx ON tools (mcp_server_id)")

    op.execute(
        """
        CREATE TABLE idempotency_keys (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          key text NOT NULL,
          result_json jsonb NOT NULL,
          expires_at timestamptz NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, key)
        )
        """
    )
    op.execute("CREATE INDEX idempotency_keys_workspace_id_idx ON idempotency_keys (workspace_id)")
    op.execute("CREATE INDEX idempotency_keys_expires_at_idx ON idempotency_keys (expires_at)")

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON mcp_servers, tools TO tamtree_app")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON idempotency_keys TO tamtree_ai, tamtree_app"
    )
    op.execute("GRANT SELECT ON mcp_servers, tools TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    op.execute("DROP TYPE IF EXISTS mcp_server_status")
    op.execute("DROP TYPE IF EXISTS tool_review_status")
    op.execute("DROP TYPE IF EXISTS tool_kind")
