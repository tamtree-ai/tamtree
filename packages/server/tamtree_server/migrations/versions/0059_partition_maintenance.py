"""OB2-T6 (§10.4) — the DDL half of the tamtree-system partition workflow.

Five tables are `PARTITION BY RANGE (created_at)` on a monthly grain
(`run_steps` 0002, `usage_ledger` 0010, `guardrail_events` 0022,
`online_eval_samples` 0028, `run_events` 0056). Each migration pre-created the
current and next month and deferred the rest to "the tamtree-system partition
workflow" — a workflow that never existed, so every one of those installs was
one calendar month from an insert failing with *no partition of relation ...
found for row*. `PartitionMaintenanceWorkflow` (this wave) is that owner; this
migration gives it the one thing a workflow cannot grant itself.

**Why a function and not a grant.** `CREATE TABLE ... PARTITION OF parent`
requires ownership of the parent, and the worker's login is deliberately a
non-owner (§10.1) — the same constraint `PgTraceStore` documents for the other
direction (only the owner may *drop* a partition, so retention deletes rows).
Making `tamtree_engine` an owner of five tables to create one table a month
would hand it DROP and ALTER on the trace and ledger data it writes. Instead
the owner keeps the privilege and lends exactly one verb through a
`SECURITY DEFINER` function:

- the parent is checked against a hardcoded allowlist, so EXECUTE cannot be
  turned into "create any table anywhere";
- `search_path` is pinned (`public, pg_temp`), the standard defence against a
  caller shadowing `to_regclass`/`format` from a schema it controls;
- EXECUTE is revoked from PUBLIC and granted to `tamtree_engine` alone — the
  API role has no business creating partitions;
- it returns whether it created anything, so a tick's work is observable, and
  it swallows only `duplicate_table` (two workers racing the same month).

Partitions deliberately get no grants or RLS of their own, matching every
partition the migrations create: all access goes through the parent, whose
policy and ACL are what Postgres checks.
"""

from datetime import UTC, datetime

from alembic import op

revision = "0059"
down_revision = "0058"
branch_labels = None
depends_on = None

# The §10.4 monthly-partitioned tables, and the only relations the function
# will touch. Keep in sync with `PARTITIONED_TABLES` in
# `tamtree_server/partitions.py` — a table listed there but not here fails
# loudly on the first tick rather than silently going unmaintained.
_PARTITIONED_TABLES = (
    "guardrail_events",
    "online_eval_samples",
    "run_events",
    "run_steps",
    "usage_ledger",
)

_ALLOWLIST = ", ".join(f"'{table}'" for table in _PARTITIONED_TABLES)

_FUNCTION = f"""
CREATE FUNCTION tamtree_ensure_partition(
  p_parent text, p_from timestamptz, p_to timestamptz
) RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $function$
DECLARE
  v_child text;
BEGIN
  IF p_parent NOT IN ({_ALLOWLIST}) THEN
    RAISE EXCEPTION 'not a partitioned tamtree table: %', p_parent
      USING ERRCODE = 'invalid_parameter_value';
  END IF;
  IF p_to <= p_from THEN
    RAISE EXCEPTION 'empty partition range: % .. %', p_from, p_to
      USING ERRCODE = 'invalid_parameter_value';
  END IF;
  -- The naming scheme every migration used: parent_YYYYMM of the lower bound.
  v_child := p_parent || '_' || to_char(p_from AT TIME ZONE 'UTC', 'YYYYMM');
  IF to_regclass(v_child) IS NOT NULL THEN
    RETURN false;
  END IF;
  EXECUTE format(
    'CREATE TABLE %I PARTITION OF %I FOR VALUES FROM (%L) TO (%L)',
    v_child, p_parent, p_from, p_to
  );
  RETURN true;
EXCEPTION
  -- Two ticks (or a tick and a migration) racing the same month: the loser
  -- reports "already there", which is exactly what it means.
  WHEN duplicate_table THEN
    RETURN false;
END;
$function$
"""


def _month_windows(now: datetime, months_ahead: int) -> list[tuple[str, str]]:
    """The same grain and bounds every partitioned table was born with — and
    the same windows `partitions.month_windows` computes at runtime."""
    windows: list[tuple[str, str]] = []
    year, month = now.year, now.month
    for _ in range(months_ahead + 1):
        next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
        windows.append(
            (
                datetime(year, month, 1, tzinfo=UTC).isoformat(),
                datetime(next_year, next_month, 1, tzinfo=UTC).isoformat(),
            )
        )
        year, month = next_year, next_month
    return windows


def upgrade() -> None:
    op.execute(_FUNCTION)
    op.execute(
        "REVOKE ALL ON FUNCTION tamtree_ensure_partition(text, timestamptz, timestamptz)"
        " FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION tamtree_ensure_partition(text, timestamptz, timestamptz)"
        " TO tamtree_engine"
    )
    # Catch up right here rather than leaving it to the first scheduled tick:
    # an installation upgrading months after its tables were created is
    # already past the two months its migrations pre-created, and "you are one
    # insert from a failure until tomorrow's tick" is not a state to ship.
    for from_ts, to_ts in _month_windows(datetime.now(UTC), 2):
        for table in _PARTITIONED_TABLES:
            op.execute(f"SELECT tamtree_ensure_partition('{table}', '{from_ts}', '{to_ts}')")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS tamtree_ensure_partition(text, timestamptz, timestamptz)")
