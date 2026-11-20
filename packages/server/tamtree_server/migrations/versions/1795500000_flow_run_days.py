"""R13 (architecture review F13): a daily run-statistics rollup per flow version.

The Flows and Agents listing figures (runs, failures, last run, spend and the
per-day sparkline) were recomputed from raw `runs` and `usage_ledger` rows over
the window on every page load, and the pages refetch while runs are in flight.
They now read `flow_run_days`: one row per (workspace, flow, flow version, UTC
day of the run's `created_at`), the same trigger-kept pattern as R5's
`usage_month_totals`.

Keyed by flow *version* because the Agents listing attributes a run to an agent
through the definition of the version that ran; one row per version per day
lets it join a handful of version definitions instead of every run.

Spend is binned on the **run's** day, not the ledger row's: a run that started
just before midnight and spent after it counts all its spend on its start day.

Kept exact in the writing transaction by four triggers:

* `runs` AFTER INSERT: `runs + 1`, `failed_runs + 1` if inserted failed,
  `last_run_at` raised.
* `runs` AFTER UPDATE OF status: `failed_runs` moves when a run enters or
  leaves `failed`.
* `usage_ledger` AFTER INSERT (with a `run_id`): `spend_usd` += the row's cost,
  on the run's row (looked up by primary key).
* `runs` AFTER DELETE, per statement (privacy erase and version cleanup delete
  runs, and their ledger rows go by FK cascade first): the touched rows are
  recomputed from what is left. UPDATE only, never INSERT, so a flow delete's
  own cascade cannot trip the rollup's FK to `flows`.

`tamtree_reconcile_flow_run_days(days)` recomputes the last `days` UTC days for
every workspace, corrects any row that differs and returns how many it
corrected; the worker's daily maintenance tick calls it with 2 (yesterday and
today). It takes SHARE ROW EXCLUSIVE on the rollup first, so it waits for
in-flight writers and blocks new trigger upserts until it commits: nothing is
counted twice or lost. The backfill is the same function over 180 days (the
largest window the listings ask for is 90, and `runs_prev` doubles it).

All functions are `SECURITY DEFINER` with a pinned `search_path`; the table is
FORCE RLS, so each function sets `app.workspace_id` to the row's own and
restores the caller's value after, as R5's do.
"""

from alembic import op

revision = "1795500000"
down_revision = "1795400000"
branch_labels = None
depends_on = None

_DAY = "(({ts}) AT TIME ZONE 'UTC')::date"

