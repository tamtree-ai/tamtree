"""P6.4 end-user identity + per-end-user memory (WS3).

Three tables, all with `workspace_id` + FORCE RLS (no table without both, §7.1):

- `end_users` — a stable identity for widget/API/channel visitors. One row per
  person; the channels they appear on live in `end_user_identities`, so a
  widget visitor, a Slack user, and an email address can be merged into one
  `end_users` row (the merge endpoint re-points FKs + moves identities).
- `end_user_identities` — (channel, external_id) → end_user map. UNIQUE per
  (workspace, channel, external_id) so identity resolution is get-or-create.
- `agent_memories` — the pgvector-backed `MemoryStore` (§17.8) default. Scope
  `user|entity|agent`; `scope_key` is the `end_users.id` for scope=user.
  `embedding` is a dimensionless pgvector `vector` (like `kb_chunks`) so one
  table holds memories embedded by different profiles; recall filters to a
  matching `vector_dims` and ranks by exact cosine (`<=>`) — the per-scope
  corpus is small, so no ANN index is needed in v1.

`conversations.end_user_id` (a bare uuid since migration 0002) gains its FK to
`end_users` here (ON DELETE SET NULL); dev rows are all NULL, so validation is
a no-op.
"""

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

TABLES = ("end_users", "end_user_identities", "agent_memories")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.execute(
        """
        CREATE TABLE end_users (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          display_name text NOT NULL DEFAULT '',
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX end_users_workspace_id_idx ON end_users (workspace_id)")

    op.execute(
        """
        CREATE TABLE end_user_identities (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          end_user_id uuid NOT NULL REFERENCES end_users(id) ON DELETE CASCADE,
          channel text NOT NULL,
          external_id text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, channel, external_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX end_user_identities_workspace_id_idx ON end_user_identities (workspace_id)"
    )
    op.execute(
        "CREATE INDEX end_user_identities_end_user_id_idx ON end_user_identities (end_user_id)"
    )

    op.execute(
        """
        CREATE TABLE agent_memories (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          scope text NOT NULL,
          scope_key text NOT NULL,
          text text NOT NULL,
          embedding vector,
          embed_profile text NOT NULL DEFAULT '',
          metadata jsonb NOT NULL DEFAULT '{}',
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX agent_memories_scope_idx ON agent_memories (workspace_id, scope, scope_key)"
    )

    # conversations.end_user_id (bare uuid since 0002) → end_users FK.
    op.execute(
        """
        ALTER TABLE conversations
          ADD CONSTRAINT conversations_end_user_fk
          FOREIGN KEY (end_user_id) REFERENCES end_users(id)
          ON DELETE SET NULL
        """
    )

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    # tamtree_app = API/resolver + /api/memories (P6.5); worker roles read for
    # recall and write agent_memories at extraction (mirrors kb_chunks §10.1).
    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO tamtree_app")
    op.execute("GRANT SELECT ON end_users, end_user_identities TO tamtree_engine, tamtree_ai")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON agent_memories TO tamtree_engine, tamtree_ai"
    )
    # The merge endpoint (API role) re-points conversations onto the survivor;
    # column-scoped so it can touch only the identity FK, nothing else (§10.1).
    op.execute("GRANT UPDATE (end_user_id) ON conversations TO tamtree_app")


def downgrade() -> None:
    op.execute("ALTER TABLE conversations DROP CONSTRAINT IF EXISTS conversations_end_user_fk")
    op.execute("DROP TABLE IF EXISTS agent_memories")
    op.execute("DROP TABLE IF EXISTS end_user_identities")
    op.execute("DROP TABLE IF EXISTS end_users")
