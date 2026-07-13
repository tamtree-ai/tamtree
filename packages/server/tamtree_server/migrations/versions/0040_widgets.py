"""P8.4 widgets (WS6): the embeddable widget config table.

A `widgets` row is a workspace's published entry point onto a crew flow —
the studio widget builder writes it (control plane, engine role, 0034
precedent) and the public `/v1/widgets/{id}` runtime reads it. Like
`webhooks` (0004), the runtime must answer "which workspace owns this
widget id" *before* any workspace context exists, so this adds a
SELECT-only policy keyed by `app.widget_id` — set per-transaction by the
widget ingress routes only, so exactly the one requested row becomes
readable. With neither `app.workspace_id` nor `app.widget_id` present the
table still reads as 0 rows (FORCE RLS).

`allowed_origins` is the per-widget origin allowlist enforced at the session
mint endpoint (SEC-E4); `config` holds only non-secret display settings
(mode/theme/greeting/title) — no secret ever lives here (no widget payload
carries secrets, WS6). `widget_type` is `chat` in v1.0 (form/button = v1.1,
§14.1).
"""

from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE widgets (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          flow_id uuid NOT NULL REFERENCES flows(id) ON DELETE CASCADE,
          name text NOT NULL,
          widget_type text NOT NULL DEFAULT 'chat',
          allowed_origins jsonb NOT NULL DEFAULT '[]'::jsonb,
          config jsonb NOT NULL DEFAULT '{}'::jsonb,
          rate_limit_rpm integer,
          is_active boolean NOT NULL DEFAULT true,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX widgets_workspace_id_idx ON widgets (workspace_id)")
    op.execute("CREATE INDEX widgets_flow_id_idx ON widgets (flow_id)")
    op.execute("ALTER TABLE widgets ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE widgets FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON widgets USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    # Public, pre-auth lookup by id for the `/v1/widgets/{id}` runtime — the id
    # is a bare uuid the embed exposes, so this exposes only display config +
    # the origin allowlist, never secrets (no secret column exists).
    op.execute(
        "CREATE POLICY widget_public_lookup ON widgets FOR SELECT USING "
        "(id = NULLIF(current_setting('app.widget_id', true), '')::uuid)"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON widgets TO tamtree_app, tamtree_engine")
    # The public widget runtime resolves each visitor to a durable `end_users`
    # identity (P6.4, channel `widget`) before starting a crew run, so — like
    # the webhook ingress — it runs on the engine role and now needs to create
    # identities, not only read them (0018 granted the engine SELECT only).
    op.execute("GRANT INSERT ON end_users, end_user_identities TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE INSERT ON end_users, end_user_identities FROM tamtree_engine")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON widgets FROM tamtree_app, tamtree_engine")
    op.execute("DROP TABLE IF EXISTS widgets")
