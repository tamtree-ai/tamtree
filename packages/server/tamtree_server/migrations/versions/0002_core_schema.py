"""P1.1 core schema (§10.2): flows, flow_versions, triggers, conversations,
runs, run_steps, credentials, api_keys, model_profiles, model_pricing,
webhooks, tags, folders, projects — enums, indexes, RLS template on every
tenant-scoped table, monthly RANGE partitioning for run_steps (§10.4), and
the §10.1 ownership-map write grants via the tamtree_engine / tamtree_ai
roles (both non-owner, NOBYPASSRLS, like tamtree_app).

`model_pricing` is the one table here without workspace_id/RLS: it is the
global per-provider price book (§10.2 defines it without a workspace column);
recorded as a deviation from the blanket accept line in ROADMAP Session notes.
"""

from datetime import UTC, datetime

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

NEW_ROLES = ("tamtree_engine", "tamtree_ai")

TENANT_SCOPED_TABLES = (
    "projects",
    "folders",
    "tags",
    "credentials",
    "api_keys",
    "model_profiles",
    "flows",
    "flow_versions",
    "triggers",
    "webhooks",
    "conversations",
    "runs",
    "run_steps",
)

ALL_NEW_TABLES = (*TENANT_SCOPED_TABLES, "model_pricing")

ENUMS = {
    "flow_kind": ("pipeline", "crew"),
    "version_status": ("published", "archived"),
    "trigger_kind": ("api", "webhook", "schedule", "chat"),
    "run_status": ("queued", "running", "awaiting_human", "succeeded", "failed", "cancelled"),
    "step_status": ("running", "succeeded", "failed", "skipped"),
}

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)

# §10.1 ownership map: the roles allowed INSERT/UPDATE/DELETE per table.
WRITE_GRANTS = {
    "flows": ("tamtree_engine",),
    "flow_versions": ("tamtree_engine",),
    "triggers": ("tamtree_engine",),
    "webhooks": ("tamtree_engine",),
    "runs": ("tamtree_engine", "tamtree_ai"),
    "run_steps": ("tamtree_engine", "tamtree_ai"),
    "conversations": ("tamtree_ai",),
    "model_profiles": ("tamtree_ai",),
    "model_pricing": ("tamtree_ai",),
    "api_keys": ("tamtree_app",),
    "credentials": ("tamtree_app",),
    "tags": ("tamtree_app",),
    "folders": ("tamtree_app",),
    "projects": ("tamtree_app",),
}

ALL_ROLES = ("tamtree_app", *NEW_ROLES)


def _run_steps_partitions(now: datetime) -> list[tuple[str, str, str]]:
    """(partition name, from, to) for the current and next month (§10.4);
    later months are pre-created by the tamtree-system partition workflow."""
    partitions: list[tuple[str, str, str]] = []
    year, month = now.year, now.month
    for _ in range(2):
        next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
        partitions.append(
            (
                f"run_steps_{year:04d}{month:02d}",
                datetime(year, month, 1, tzinfo=UTC).isoformat(),
                datetime(next_year, next_month, 1, tzinfo=UTC).isoformat(),
            )
        )
        year, month = next_year, next_month
    return partitions