#: The raw figures for one workspace, from `:start` (a date) on. `{extra}`
#: narrows it further. Shared by the delete recompute and the reconcile.
_WANT = (
    "SELECT r.flow_id, r.flow_version, {day} AS day,"
    " count(*) AS runs,"
    " count(*) FILTER (WHERE r.status = 'failed') AS failed_runs,"
    " max(r.created_at) AS last_run_at,"
    " COALESCE(sum(s.spend), 0) AS spend_usd"
    " FROM runs r"
    " LEFT JOIN LATERAL ("
    "   SELECT sum(u.cost_usd) AS spend FROM usage_ledger u"
    "   WHERE u.run_id = r.id AND u.workspace_id = r.workspace_id"
    " ) s ON true"
    " WHERE r.workspace_id = {ws}"
    "   AND r.created_at >= ({start}::timestamp AT TIME ZONE 'UTC') {extra}"
    " GROUP BY r.flow_id, r.flow_version, {day}"
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE flow_run_days (
            workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
            flow_version int NOT NULL,
            day date NOT NULL,
            runs bigint NOT NULL DEFAULT 0,
            failed_runs bigint NOT NULL DEFAULT 0,
            last_run_at timestamptz,
            spend_usd numeric NOT NULL DEFAULT 0,
            PRIMARY KEY (workspace_id, flow_id, flow_version, day)
        )
        """
    )
    op.execute("CREATE INDEX flow_run_days_workspace_day_idx ON flow_run_days (workspace_id, day)")
    op.execute("ALTER TABLE flow_run_days ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE flow_run_days FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON flow_run_days USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    op.execute("GRANT SELECT ON flow_run_days TO tamtree_app, tamtree_engine, tamtree_ai")

    # runs INSERT / UPDATE OF status: one upsert per run row.
    op.execute(
        f"""
        CREATE FUNCTION tamtree_flow_run_days_run() RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            caller_ws text := current_setting('app.workspace_id', true);
            failed_delta int := 0;
        BEGIN
            PERFORM set_config('app.workspace_id', NEW.workspace_id::text, true);
            IF TG_OP = 'INSERT' THEN
                INSERT INTO flow_run_days AS t
                    (workspace_id, flow_id, flow_version, day, runs, failed_runs, last_run_at)
                VALUES (
                    NEW.workspace_id, NEW.flow_id, NEW.flow_version,
                    {_DAY.format(ts="NEW.created_at")},
                    1, CASE WHEN NEW.status = 'failed' THEN 1 ELSE 0 END, NEW.created_at
                )
                ON CONFLICT (workspace_id, flow_id, flow_version, day) DO UPDATE SET
                    runs = t.runs + 1,
                    failed_runs = t.failed_runs + EXCLUDED.failed_runs,
                    last_run_at = GREATEST(t.last_run_at, EXCLUDED.last_run_at);
            ELSE
                failed_delta := (CASE WHEN NEW.status = 'failed' THEN 1 ELSE 0 END)
                              - (CASE WHEN OLD.status = 'failed' THEN 1 ELSE 0 END);
                IF failed_delta <> 0 THEN
                    UPDATE flow_run_days SET failed_runs = failed_runs + failed_delta
                    WHERE workspace_id = NEW.workspace_id AND flow_id = NEW.flow_id
                      AND flow_version = NEW.flow_version
                      AND day = {_DAY.format(ts="NEW.created_at")};
                END IF;
            END IF;
            PERFORM set_config('app.workspace_id', COALESCE(caller_ws, ''), true);
            RETURN NULL;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION tamtree_flow_run_days_run() FROM PUBLIC")
    op.execute(
        "CREATE TRIGGER runs_flow_run_days AFTER INSERT ON runs"
        " FOR EACH ROW EXECUTE FUNCTION tamtree_flow_run_days_run()"
    )
    op.execute(
        "CREATE TRIGGER runs_flow_run_days_status AFTER UPDATE OF status ON runs"
        " FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status)"
        " EXECUTE FUNCTION tamtree_flow_run_days_run()"
    )

    # usage_ledger INSERT: spend onto the run's day.
    op.execute(
        f"""
        CREATE FUNCTION tamtree_flow_run_days_spend() RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            caller_ws text := current_setting('app.workspace_id', true);
            r record;
        BEGIN
            IF COALESCE(NEW.cost_usd, 0) = 0 THEN
                RETURN NULL;
            END IF;
            PERFORM set_config('app.workspace_id', NEW.workspace_id::text, true);
            SELECT flow_id, flow_version, created_at INTO r FROM runs WHERE id = NEW.run_id;
            IF FOUND THEN
                INSERT INTO flow_run_days AS t
                    (workspace_id, flow_id, flow_version, day, spend_usd)
                VALUES (
                    NEW.workspace_id, r.flow_id, r.flow_version,
                    {_DAY.format(ts="r.created_at")}, NEW.cost_usd
                )
                ON CONFLICT (workspace_id, flow_id, flow_version, day) DO UPDATE SET
                    spend_usd = t.spend_usd + EXCLUDED.spend_usd;
            END IF;
            PERFORM set_config('app.workspace_id', COALESCE(caller_ws, ''), true);
            RETURN NULL;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION tamtree_flow_run_days_spend() FROM PUBLIC")
    op.execute(
        "CREATE TRIGGER usage_ledger_flow_run_days AFTER INSERT ON usage_ledger"
        " FOR EACH ROW WHEN (NEW.run_id IS NOT NULL)"
        " EXECUTE FUNCTION tamtree_flow_run_days_spend()"
    )

    # runs DELETE: recompute the touched rows from what is left (UPDATE only).
    want_one = _WANT.format(
        day=_DAY.format(ts="r.created_at"),
        ws="k.workspace_id",
        start="k.day",
        extra=(
            "AND r.created_at < ((k.day + 1)::timestamp AT TIME ZONE 'UTC')"
            " AND r.flow_id = k.flow_id AND r.flow_version = k.flow_version"
        ),
    )
    op.execute(
        f"""
        CREATE FUNCTION tamtree_flow_run_days_deleted() RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            caller_ws text := current_setting('app.workspace_id', true);
            k record;
            w_runs bigint;
            w_failed bigint;
            w_last timestamptz;
            w_spend numeric;
        BEGIN
            FOR k IN
                SELECT DISTINCT workspace_id, flow_id, flow_version,
                       {_DAY.format(ts="created_at")} AS day
                FROM gone
            LOOP
                PERFORM set_config('app.workspace_id', k.workspace_id::text, true);
                SELECT want.runs, want.failed_runs, want.last_run_at, want.spend_usd
                INTO w_runs, w_failed, w_last, w_spend
                FROM ({want_one}) want;
                UPDATE flow_run_days SET
                    runs = COALESCE(w_runs, 0),
                    failed_runs = COALESCE(w_failed, 0),
                    last_run_at = w_last,
                    spend_usd = COALESCE(w_spend, 0)
                WHERE workspace_id = k.workspace_id AND flow_id = k.flow_id
                  AND flow_version = k.flow_version AND day = k.day;
            END LOOP;
            PERFORM set_config('app.workspace_id', COALESCE(caller_ws, ''), true);
            RETURN NULL;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION tamtree_flow_run_days_deleted() FROM PUBLIC")
    op.execute(
        "CREATE TRIGGER runs_flow_run_days_deleted AFTER DELETE ON runs"
        " REFERENCING OLD TABLE AS gone"
        " FOR EACH STATEMENT EXECUTE FUNCTION tamtree_flow_run_days_deleted()"
    )

    want_all = _WANT.format(day=_DAY.format(ts="r.created_at"), ws="ws", start="since", extra="")
    op.execute(
        f"""
        CREATE FUNCTION tamtree_reconcile_flow_run_days(days integer) RETURNS integer
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            ws uuid;
            since date := {_DAY.format(ts="now()")} - (GREATEST(days, 1) - 1);
            n integer;
            corrected integer := 0;
        BEGIN
            -- Waits for in-flight trigger upserts, blocks new ones to commit.
            LOCK TABLE flow_run_days IN SHARE ROW EXCLUSIVE MODE;
            FOR ws IN SELECT id FROM workspaces LOOP
                PERFORM set_config('app.workspace_id', ws::text, true);
                WITH want AS ({want_all}),
                have AS (
                    SELECT * FROM flow_run_days WHERE workspace_id = ws AND day >= since
                ),
                diff AS (
                    SELECT COALESCE(w.flow_id, h.flow_id) AS flow_id,
                           COALESCE(w.flow_version, h.flow_version) AS flow_version,
                           COALESCE(w.day, h.day) AS day,
                           COALESCE(w.runs, 0) AS runs,
                           COALESCE(w.failed_runs, 0) AS failed_runs,
                           w.last_run_at,
                           COALESCE(w.spend_usd, 0) AS spend_usd
                    FROM want w
                    FULL JOIN have h ON h.flow_id = w.flow_id
                        AND h.flow_version = w.flow_version AND h.day = w.day
                    WHERE h.flow_id IS NULL
                       OR w.flow_id IS NULL AND (h.runs <> 0 OR h.failed_runs <> 0
                           OR h.spend_usd <> 0 OR h.last_run_at IS NOT NULL)
                       OR w.flow_id IS NOT NULL AND h.flow_id IS NOT NULL AND (
                           h.runs <> w.runs OR h.failed_runs <> w.failed_runs
                           OR h.last_run_at IS DISTINCT FROM w.last_run_at
                           OR h.spend_usd <> w.spend_usd)
                )
                INSERT INTO flow_run_days AS t
                    (workspace_id, flow_id, flow_version, day,
                     runs, failed_runs, last_run_at, spend_usd)
                SELECT ws, flow_id, flow_version, day, runs, failed_runs, last_run_at, spend_usd
                FROM diff
                ON CONFLICT (workspace_id, flow_id, flow_version, day) DO UPDATE SET
                    runs = EXCLUDED.runs,
                    failed_runs = EXCLUDED.failed_runs,
                    last_run_at = EXCLUDED.last_run_at,
                    spend_usd = EXCLUDED.spend_usd;
                GET DIAGNOSTICS n = ROW_COUNT;
                corrected := corrected + n;
            END LOOP;
            PERFORM set_config('app.workspace_id', '', true);
            RETURN corrected;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION tamtree_reconcile_flow_run_days(integer) FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION tamtree_reconcile_flow_run_days(integer) TO tamtree_engine"
    )

    # Backfill, under the reconcile's own lock (see the docstring).
    op.execute("SELECT tamtree_reconcile_flow_run_days(180)")


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS runs_flow_run_days_deleted ON runs")
    op.execute("DROP TRIGGER IF EXISTS runs_flow_run_days_status ON runs")
    op.execute("DROP TRIGGER IF EXISTS runs_flow_run_days ON runs")
    op.execute("DROP TRIGGER IF EXISTS usage_ledger_flow_run_days ON usage_ledger")
    op.execute("DROP FUNCTION IF EXISTS tamtree_reconcile_flow_run_days(integer)")
    op.execute("DROP FUNCTION IF EXISTS tamtree_flow_run_days_deleted()")
    op.execute("DROP FUNCTION IF EXISTS tamtree_flow_run_days_spend()")
    op.execute("DROP FUNCTION IF EXISTS tamtree_flow_run_days_run()")
    op.execute("DROP TABLE IF EXISTS flow_run_days")
