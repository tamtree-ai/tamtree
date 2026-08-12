"""Template provenance — `template_installs` + `template_install_resources`.

Records **origin, not ownership** for an import — the same rule
`skill_source_refs` already follows (migration `0086`: "where a skill came
from … its *origin*, not its last editor"). An imported resource is a draft
the workspace owns and edits freely; nothing here creates a managed-by
relationship, an update channel, or an uninstall verb.

Two tables, because one import produces many resources: `template_installs`
is the event (one row per `POST /api/templates/import`), and
`template_install_resources` is what it created (one row per resource, across
all nine `InstallResult` maps except `skill_versions`, which is a second map
over the same skills as `skills`).

`resource_id` is deliberately not a foreign key: the eight kinds
(Flow/Agent/Skill/Persona/KnowledgeBase/Policy/KnowledgeSource/Node) live in
eight different tables, and a polymorphic column cannot carry a real FK.
Splitting into eight typed nullable columns to get one would trade a readable
schema for referential integrity this table does not actually want — rows are
meant to **survive** the resource. Deleting an imported flow does not delete
its provenance row; the package's resource list then renders that entry as a
tombstone ("`triage-flow` (deleted)") instead of a broken link or a silently
shrinking count. `template_installs` cascades from `workspaces` only.

No backfill: imports that predate this migration have no rows, and every
reader treats absent provenance as "origin unknown" — cheaper than a
migration and more honest, since we genuinely do not know.

§10.1 ownership: **owner = server**. Write grants: `tamtree_app` full CRUD —
the `/api/templates` control plane is the only writer. `tamtree_engine` and
`tamtree_ai` get **nothing**: the engine executes flows and never needs to
know where they came from, and a runtime that cannot read provenance cannot
be talked into trusting it. RLS on `workspace_id`, following `0086`.
"""

from alembic import op

revision = "0089"
down_revision = "0088"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE TYPE template_source_kind AS ENUM ('gallery', 'url', 'file')")

    op.execute(
        """
        CREATE TABLE template_installs (
          id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id        uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          package_name        text NOT NULL,
          package_version     text NOT NULL,
          source_kind         template_source_kind NOT NULL,
          source_ref          text,
          acknowledged_grants boolean NOT NULL DEFAULT false,
          imported_by         uuid REFERENCES users(id) ON DELETE SET NULL,
          created_at          timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # §10.1: composite indexes lead with workspace_id — this serves the
    # "installs newest first" list (A3).
    op.execute(
        "CREATE INDEX template_installs_workspace_created_idx"
        " ON template_installs (workspace_id, created_at DESC)"
    )

    op.execute(
        """
        CREATE TABLE template_install_resources (
          id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          install_id   uuid NOT NULL REFERENCES template_installs(id) ON DELETE CASCADE,
          kind         text NOT NULL,
          slug         text NOT NULL,
          resource_id  uuid NOT NULL,
          created_at   timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX template_install_resources_install_idx"
        " ON template_install_resources (install_id)"
    )
    # The reverse-direction lookup (A4: "where did this resource come from"),
    # and what keeps the origin chip from being a table scan.
    op.execute(
        "CREATE INDEX template_install_resources_lookup_idx"
        " ON template_install_resources (workspace_id, kind, resource_id)"
    )

    for table in ("template_installs", "template_install_resources"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} USING"
            " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
        )
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO tamtree_app")


def downgrade() -> None:
    for table in ("template_install_resources", "template_installs"):
        op.execute(f"REVOKE SELECT, INSERT, UPDATE, DELETE ON {table} FROM tamtree_app")
        op.execute(f"DROP TABLE IF EXISTS {table}")
    op.execute("DROP TYPE IF EXISTS template_source_kind")