def upgrade() -> None:
    for role in NEW_ROLES:
        op.execute(
            f"""
            DO $$
            BEGIN
              IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{role}') THEN
                CREATE ROLE {role} NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
              END IF;
            END
            $$;
            """
        )

    for enum, values in ENUMS.items():
        quoted = ", ".join(f"'{value}'" for value in values)
        op.execute(f"CREATE TYPE {enum} AS ENUM ({quoted})")

    op.execute(
        """
        CREATE TABLE projects (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          description text,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX projects_workspace_id_idx ON projects (workspace_id)")

    op.execute(
        """
        CREATE TABLE folders (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          parent_id uuid REFERENCES folders(id) ON DELETE CASCADE,
          project_id uuid REFERENCES projects(id) ON DELETE SET NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX folders_workspace_id_idx ON folders (workspace_id)")

    op.execute(
        """
        CREATE TABLE tags (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, name)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE credentials (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          type text NOT NULL,
          data_enc bytea NOT NULL,
          oauth_state jsonb,
          created_by uuid REFERENCES users(id) ON DELETE SET NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX credentials_workspace_id_idx ON credentials (workspace_id)")

    op.execute(
        """
        CREATE TABLE api_keys (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          key_hash bytea NOT NULL,
          prefix char(8) NOT NULL,
          scopes text[] NOT NULL DEFAULT '{}',
          rate_limit_rpm int,
          daily_quota int,
          max_concurrency int,
          last_used_at timestamptz,
          revoked_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX api_keys_workspace_id_idx ON api_keys (workspace_id)")
    op.execute("CREATE INDEX api_keys_prefix_idx ON api_keys (prefix)")

    op.execute(
        """
        CREATE TABLE model_pricing (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          provider text NOT NULL,
          model text NOT NULL,
          input_per_1k numeric(12,6) NOT NULL,
          output_per_1k numeric(12,6) NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (provider, model)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE model_profiles (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          provider text NOT NULL,
          model text NOT NULL,
          params jsonb NOT NULL DEFAULT '{}'::jsonb,
          credential_id uuid REFERENCES credentials(id) ON DELETE SET NULL,
          is_default bool NOT NULL DEFAULT false,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX model_profiles_workspace_id_idx ON model_profiles (workspace_id)")

    op.execute(
        """
        CREATE TABLE flows (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          folder_id uuid REFERENCES folders(id) ON DELETE SET NULL,
          flow_type flow_kind NOT NULL DEFAULT 'pipeline',
          draft_definition jsonb NOT NULL DEFAULT '{}'::jsonb,
          active_version_id uuid,
          task_queue text NOT NULL DEFAULT 'tq-default',
          isolation text NOT NULL DEFAULT 'shared',
          sync_timeout_ms int NOT NULL DEFAULT 60000,
          is_active bool NOT NULL DEFAULT false,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX flows_workspace_id_name_idx ON flows (workspace_id, name)")

    op.execute(
        """
        CREATE TABLE flow_versions (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          version int NOT NULL,
          definition jsonb NOT NULL,
          status version_status NOT NULL DEFAULT 'published',
          eval_score numeric,
          published_by uuid REFERENCES users(id) ON DELETE SET NULL,
          published_at timestamptz NOT NULL DEFAULT now(),
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (flow_id, version)
        )
        """
    )
    op.execute(
        "ALTER TABLE flows ADD CONSTRAINT flows_active_version_id_fkey "
        "FOREIGN KEY (active_version_id) REFERENCES flow_versions(id) ON DELETE SET NULL"
    )

    op.execute(
        """
        CREATE TABLE triggers (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          type trigger_kind NOT NULL,
          config jsonb NOT NULL DEFAULT '{}'::jsonb,
          enabled bool NOT NULL DEFAULT true,
          temporal_schedule_id text,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX triggers_workspace_id_flow_id_idx ON triggers (workspace_id, flow_id)")

    op.execute(
        """
        CREATE TABLE webhooks (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          path text NOT NULL UNIQUE,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX webhooks_workspace_id_idx ON webhooks (workspace_id)")

    op.execute(
        """
        CREATE TABLE conversations (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          end_user_id uuid,
          current_workflow_id text,
          title text,
          last_active_at timestamptz NOT NULL DEFAULT now(),
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX conversations_workspace_id_last_active_at_idx "
        "ON conversations (workspace_id, last_active_at)"
    )

    op.execute(
        """
        CREATE TABLE runs (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          flow_version int NOT NULL DEFAULT 0,
          conversation_id uuid REFERENCES conversations(id) ON DELETE SET NULL,
          status run_status NOT NULL DEFAULT 'queued',
          trigger_type trigger_kind NOT NULL,
          idempotency_key text,
          input_ref text,
          output_ref text,
          error jsonb,
          tokens_in bigint NOT NULL DEFAULT 0,
          tokens_out bigint NOT NULL DEFAULT 0,
          total_cost_usd numeric(12,6) NOT NULL DEFAULT 0,
          started_at timestamptz,
          completed_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, idempotency_key)
        )
        """
    )
    op.execute("CREATE INDEX runs_workspace_id_created_at_idx ON runs (workspace_id, created_at)")
    op.execute(
        "CREATE INDEX runs_workspace_id_flow_id_created_at_idx "
        "ON runs (workspace_id, flow_id, created_at)"
    )
    op.execute("CREATE INDEX runs_workspace_id_status_idx ON runs (workspace_id, status)")

    op.execute(
        """
        CREATE TABLE run_steps (
          id uuid NOT NULL DEFAULT gen_random_uuid(),
          run_id uuid NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
          workspace_id uuid NOT NULL,
          step_index int NOT NULL,
          node_id text,
          iteration int,
          node_type text NOT NULL,
          status step_status NOT NULL,
          input_ref text,
          output_ref text,
          prompt_ref text,
          raw_completion_ref text,
          model text,
          temperature real,
          seed bigint,
          tokens_in int NOT NULL DEFAULT 0,
          tokens_out int NOT NULL DEFAULT 0,
          cost_usd numeric(12,6) NOT NULL DEFAULT 0,
          duration_ms int,
          error jsonb,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (id, created_at)
        ) PARTITION BY RANGE (created_at)
        """
    )
    for name, from_ts, to_ts in _run_steps_partitions(datetime.now(UTC)):
        op.execute(
            f"CREATE TABLE {name} PARTITION OF run_steps "
            f"FOR VALUES FROM ('{from_ts}') TO ('{to_ts}')"
        )
    op.execute("CREATE INDEX run_steps_run_id_step_index_idx ON run_steps (run_id, step_index)")
    op.execute(
        "CREATE INDEX run_steps_workspace_id_created_at_idx ON run_steps (workspace_id, created_at)"
    )

    for table in TENANT_SCOPED_TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    for role in NEW_ROLES:
        op.execute(f"GRANT USAGE ON SCHEMA public TO {role}")
    tables = ", ".join(ALL_NEW_TABLES)
    for role in ALL_ROLES:
        op.execute(f"GRANT SELECT ON {tables} TO {role}")
    for table, roles in WRITE_GRANTS.items():
        for role in roles:
            op.execute(f"GRANT INSERT, UPDATE, DELETE ON {table} TO {role}")


def downgrade() -> None:
    op.execute("ALTER TABLE flows DROP CONSTRAINT flows_active_version_id_fkey")
    for table in (
        "run_steps",
        "runs",
        "conversations",
        "webhooks",
        "triggers",
        "flow_versions",
        "flows",
        "model_profiles",
        "model_pricing",
        "api_keys",
        "credentials",
        "tags",
        "folders",
        "projects",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table}")
    for enum in ENUMS:
        op.execute(f"DROP TYPE IF EXISTS {enum}")
    for role in NEW_ROLES:
        op.execute(
            f"""
            DO $$
            BEGIN
              IF EXISTS (SELECT FROM pg_roles WHERE rolname = '{role}') THEN
                EXECUTE 'DROP OWNED BY {role}';
                DROP ROLE {role};
              END IF;
            END
            $$;
            """
        )
