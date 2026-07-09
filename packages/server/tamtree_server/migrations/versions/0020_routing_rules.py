"""P6.6 model routing & cascades (WS3, §5).

- `routing_rules` — per-workspace map of a **task tier** to an ordered list of
  model-profile names. A tier resolves to that list; the model layer tries each
  profile in order (cascade), escalating to the next on a provider error or a
  judge/quality signal. Tiers are a fixed enum (`fast | balanced | deep`);
  `UNIQUE(workspace_id, tier)` makes at most one rule per tier. `profile_names`
  is a plain `text[]` (names, not ids) so a rule survives a profile rename only
  as much as the profile name is stable — the resolver skips names that no
  longer resolve and falls back to the workspace default when none remain.
  `workspace_id` + FORCE RLS like every tenant table (§7.1).
- `agent_versions.model_tier` — the per-agent tier selection on the immutable
  version row (`NULL` = no tier routing; the agent uses its pinned profile or
  the workspace default, i.e. the pre-P6.6 behavior). AI/agent nodes carry the
  same choice as a per-node param, resolved at model-call time.

Grants: `tamtree_app` (the API) owns CRUD; the worker roles (`tamtree_engine`,
`tamtree_ai`) SELECT `routing_rules` to resolve a route at the model call, the
same read pattern as `model_profiles`. `agent_versions.model_tier` needs no new
grant — the worker roles already SELECT `agent_versions` table-wide (0014).
"""

from alembic import op

revision = "0020"
down_revision = "0019"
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
        CREATE TABLE routing_rules (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          tier text NOT NULL
            CONSTRAINT routing_rules_tier_check
            CHECK (tier IN ('fast', 'balanced', 'deep')),
          profile_names text[] NOT NULL DEFAULT '{}',
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, tier)
        )
        """
    )
    op.execute("CREATE INDEX routing_rules_workspace_id_idx ON routing_rules (workspace_id)")

    for statement in RLS_TEMPLATE:
        op.execute(statement.format(table="routing_rules"))

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON routing_rules TO tamtree_app")
    op.execute("GRANT SELECT ON routing_rules TO tamtree_engine, tamtree_ai")

    # Per-agent tier on the immutable version row; NULL = no tier routing.
    op.execute(
        "ALTER TABLE agent_versions"
        " ADD COLUMN model_tier text"
        " CONSTRAINT agent_versions_model_tier_check"
        " CHECK (model_tier IS NULL OR model_tier IN ('fast', 'balanced', 'deep'))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE agent_versions DROP COLUMN IF EXISTS model_tier")
    op.execute("DROP TABLE IF EXISTS routing_rules")
