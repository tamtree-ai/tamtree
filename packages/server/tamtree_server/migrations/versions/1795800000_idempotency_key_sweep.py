"""Delete expired `idempotency_keys` rows.

Each row keeps a tool call's full result as JSON so a retried call can be
answered without running the tool again. Reads already ignore a row past its
`expires_at`, but nothing ever deleted one, so the table grew with every
idempotent tool call for the life of the install.

`tamtree_sweep_idempotency_keys(max_rows)` deletes up to `max_rows` expired
rows and returns how many it deleted. The daily partition-maintenance tick
calls it. It is `SECURITY DEFINER` with a pinned `search_path`, like the
reconcile functions, because the worker's login may not delete from the table.
The table forces row-level security even for its owner, so the function sets
each workspace in turn, as the reconcile functions do.

Additive: the previous release never calls it.
"""

from alembic import op

revision = "1795800000"
down_revision = "1795700000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION tamtree_sweep_idempotency_keys(max_rows integer) RETURNS integer
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            ws uuid;
            gone integer;
            deleted integer := 0;
        BEGIN
            FOR ws IN SELECT id FROM workspaces LOOP
                EXIT WHEN deleted >= max_rows;
                PERFORM set_config('app.workspace_id', ws::text, true);
                DELETE FROM idempotency_keys WHERE id IN (
                    SELECT id FROM idempotency_keys
                    WHERE workspace_id = ws AND expires_at <= now()
                    LIMIT max_rows - deleted
                );
                GET DIAGNOSTICS gone = ROW_COUNT;
                deleted := deleted + gone;
            END LOOP;
            PERFORM set_config('app.workspace_id', '', true);
            RETURN deleted;
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION tamtree_sweep_idempotency_keys(integer) FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION tamtree_sweep_idempotency_keys(integer) TO tamtree_engine"
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS tamtree_sweep_idempotency_keys(integer)")
