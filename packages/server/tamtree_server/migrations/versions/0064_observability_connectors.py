"""OB2-T11: per-workspace observability connectors — where *this* workspace's
traces go.

Until now export was an operator-only act (D7): one process-global OTel
exporter, configured from the environment, aimed at one collector. This table
is the second authority OB2-D6 introduces — a workspace admin naming their own
vendor — and it exists **only** inside the bounds the operator allows:
`TAMTREE_WORKSPACE_EXPORT=1` on the instance, an entitlement the platform may
withhold, and admin-only, audited writes. The row is the workspace's yes; it is
not sufficient on its own.

**Data, not code (OB2-D5).** `preset` names an in-repo spec
(`observability_presets.py`) that supplies the endpoint shape and the header
recipe; the row supplies the endpoint and points at a credential. Adding a
vendor is a preset, not an integration, so nothing here is vendor-specific.

**Credential custody (OB2-D7).** The auth material never lands in this table —
`credential_id` points into `credentials`, where it stays envelope-encrypted
and is decrypted only in an exporting process. `ON DELETE SET NULL` follows the
convention 0002 (`connections`) and 0016 (`mcp_servers`) set: deleting a
credential must not be blocked by a connector, and a connector without one
simply cannot build headers, so it stops exporting rather than exporting
unauthenticated.

**`options`** carries the non-secret, per-connector preset parameters that are
not credentials and not the endpoint — LangSmith's project name is the reason
it exists. It is deliberately a small jsonb rather than a column per vendor,
because the alternative is a schema change per preset, which is exactly what
OB2-D5 rules out.

§10.1: the admin API owns the writes (`tamtree_app`); every runtime role reads,
because both the API and the worker export spans and each must load the routing
table for itself.
"""

from alembic import op

revision = "0064"
down_revision = "0063"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE observability_connectors (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          -- Names a spec in observability_presets.py. Not a CHECK: the preset
          -- catalog is in-repo data that gains entries between migrations, and
          -- a row naming an unknown preset is refused at the API and skipped by
          -- the exporter (a constraint here would make adding a preset a
          -- migration, defeating OB2-D5).
          preset text NOT NULL,
          -- Full OTLP/HTTP traces URL as it will be POSTed to, resolved from the
          -- preset at write time. Stored resolved so the exporter never has to
          -- re-derive it, and re-validated against the egress policy when the
          -- exporter is built (config-time validation alone is TOCTOU).
          endpoint text NOT NULL,
          credential_id uuid REFERENCES credentials(id) ON DELETE SET NULL,
          options jsonb NOT NULL DEFAULT '{}'::jsonb,
          enabled boolean NOT NULL DEFAULT true,
          -- OB2-D7: prompt/response text rides an exported span only when this
          -- connector says so *and* the workspace's own capture is on. Default
          -- off — the same posture as TAMTREE_OTEL_CONTENT for the operator.
          export_content boolean NOT NULL DEFAULT false,
          created_by uuid REFERENCES users(id) ON DELETE SET NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          CONSTRAINT observability_connectors_name_key UNIQUE (workspace_id, name)
        )
        """
    )
    # The exporter's own lookup: every enabled connector for one workspace.
    op.execute(
        "CREATE INDEX observability_connectors_enabled_idx"
        " ON observability_connectors (workspace_id, enabled)"
    )

    op.execute("ALTER TABLE observability_connectors ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE observability_connectors FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON observability_connectors USING "
        "(workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    op.execute(
        "GRANT SELECT ON observability_connectors TO tamtree_app, tamtree_engine, tamtree_ai"
    )
    op.execute("GRANT INSERT, UPDATE, DELETE ON observability_connectors TO tamtree_app")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS observability_connectors")
