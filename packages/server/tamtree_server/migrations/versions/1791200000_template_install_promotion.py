"""Promotion provenance on `template_installs` (workflow-promote W2.1/W2.4).

Three columns, all additive with defaults, so every existing row reads as what
it was: a plain install that remembered nothing.

- `source_instance` / `source_flow_id` copy the package's `metadata.source`
  (W1.2). They are how a second import of the same workflow finds the flow the
  first one created (D2: provenance first, exact name second). Text rather
  than uuid: the id is the *exporting* instance's, never a key into this
  database, and an instance URL is not a uuid either.
- `bindings` is the slot → target-id map the installer chose (`credentials`,
  `models`), so the next import of the same package pre-fills it instead of
  asking for every credential and model again (G3). Ids only — never secret
  material, which never leaves the `credentials` table.

`template_install_resources.disposition` gains `updated`: a promote-mode
install that wrote a new draft onto a flow the workspace already had. Like
`reused`, the workspace owned that flow first, so no lifecycle operation of
*this* install may delete it (`07 §1`); unlike `reused`, the install did change
it, and the install's detail view should say so.

The index serves the one new lookup: "the latest install in this workspace of
a package exported from that flow".
"""

from alembic import op

revision = "1791200000"
down_revision = "1791100000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE template_installs ADD COLUMN source_instance text")
    op.execute("ALTER TABLE template_installs ADD COLUMN source_flow_id text")
    op.execute(
        "ALTER TABLE template_installs ADD COLUMN bindings jsonb NOT NULL DEFAULT '{}'::jsonb"
    )
    op.execute(
        "CREATE INDEX template_installs_workspace_source_flow_idx"
        " ON template_installs (workspace_id, source_flow_id, created_at DESC)"
        " WHERE source_flow_id IS NOT NULL"
    )
    op.execute(
        "ALTER TABLE template_install_resources"
        " DROP CONSTRAINT template_install_resources_disposition_check"
    )
    op.execute(
        "ALTER TABLE template_install_resources"
        " ADD CONSTRAINT template_install_resources_disposition_check"
        " CHECK (disposition IN ('created', 'reused', 'updated'))"
    )


def downgrade() -> None:
    # An `updated` row has no pre-promotion meaning; the closest is `reused`
    # (the workspace owned the resource first), which keeps uninstall safe.
    op.execute(
        "UPDATE template_install_resources SET disposition = 'reused' WHERE disposition = 'updated'"
    )
    op.execute(
        "ALTER TABLE template_install_resources"
        " DROP CONSTRAINT template_install_resources_disposition_check"
    )
    op.execute(
        "ALTER TABLE template_install_resources"
        " ADD CONSTRAINT template_install_resources_disposition_check"
        " CHECK (disposition IN ('created', 'reused'))"
    )
    op.execute("DROP INDEX IF EXISTS template_installs_workspace_source_flow_idx")
    op.execute("ALTER TABLE template_installs DROP COLUMN IF EXISTS bindings")
    op.execute("ALTER TABLE template_installs DROP COLUMN IF EXISTS source_flow_id")
    op.execute("ALTER TABLE template_installs DROP COLUMN IF EXISTS source_instance")
