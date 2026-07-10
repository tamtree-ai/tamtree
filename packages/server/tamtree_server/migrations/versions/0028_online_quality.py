"""P7.6 online quality (WS4): `feedback`, `online_eval_samples`,
`quality_rollups`.

- `feedback` — one row per `POST /v1/runs/{id}/feedback`. `run_id` is a real
  FK ON DELETE CASCADE: feedback is commentary *on a run*, so it follows the
  run's lifecycle — a GDPR erase (which deletes the subject's runs) or a flow
  deletion purges it with no extra fan-out. `end_user_id` is a plain uuid
  (resolved from the run's conversation at write time) so the privacy erase
  can also catch feedback left on runs outside the conversation chain.
  `seeded_case_id` records the eval case auto-seeded from negative feedback
  (plain uuid — the case may be deleted independently).
- `online_eval_samples` — one row per judged sample of a completed prod run
  (`OnlineEvalWorkflow`). Monthly RANGE partitions like
  run_steps/usage_ledger/guardrail_events (§10.4 non-negotiable); current +
  next month pre-created here, later months belong to the still-pending
  tamtree-system partition workflow (0022's deviation carries). Append-only.
  A partitioned table cannot carry a UNIQUE(run_id), so sample idempotency is
  enforced by the sampler's NOT EXISTS anti-join plus the Temporal Schedule's
  overlap-policy SKIP.
- `quality_rollups` — per (flow, version, day) aggregate the workflow
  recomputes from the samples on every tick (idempotent upsert), plus the
  `drift_alert` flag set when the 7-day rolling score drops more than the
  workspace's configured delta below the version's promotion-gate score
  (`flow_versions.eval_score`, P7.5).

Grants: §10.1 puts all three under `tamtree_batch`, which still doesn't
exist — the 0022 deviation carries: batch work runs under the existing worker
roles. `feedback` is also written by the API (`tamtree_app`), which further
holds DELETE for the GDPR erase fan-out. The API reads samples/rollups for
the dashboard; the workers never touch `feedback` beyond SELECT.
"""

from datetime import UTC, datetime

from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None

TABLES = ("feedback", "online_eval_samples", "quality_rollups")

RLS_TEMPLATE = (
    "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON {table} USING "
    "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)",
)


def _sample_partitions(now: datetime) -> list[tuple[str, str, str]]:
    """(partition name, from, to) for the current and next month (§10.4) —
    the 0022 `guardrail_events` pattern."""
    partitions: list[tuple[str, str, str]] = []
    year, month = now.year, now.month
    for _ in range(2):
        next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
        partitions.append(
            (
                f"online_eval_samples_{year:04d}{month:02d}",
                datetime(year, month, 1, tzinfo=UTC).isoformat(),
                datetime(next_year, next_month, 1, tzinfo=UTC).isoformat(),
            )
        )
        year, month = next_year, next_month
    return partitions


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE feedback (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          run_id uuid NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
          end_user_id uuid,
          rating smallint NOT NULL
            CONSTRAINT feedback_rating_check CHECK (rating BETWEEN 1 AND 5),
          comment text NOT NULL DEFAULT '',
          seeded_case_id uuid,
          created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX feedback_workspace_id_created_at_idx ON feedback (workspace_id, created_at)"
    )
    op.execute("CREATE INDEX feedback_run_id_idx ON feedback (run_id)")
    op.execute("CREATE INDEX feedback_end_user_id_idx ON feedback (end_user_id)")

    op.execute(
        """
        CREATE TABLE online_eval_samples (
          id uuid NOT NULL DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          run_id uuid NOT NULL,
          flow_id uuid NOT NULL,
          flow_version int NOT NULL,
          score double precision
            CONSTRAINT online_eval_samples_score_check
            CHECK (score IS NULL OR (score >= 0 AND score <= 1)),
          rationale text,
          error text,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (id, created_at)
        ) PARTITION BY RANGE (created_at)
        """
    )
    for name, from_ts, to_ts in _sample_partitions(datetime.now(UTC)):
        op.execute(
            f"CREATE TABLE {name} PARTITION OF online_eval_samples "
            f"FOR VALUES FROM ('{from_ts}') TO ('{to_ts}')"
        )
    op.execute(
        "CREATE INDEX online_eval_samples_run_id_idx ON online_eval_samples (run_id, created_at)"
    )
    op.execute(
        "CREATE INDEX online_eval_samples_flow_idx"
        " ON online_eval_samples (workspace_id, flow_id, flow_version, created_at)"
    )

    op.execute(
        """
        CREATE TABLE quality_rollups (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL,
          flow_version int NOT NULL,
          day date NOT NULL,
          sample_count int NOT NULL DEFAULT 0,
          avg_score double precision,
          drift_alert boolean NOT NULL DEFAULT false,
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (workspace_id, flow_id, flow_version, day)
        )
        """
    )

    for table in TABLES:
        for statement in RLS_TEMPLATE:
            op.execute(statement.format(table=table))

    # feedback: the API writes user feedback and erases it for GDPR; the
    # worker roles only ever read (future batch use, §10.1).
    op.execute("GRANT SELECT, INSERT, DELETE ON feedback TO tamtree_app")
    op.execute("GRANT SELECT ON feedback TO tamtree_engine, tamtree_ai")

    # Samples are append-only: no UPDATE/DELETE grant for any role.
    op.execute("GRANT SELECT, INSERT ON online_eval_samples TO tamtree_engine, tamtree_ai")
    op.execute("GRANT SELECT ON online_eval_samples TO tamtree_app")

    # Rollups are recomputed in place by the workflow tick.
    op.execute("GRANT SELECT, INSERT, UPDATE ON quality_rollups TO tamtree_engine, tamtree_ai")
    op.execute("GRANT SELECT ON quality_rollups TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS quality_rollups")
    op.execute("DROP TABLE IF EXISTS online_eval_samples")
    op.execute("DROP TABLE IF EXISTS feedback")
