"""P4.9 cost & budgets (§10): usage_ledger, an append-only per-step cost
ledger with monthly RANGE partitioning on created_at (§10.4, mirroring
run_steps), and budgets, one monthly-limit row per workspace used by the
kill-switch check. usage_ledger is append-only: tamtree_engine and
tamtree_ai get SELECT/INSERT only, no UPDATE/DELETE for any role (§10.1).
"""

from datetime import UTC, datetime

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

TABLES = ("usage_ledger", "budgets")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def _usage_ledger_partitions(now: datetime) -> list[tuple[str, str, str]]:
    """(partition name, from, to) for the current and next month (§10.4);
    later months are pre-created by the tamtree-system partition workflow."""
    partitions: list[tuple[str, str, str]] = []
    year, month = now.year, now.month
    for _ in range(2):
        next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
        partitions.append(
            (
                f"usage_ledger_{year:04d}{month:02d}",
                datetime(year, month, 1, tzinfo=UTC).isoformat(),
                datetime(next_year, next_month, 1, tzinfo=UTC).isoformat(),
            )
        )
        year, month = next_year, next_month
    return partitions


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE usage_ledger (
          id uuid NOT NULL DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          run_id uuid NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
          node_id text NOT NULL,
          provider text NOT NULL DEFAULT '',
          model text NOT NULL DEFAULT '',
          tokens_in integer NOT NULL DEFAULT 0,
          tokens_out integer NOT NULL DEFAULT 0,
          cost_usd numeric(12,6) NOT NULL DEFAULT 0,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (id, created_at)
        ) PARTITION BY RANGE (created_at)
        """
    )
    for name, from_ts, to_ts in _usage_ledger_partitions(datetime.now(UTC)):
        op.execute(
            f"CREATE TABLE {name} PARTITION OF usage_ledger "
            f"FOR VALUES FROM ('{from_ts}') TO ('{to_ts}')"
        )
    op.execute(
        "CREATE INDEX usage_ledger_workspace_id_created_at_idx "
        "ON usage_ledger (workspace_id, created_at)"
    )
    # Serves the store's exactly-once guard (one ledger row per run/node
    # under at-least-once activity retries).
    op.execute(
        "CREATE INDEX usage_ledger_run_id_node_id_idx ON usage_ledger (run_id, node_id)"
    )

    op.execute(
        """
        CREATE TABLE budgets (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL UNIQUE REFERENCES workspaces(id) ON DELETE CASCADE,
          monthly_limit_usd numeric(12,6) NOT NULL,
          enabled boolean NOT NULL DEFAULT true,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    # usage_ledger is append-only: no UPDATE/DELETE grant for any role.
    op.execute("GRANT SELECT, INSERT ON usage_ledger TO tamtree_engine, tamtree_ai")
    op.execute("GRANT SELECT ON usage_ledger TO tamtree_app")

    # budgets: tamtree_app owns the CRUD surface; workers read for the kill switch.
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON budgets TO tamtree_app")
    op.execute("GRANT SELECT ON budgets TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS budgets")
    op.execute("DROP TABLE IF EXISTS usage_ledger")
