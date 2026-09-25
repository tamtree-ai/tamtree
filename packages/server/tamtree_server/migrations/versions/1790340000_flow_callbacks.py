"""`flow_callbacks` + `callback_deliveries`: tell an app when its run
finishes or needs a person (engine API E1-E3).

- `flow_callbacks` — where one flow's run edges are POSTed, and the secret
  they are signed with (sealed by the workspace's envelope key, §7). Its own
  table, not flow settings: it is deployment config, not flow logic, so it is
  never versioned by publish, exported in a template or carried by git sync. A
  staging copy of a flow must not call production.
- `callback_deliveries` — one row per delivery id a receiver answered 2xx to.
  The delivery activity checks it before sending, so a retry after a
  successful send (a worker that died before reporting back) is not a second
  POST. At-least-once still holds for a crash between the send and this row,
  which is why receivers dedup on `X-Tamtree-Delivery` too.

Grants (§10.1): the app role manages callbacks (`/v1/flows/{id}/callback`)
and reads deliveries; the engine role reads callbacks and records deliveries.
"""

from alembic import op

revision = "1790340000"
down_revision = "1790330000"
branch_labels = None
depends_on = None


def _tenant_isolation(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {table} USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE flow_callbacks (
          flow_id uuid PRIMARY KEY REFERENCES flows(id) ON DELETE CASCADE,
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          url text NOT NULL,
          secret_ciphertext bytea NOT NULL,
          enabled boolean NOT NULL DEFAULT true,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX flow_callbacks_workspace_idx ON flow_callbacks (workspace_id)")
    _tenant_isolation("flow_callbacks")

    op.execute(
        """
        CREATE TABLE callback_deliveries (
          delivery_id text PRIMARY KEY,
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          run_id uuid NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
          event text NOT NULL,
          status_code int NOT NULL,
          delivered_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX callback_deliveries_workspace_run_idx"
        " ON callback_deliveries (workspace_id, run_id)"
    )
    _tenant_isolation("callback_deliveries")

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON flow_callbacks TO tamtree_app")
    op.execute("GRANT SELECT ON flow_callbacks TO tamtree_engine")
    op.execute("GRANT SELECT ON callback_deliveries TO tamtree_app")
    op.execute("GRANT SELECT, INSERT ON callback_deliveries TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT, INSERT ON callback_deliveries FROM tamtree_engine")
    op.execute("REVOKE SELECT ON callback_deliveries FROM tamtree_app")
    op.execute("REVOKE SELECT ON flow_callbacks FROM tamtree_engine")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON flow_callbacks FROM tamtree_app")
    op.execute("DROP TABLE callback_deliveries")
    op.execute("DROP TABLE flow_callbacks")
