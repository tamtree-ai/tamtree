"""`templates` — a workspace's own published catalog (Wave B, B1).

Wave A's catalog served one tier: the packages bundled with the product. This
is the second, and the first one a workspace writes. Publishing exports a flow
with its dependency closure, scans it for secrets, stores the zip, and records
a row here; the catalog endpoint then serves it under the `workspace` tier to
that workspace only.

**Single-version, by `UNIQUE (workspace_id, name)`.** The obvious alternative —
keying on `(workspace_id, name, version)` — ships multi-version storage with no
endpoint to manage it, no UI able to tell two versions apart, and the same
template appearing three times on the wall. Publishing a changed template is
unpublish-then-republish in v1, and the publish endpoint's 422 says so in
words. Versioning gets designed properly in v1.1 rather than inherited from a
schema nobody designed (`03` §5, `06 §2 #6`).

`slug` is stored rather than derived at read time because it is the other
uniqueness axis: two different names can slugify to the same catalog id
(`Support Crew` and `support-crew`), and a `UNIQUE (workspace_id, slug)` turns
that into a 409 naming the conflicting row instead of two entries that collide
in the URL space.

`package_key` is an object-store key (§10.1: `*_ref`/key columns are keys, not
bytes) — the published zip stays in the object store, and this table holds only
what the catalog wall needs to render without fetching it.

§10.1 ownership: `templates` is already listed under the **server** package
with `tamtree_app` write grants, so this migration adds the table beneath an
ownership row that predates it rather than introducing an unowned table. RLS on
`workspace_id`, following `0089`.
"""

from alembic import op

revision = "1789511035"
down_revision = "0099"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Distinct from `template_source_kind` (0089), which records how an import
    # *arrived* (gallery/url/file). This records which catalog tier a row
    # belongs to. `builtin` is unused today — the bundled tier is read off disk,
    # not out of this table — and is here so Wave C's federated rows have a
    # value to take without a second migration.
    op.execute("CREATE TYPE template_source AS ENUM ('builtin', 'imported', 'workspace')")

    op.execute(
        """
        CREATE TABLE templates (
          id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name         text NOT NULL,
          slug         text NOT NULL,
          version      text NOT NULL,
          manifest     jsonb NOT NULL,
          catalog      jsonb NOT NULL,
          shape        jsonb,
          source       template_source NOT NULL DEFAULT 'workspace',
          source_url   text,
          package_key  text NOT NULL,
          published_by uuid REFERENCES users(id) ON DELETE SET NULL,
          published_at timestamptz NOT NULL DEFAULT now(),
          created_at   timestamptz NOT NULL DEFAULT now(),
          updated_at   timestamptz NOT NULL DEFAULT now(),
          CONSTRAINT templates_workspace_name_key UNIQUE (workspace_id, name),
          CONSTRAINT templates_workspace_slug_key UNIQUE (workspace_id, slug)
        )
        """
    )
    # §10.1: composite indexes lead with workspace_id. This one serves the
    # catalog wall's "workspace tier, newest first".
    op.execute(
        "CREATE INDEX templates_workspace_published_idx"
        " ON templates (workspace_id, published_at DESC)"
    )

    op.execute("ALTER TABLE templates ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE templates FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON templates USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON templates TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON templates FROM tamtree_app")
    op.execute("DROP TABLE IF EXISTS templates")
    op.execute("DROP TYPE IF EXISTS template_source")
