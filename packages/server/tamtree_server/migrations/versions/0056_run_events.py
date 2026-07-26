"""OB-T1 (WS7): `run_events` — the persisted §17.4 lifecycle trace.

Redis stays the *live* transport (§6.10); this table is the system of record
once the stream's 24 h post-terminal TTL has expired. Without it a finished
run degrades to a flat step list — every think/act/observe/guardrail the
agent produced is gone (OB-D1).

- Monthly RANGE partitions like `run_steps`/`usage_ledger`/`guardrail_events`
  (§10.4 non-negotiable); current + next month pre-created here, later months
  belong to the still-pending tamtree-system partition workflow — the
  0022/0028 deviation carries. `TraceRetentionWorkflow` cannot fill that gap:
  it runs on the worker's non-owner `tamtree_engine` login, and only the
  table's owner may `CREATE TABLE … PARTITION OF` or `DETACH`/`DROP` a
  partition. Retention is therefore a row-level `DELETE` sweep, which the
  worker role does hold.
- `token` events are never written (OB-D1/TD3): a token delta is a best-effort
  pub/sub frame, excluded from replay, and persisting deltas would store the
  model's output twice.
- Dedupe: a partitioned table cannot carry a global `UNIQUE (run_id, seq)` —
  Postgres requires the partition key in every unique index. The uniqueness
  that matters is already structural: `seq` comes from the publisher's Redis
  `INCR` (§6.10), so two rows can never share a `(run_id, seq)`. The index
  below is therefore `(run_id, seq, created_at)` — partition-legal, and the
  read path's ordering index at the same time.
- `payload` holds the whole serialized event; the promoted columns (`event`,
  `member`, `iteration`, `step_id`) are the ones the read API filters on.

Grants (§10.1): workers publish (`tamtree_engine`, `tamtree_ai` — the worker
wires `RedisRunEventStream` behind `PersistentRunEventSink`), the API publishes
the `human_message` event on a running run and reads/erases (`tamtree_app`:
SELECT, INSERT, DELETE — DELETE carries the GDPR fan-out). Retention runs on
the worker roles, which therefore also hold DELETE. The 0022 deviation carries:
`tamtree_batch` still does not exist.
"""

from datetime import UTC, datetime

from alembic import op

revision = "0056"
down_revision = "0055"
branch_labels = None
depends_on = None


def _partitions(now: datetime) -> list[tuple[str, str, str]]:
    """(partition name, from, to) for the current and next month (§10.4)."""
    partitions: list[tuple[str, str, str]] = []
    year, month = now.year, now.month
    for _ in range(2):
        next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
        partitions.append(
            (
                f"run_events_{year:04d}{month:02d}",
                datetime(year, month, 1, tzinfo=UTC).isoformat(),
                datetime(next_year, next_month, 1, tzinfo=UTC).isoformat(),
            )
        )
        year, month = next_year, next_month
    return partitions


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE run_events (
          id uuid NOT NULL DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          run_id uuid NOT NULL,
          seq int NOT NULL,
          event text NOT NULL,
          member text,
          iteration int,
          step_id text,
          payload jsonb NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (id, created_at)
        ) PARTITION BY RANGE (created_at)
        """
    )
    for name, from_ts, to_ts in _partitions(datetime.now(UTC)):
        op.execute(
            f"CREATE TABLE {name} PARTITION OF run_events "
            f"FOR VALUES FROM ('{from_ts}') TO ('{to_ts}')"
        )
    # The read path: one run's events in `seq` order, with the `created_at`
    # bound that prunes partitions.
    op.execute("CREATE UNIQUE INDEX run_events_run_seq_idx ON run_events (run_id, seq, created_at)")
    # Retention + GDPR sweep by workspace.
    op.execute("CREATE INDEX run_events_workspace_idx ON run_events (workspace_id, created_at)")

    op.execute("ALTER TABLE run_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE run_events FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON run_events USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    op.execute("GRANT SELECT, INSERT, DELETE ON run_events TO tamtree_engine, tamtree_ai")
    op.execute("GRANT SELECT, INSERT, DELETE ON run_events TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS run_events")
