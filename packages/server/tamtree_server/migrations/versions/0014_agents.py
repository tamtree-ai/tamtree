"""P-AGENTS.1 standalone agents (WS3, §10.2): reusable, versioned agent
definitions the crew Agent-root node references by `agent_id`.

Completes the P4.7/P4.8 deferral ("crew config rides the Agent-root node
params until the WS3 agents tables land"): instructions/model/persona/
policies/skills/tools/knowledge become a first-class `agents` entity instead
of inline JSON on the crew flow node.

Versioning (matches personas/skills, 0008/0009): a parent `agents` row +
immutable `agent_versions` rows; `agents.active_version_id` points at the
current one. **Attachments key off `agent_version_id`, not `agent_id`** — an
attachment is as content-bearing as `instructions`, so it must be part of the
version snapshot to keep "what did version N consist of" reconstructable
(same rule as `skill_versions.scan_status` riding the version, not the skill).

Deliberate omissions, documented so a future reader isn't surprised:
- **No `agent_policies` join table.** Policies attach as a plain `uuid[]`
  column (`agent_versions.policy_ids`); the §10.1 ownership map lists only
  `agent_{skills,tools,knowledge,guardrails}` as joins. Full policy-attach
  semantics (mandatory-vs-advisory precedence, applied-policies view) are
  P7.2 and layer on top of this column.
- **No `agent_guardrails` table.** There is no `guardrails` table anywhere
  yet (P7.1 is unbuilt); building one here would be scope creep against an
  unwritten spec. `agent_guardrails` slots in cleanly when P7.1 lands.
- **`agent_knowledge` is stored/served but inert at runtime this pass.** The
  managed `knowledge.search` tool exists (P6.2b), but the wiring that hands a
  crew its attached KBs (auto-tool + kb_id surfacing) is a deliberate
  follow-up; the attachment is real data that wiring will consume.
"""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

TABLES = ("agents", "agent_versions", "agent_skills", "agent_tools", "agent_knowledge")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE agents (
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
    op.execute("CREATE INDEX agents_workspace_id_idx ON agents (workspace_id)")

    op.execute(
        """
        CREATE TABLE agent_versions (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          agent_id uuid NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
          version int NOT NULL,
          instructions text NOT NULL DEFAULT 'You are the lead agent of this crew.',
          model_profile_id uuid REFERENCES model_profiles(id) ON DELETE SET NULL,
          persona_id uuid REFERENCES personas(id) ON DELETE SET NULL,
          policy_ids uuid[] NOT NULL DEFAULT '{}',
          allow_general_subagents boolean NOT NULL DEFAULT false,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (agent_id, version)
        )
        """
    )
    op.execute("CREATE INDEX agent_versions_workspace_id_idx ON agent_versions (workspace_id)")
    op.execute("CREATE INDEX agent_versions_agent_id_idx ON agent_versions (agent_id)")
    op.execute(
        """
        ALTER TABLE agents
          ADD CONSTRAINT agents_active_version_fk
          FOREIGN KEY (active_version_id) REFERENCES agent_versions(id)
          ON DELETE SET NULL
        """
    )

    op.execute(
        """
        CREATE TABLE agent_skills (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          agent_version_id uuid NOT NULL REFERENCES agent_versions(id) ON DELETE CASCADE,
          skill_version_id uuid NOT NULL REFERENCES skill_versions(id) ON DELETE CASCADE,
          attach_order int NOT NULL DEFAULT 0,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (agent_version_id, skill_version_id)
        )
        """
    )
    op.execute("CREATE INDEX agent_skills_workspace_id_idx ON agent_skills (workspace_id)")
    op.execute("CREATE INDEX agent_skills_agent_version_id_idx ON agent_skills (agent_version_id)")

    op.execute(
        """
        CREATE TABLE agent_tools (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          agent_version_id uuid NOT NULL REFERENCES agent_versions(id) ON DELETE CASCADE,
          tool_id uuid NOT NULL REFERENCES tools(id) ON DELETE CASCADE,
          attach_order int NOT NULL DEFAULT 0,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (agent_version_id, tool_id)
        )
        """
    )
    op.execute("CREATE INDEX agent_tools_workspace_id_idx ON agent_tools (workspace_id)")
    op.execute("CREATE INDEX agent_tools_agent_version_id_idx ON agent_tools (agent_version_id)")

    op.execute(
        """
        CREATE TABLE agent_knowledge (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          agent_version_id uuid NOT NULL REFERENCES agent_versions(id) ON DELETE CASCADE,
          knowledge_base_id uuid NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
          attach_order int NOT NULL DEFAULT 0,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (agent_version_id, knowledge_base_id)
        )
        """
    )
    op.execute("CREATE INDEX agent_knowledge_workspace_id_idx ON agent_knowledge (workspace_id)")
    op.execute(
        "CREATE INDEX agent_knowledge_agent_version_id_idx ON agent_knowledge (agent_version_id)"
    )

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    # CRUD surface is the /api studio role; the crew harness reads the config
    # back at segment-build time through PostgresAgentResolver (§10.1 pattern,
    # same split as skills/knowledge — config read-only for the worker roles).
    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO tamtree_app")
    op.execute(f"GRANT SELECT ON {', '.join(TABLES)} TO tamtree_engine, tamtree_ai")

    # PostgresAgentResolver resolves persona_id / policy_ids to their active
    # version's content_md at crew-build time; 0008 granted these to
    # tamtree_app only, so the worker roles need read access now.
    op.execute(
        "GRANT SELECT ON personas, persona_versions, policies, policy_versions"
        " TO tamtree_engine, tamtree_ai"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE SELECT ON personas, persona_versions, policies, policy_versions"
        " FROM tamtree_engine, tamtree_ai"
    )
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
