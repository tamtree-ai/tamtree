"""`run_assets`: which runs reached which library assets (engine API D1).

`assets.created_by_run_id` names the run that first wrote the bytes, and only
that run. `Save Asset` dedupes on content hash, so a later run producing
identical bytes gets the existing row back and leaves no trace of itself — a
replayed render would have no assets of its own. `GET /v1/runs/{id}/assets`
needs "what did this run produce", so every save now links the run to the row
it resolved to, deduped or not.

- FKs cascade from both sides: deleting a run (privacy erase, retention) or an
  asset drops its links; nothing else needs to know the table exists.
- Backfilled from `created_by_run_id` for runs that still exist. `assets` and
  `runs` both FORCE RLS, so the owner reads them one workspace at a time with
  `app.workspace_id` set, the same fence every other reader goes through.

Grants (§10.1): the engine role inserts a link as `Save Asset` writes, and
reads, as it does `assets`; the app role only reads. Neither needs DELETE: the
cascades run as the table owner.
"""

from alembic import op

revision = "1790330000"
down_revision = "1789900000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE run_assets (
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          run_id uuid NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
          asset_id uuid NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (run_id, asset_id)
        )
        """
    )
    # `/v1/assets/{id}/content` asks "is this asset linked to any run?".
    op.execute("CREATE INDEX run_assets_workspace_asset_idx ON run_assets (workspace_id, asset_id)")

    op.execute("ALTER TABLE run_assets ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE run_assets FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON run_assets USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    op.execute(
        """
        DO $$
        DECLARE ws uuid;
        BEGIN
          FOR ws IN SELECT id FROM workspaces LOOP
            PERFORM set_config('app.workspace_id', ws::text, true);
            INSERT INTO run_assets (workspace_id, run_id, asset_id, created_at)
            SELECT a.workspace_id, a.created_by_run_id, a.id, a.created_at
              FROM assets a JOIN runs r ON r.id = a.created_by_run_id
             WHERE a.workspace_id = ws
            ON CONFLICT DO NOTHING;
          END LOOP;
          PERFORM set_config('app.workspace_id', '', true);
        END $$
        """
    )

    op.execute("GRANT SELECT, INSERT ON run_assets TO tamtree_engine")
    op.execute("GRANT SELECT ON run_assets TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON run_assets FROM tamtree_app")
    op.execute("REVOKE SELECT, INSERT ON run_assets FROM tamtree_engine")
    op.execute("DROP TABLE run_assets")
