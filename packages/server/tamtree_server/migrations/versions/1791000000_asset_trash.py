"""Asset trash and last use (assets deletion plan, AD3.1).

- `deleted_at`: a delete moves an asset to the trash instead of dropping it.
  Every read leaves a trashed row out (dedupe and `Load Asset` by name
  included, or a new run would be handed a row the purge is about to drop).
  The daily trash purge is the only path that hard-deletes rows and bytes.
- `last_used_at`: when a run last produced or reached the asset. `created_at`
  is the first save and never moves, and `run_assets` links vanish with their
  runs, so retention needs the age stored on the row. Backfilled from the
  newest `run_assets` link, else `created_at`; `Save Asset` sets it on insert
  and on a dedupe hit.

Grants (§10.1): the engine role gains UPDATE on `last_used_at` (a dedupe hit
bumps it) and `deleted_at` (retention moves stale outputs to the trash), next
to 0045's `(metadata, updated_at)`. It gains DELETE for the trash purge, which
runs on the worker — fenced by a restrictive policy to rows already in the
trash, so the engine can never remove a live library row.
"""

from alembic import op

revision = "1791000000"
down_revision = "1790570000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE assets ADD COLUMN deleted_at timestamptz")
    op.execute("ALTER TABLE assets ADD COLUMN last_used_at timestamptz")

    # `assets` and `run_assets` FORCE RLS: backfill one workspace at a time.
    op.execute(
        """
        DO $$
        DECLARE ws uuid;
        BEGIN
          FOR ws IN SELECT id FROM workspaces LOOP
            PERFORM set_config('app.workspace_id', ws::text, true);
            UPDATE assets a
               SET last_used_at = COALESCE(
                     (SELECT max(l.created_at) FROM run_assets l WHERE l.asset_id = a.id),
                     a.created_at)
             WHERE a.workspace_id = ws;
          END LOOP;
          PERFORM set_config('app.workspace_id', '', true);
        END $$
        """
    )
    op.execute("ALTER TABLE assets ALTER COLUMN last_used_at SET DEFAULT now()")
    op.execute("ALTER TABLE assets ALTER COLUMN last_used_at SET NOT NULL")

    # The trash listing and the purge read only trashed rows.
    op.execute(
        "CREATE INDEX assets_workspace_trash_idx ON assets (workspace_id, deleted_at)"
        " WHERE deleted_at IS NOT NULL"
    )

    op.execute("GRANT UPDATE (last_used_at, deleted_at) ON assets TO tamtree_engine")
    op.execute("GRANT DELETE ON assets TO tamtree_engine")
    op.execute(
        "CREATE POLICY engine_purges_trash_only ON assets AS RESTRICTIVE"
        " FOR DELETE TO tamtree_engine USING (deleted_at IS NOT NULL)"
    )


def downgrade() -> None:
    op.execute("DROP POLICY engine_purges_trash_only ON assets")
    op.execute("REVOKE DELETE ON assets FROM tamtree_engine")
    op.execute("REVOKE UPDATE (last_used_at, deleted_at) ON assets FROM tamtree_engine")
    op.execute("DROP INDEX assets_workspace_trash_idx")
    op.execute("ALTER TABLE assets DROP COLUMN last_used_at")
    op.execute("ALTER TABLE assets DROP COLUMN deleted_at")
