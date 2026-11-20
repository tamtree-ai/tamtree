"""R5 (architecture review F3): a month-to-date spend total per workspace.

The budget gate summed the whole month's `usage_ledger` for the workspace at
every run admission and every step boundary, so each step got slower all month
and the busiest workspaces paid most. It now reads one row of
`usage_month_totals`.

The total is kept by a trigger on `usage_ledger` (insert-only; seven modules
write it), in the inserting transaction, so it is exact and no writer can
forget it. The ledger stays the record. `tamtree_reconcile_usage_month_totals()`
re-sums the current and previous month for every workspace, corrects any row
that differs and returns how many it corrected; the worker's daily
maintenance tick calls it and logs a non-zero result.

Months are UTC calendar months, as the ledger's partitions are. The unpriced
predicate is frozen here from `cost_bands.UNPRICED_PREDICATE` as of this
revision; `test_usage_month_totals.py` fails if the two drift.

Both functions are `SECURITY DEFINER` with a pinned `search_path` (as 0059's
`tamtree_ensure_partition`), so no runtime role needs write access to the table.
It is FORCE RLS like every tenant table, so the owner obeys the policy too: the
trigger sets `app.workspace_id` to the row's own for its upsert and restores the
caller's value after, and the reconcile sets it per workspace.

The backfill runs after `CREATE TRIGGER`, in the same transaction. The trigger's
lock on `usage_ledger` blocks concurrent inserts until commit, so no row is
missed or counted twice.
"""

from alembic import op

revision = "1795400000"
down_revision = "1795300000"
branch_labels = None
depends_on = None

#: `cost_bands.UNPRICED_PREDICATE` at this revision, over `{p}`.
UNPRICED = (
    "{p}cost_source = 'unpriced'"
    " OR ({p}cost_source IS NULL AND ({p}tokens_in > 0 OR {p}tokens_out > 0)"
    " AND COALESCE({p}cost_usd, 0) = 0)"
)

_MONTH = "(date_trunc('month', {ts} AT TIME ZONE 'UTC'))::date"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE usage_month_totals (
            workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            month date NOT NULL,
            spend_usd numeric NOT NULL DEFAULT 0,
            unpriced_calls bigint NOT NULL DEFAULT 0,
            ledger_rows bigint NOT NULL DEFAULT 0,
            updated_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (workspace_id, month)
        )
        """
    )
    op.execute("ALTER TABLE usage_month_totals ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE usage_month_totals FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON usage_month_totals USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    op.execute("GRANT SELECT ON usage_month_totals TO tamtree_app, tamtree_engine, tamtree_ai")

    op.execute(
        f"""
        CREATE FUNCTION tamtree_usage_month_total() RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            caller_ws text := current_setting('app.workspace_id', true);
        BEGIN
            -- The row's own workspace for the upsert, whatever the caller set
            -- (an owner-run path may have set none), then the caller's back.
            PERFORM set_config('app.workspace_id', NEW.workspace_id::text, true);
            INSERT INTO usage_month_totals AS t
                (workspace_id, month, spend_usd, unpriced_calls, ledger_rows)
            VALUES (
                NEW.workspace_id,
                {_MONTH.format(ts="NEW.created_at")},
                COALESCE(NEW.cost_usd, 0),
                CASE WHEN ({UNPRICED.format(p="NEW.")}) THEN 1 ELSE 0 END,
                1
            )
            ON CONFLICT (workspace_id, month) DO UPDATE SET
                spend_usd = t.spend_usd + EXCLUDED.spend_usd,
                unpriced_calls = t.unpriced_calls + EXCLUDED.unpriced_calls,
                ledger_rows = t.ledger_rows + 1,
                updated_at = now();
            PERFORM set_config('app.workspace_id', COALESCE(caller_ws, ''), true);
            RETURN NULL;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION tamtree_usage_month_total() FROM PUBLIC")
    op.execute(
        "CREATE TRIGGER usage_ledger_month_total AFTER INSERT ON usage_ledger"
        " FOR EACH ROW EXECUTE FUNCTION tamtree_usage_month_total()"
    )

    op.execute(
        f"""
        CREATE FUNCTION tamtree_reconcile_usage_month_totals() RETURNS integer
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            ws uuid;
            m date;
            want record;
            have record;
            corrected integer := 0;
        BEGIN
            FOR ws IN SELECT id FROM workspaces LOOP
                PERFORM set_config('app.workspace_id', ws::text, true);
                FOREACH m IN ARRAY ARRAY[
                    {_MONTH.format(ts="now()")},
                    ({_MONTH.format(ts="now()")} - interval '1 month')::date
                ] LOOP
                    -- Lock the total first, then sum: an insert already past its
                    -- trigger has committed before the lock is granted, and one
                    -- after it waits and adds to the corrected figure.
                    INSERT INTO usage_month_totals (workspace_id, month)
                    VALUES (ws, m) ON CONFLICT DO NOTHING;
                    SELECT spend_usd, unpriced_calls, ledger_rows INTO have
                    FROM usage_month_totals WHERE workspace_id = ws AND month = m FOR UPDATE;
                    SELECT COALESCE(SUM(l.cost_usd), 0) AS spend_usd,
                           COUNT(*) FILTER (WHERE {UNPRICED.format(p="l.")}) AS unpriced_calls,
                           COUNT(*) AS ledger_rows
                    INTO want
                    FROM usage_ledger l
                    WHERE l.workspace_id = ws
                      AND l.created_at >= (m::timestamp AT TIME ZONE 'UTC')
                      AND l.created_at < ((m + interval '1 month')::timestamp AT TIME ZONE 'UTC');
                    IF have.spend_usd IS DISTINCT FROM want.spend_usd
                       OR have.unpriced_calls IS DISTINCT FROM want.unpriced_calls
                       OR have.ledger_rows IS DISTINCT FROM want.ledger_rows THEN
                        UPDATE usage_month_totals SET
                            spend_usd = want.spend_usd,
                            unpriced_calls = want.unpriced_calls,
                            ledger_rows = want.ledger_rows,
                            updated_at = now()
                        WHERE workspace_id = ws AND month = m;
                        IF have.ledger_rows > 0 OR want.ledger_rows > 0 THEN
                            corrected := corrected + 1;
                        END IF;
                    END IF;
                END LOOP;
            END LOOP;
            PERFORM set_config('app.workspace_id', '', true);
            RETURN corrected;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION tamtree_reconcile_usage_month_totals() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tamtree_reconcile_usage_month_totals() TO tamtree_engine")

    # Backfill, under the trigger's lock on usage_ledger (see the docstring).
    op.execute("SELECT tamtree_reconcile_usage_month_totals()")


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS usage_ledger_month_total ON usage_ledger")
    op.execute("DROP FUNCTION IF EXISTS tamtree_reconcile_usage_month_totals()")
    op.execute("DROP FUNCTION IF EXISTS tamtree_usage_month_total()")
    op.execute("DROP TABLE IF EXISTS usage_month_totals")
