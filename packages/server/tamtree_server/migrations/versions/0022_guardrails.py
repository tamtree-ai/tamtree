"""P7.1 guardrails (WS4): workspace rule overrides, the append-only decision
log, and the per-agent attach join deferred from 0014.

- `guardrails` — one override row per (workspace, detector). Detectors are
  ON by default (the runner enrolls every registered detector); a row
  disables one or overrides its action / error policy / tier / config. The
  judge model for async detectors is `workspaces.settings->>
  'guardrail_model_profile'` (no new column — settings jsonb is the
  workspace-settings surface).
- `guardrail_events` — every guardrail decision (WS4 "every decision →
  guardrail_events"), monthly RANGE partitions like run_steps/usage_ledger
  (§10.4). Append-only: INSERT for the worker roles, SELECT for the API;
  no UPDATE/DELETE for anyone. §10.1 names `tamtree_batch` for the async
  tier — the batch service still runs under the shared worker roles (the
  role lands when the service splits, per the §18.2 note), so the grant
  goes to tamtree_engine + tamtree_ai. Recorded in ROADMAP session notes.
- `agent_guardrails` — per-agent-version rule overrides (0014 deferred it
  here): same override shape, merged over the workspace rows at run time.
"""

from datetime import UTC, datetime

from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None

TABLES = ("guardrails", "guardrail_events", "agent_guardrails")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def _guardrail_events_partitions(now: datetime) -> list[tuple[str, str, str]]:
    """(partition name, from, to) for the current and next month (§10.4);
    later months are pre-created by the tamtree-system partition workflow."""
    partitions: list[tuple[str, str, str]] = []
    year, month = now.year, now.month
    for _ in range(2):
        next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
        partitions.append(
            (
                f"guardrail_events_{year:04d}{month:02d}",
                datetime(year, month, 1, tzinfo=UTC).isoformat(),
                datetime(next_year, next_month, 1, tzinfo=UTC).isoformat(),
            )
        )
        year, month = next_year, next_month
    return partitions


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE guardrails (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          detector text NOT NULL,
          enabled boolean NOT NULL DEFAULT true,
          action text
            CONSTRAINT guardrails_action_check CHECK (action IN (
              'allow', 'redact', 'block', 'regenerate', 'escalate_to_human',
              'flag', 'retract_and_regenerate')),
          fail_closed boolean NOT NULL DEFAULT false,
          tier_override text
            CONSTRAINT guardrails_tier_check CHECK (tier_override IN ('inline', 'async')),
          config jsonb NOT NULL DEFAULT '{}'::jsonb,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, detector)
        )
        """
    )
    op.execute("CREATE INDEX guardrails_workspace_id_idx ON guardrails (workspace_id)")

    op.execute(
        """
        CREATE TABLE guardrail_events (
          id uuid NOT NULL DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          run_id uuid,
          step_id text,
          detector text NOT NULL,
          direction text NOT NULL
            CONSTRAINT guardrail_events_direction_check CHECK (direction IN ('in', 'out')),
          tier text NOT NULL
            CONSTRAINT guardrail_events_tier_check CHECK (tier IN ('inline', 'async')),
          action text NOT NULL,
          detail text,
          confidence real NOT NULL DEFAULT 1.0,
          detector_error boolean NOT NULL DEFAULT false,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (id, created_at)
        ) PARTITION BY RANGE (created_at)
        """
    )
    for name, from_ts, to_ts in _guardrail_events_partitions(datetime.now(UTC)):
        op.execute(
            f"CREATE TABLE {name} PARTITION OF guardrail_events "
            f"FOR VALUES FROM ('{from_ts}') TO ('{to_ts}')"
        )
    op.execute(
        "CREATE INDEX guardrail_events_workspace_id_created_at_idx "
        "ON guardrail_events (workspace_id, created_at)"
    )
    op.execute("CREATE INDEX guardrail_events_run_id_idx ON guardrail_events (run_id, created_at)")

    op.execute(
        """
        CREATE TABLE agent_guardrails (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          agent_version_id uuid NOT NULL REFERENCES agent_versions(id) ON DELETE CASCADE,
          detector text NOT NULL,
          enabled boolean NOT NULL DEFAULT true,
          action text
            CONSTRAINT agent_guardrails_action_check CHECK (action IN (
              'allow', 'redact', 'block', 'regenerate', 'escalate_to_human',
              'flag', 'retract_and_regenerate')),
          fail_closed boolean NOT NULL DEFAULT false,
          tier_override text
            CONSTRAINT agent_guardrails_tier_check CHECK (tier_override IN ('inline', 'async')),
          config jsonb NOT NULL DEFAULT '{}'::jsonb,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (agent_version_id, detector)
        )
        """
    )
    op.execute("CREATE INDEX agent_guardrails_workspace_id_idx ON agent_guardrails (workspace_id)")

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    # Rule config: API owns CRUD; workers read to build the runner.
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON guardrails TO tamtree_app")
    op.execute("GRANT SELECT ON guardrails TO tamtree_engine, tamtree_ai")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON agent_guardrails TO tamtree_app")
    op.execute("GRANT SELECT ON agent_guardrails TO tamtree_engine, tamtree_ai")

    # Decision log is append-only: no UPDATE/DELETE grant for any role (§10.1).
    op.execute("GRANT SELECT, INSERT ON guardrail_events TO tamtree_engine, tamtree_ai")
    op.execute("GRANT SELECT ON guardrail_events TO tamtree_app")

    # The judge profile for async detectors lives in workspaces.settings
    # (`guardrail_model_profile`); the worker roles had no read on workspaces
    # until now (0001 granted it to tamtree_app only).
    op.execute("GRANT SELECT ON workspaces TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON workspaces FROM tamtree_engine, tamtree_ai")
    op.execute("DROP TABLE IF EXISTS agent_guardrails")
    op.execute("DROP TABLE IF EXISTS guardrail_events")
    op.execute("DROP TABLE IF EXISTS guardrails")
