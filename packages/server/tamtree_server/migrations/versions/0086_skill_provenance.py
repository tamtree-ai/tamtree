"""Skills v1.1 (D-SK4) — `skill_source_refs`: where a skill came from.

One row per skill recording its *origin*, not its last editor: the kind
(`inline`/`git`/`upload`/`paste`/`template`/`generated`), the git coordinates it
was imported from, the commit it was imported at, and the throttled result of
the last upstream check. Provenance is what lets the UI say "from Git:
github.com/blader/humanizer" and "update available" without re-deriving either
from content.

No backfill: skills that predate this table simply have no row, and every
reader treats a missing row as `kind='inline'`. That is cheaper than a
migration and more honest — we do not know where the old ones came from.

`skill_id` is UNIQUE (one origin per skill) so the import path can upsert with
`ON CONFLICT (skill_id) DO UPDATE`.

§10.1 ownership: **owner = server**. Write grants: `tamtree_app` full CRUD (the
`/api/skills` control plane is the only writer). `tamtree_engine`/`tamtree_ai`
get **nothing** — the scan workflow reads `skill_versions.content_md` and never
needs to know where the bytes came from, and a scanner that cannot read
provenance cannot be talked into trusting it.
"""

from alembic import op

revision = "0086"
down_revision = "0085"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE TYPE skill_source_kind AS ENUM"
        " ('inline', 'git', 'upload', 'paste', 'template', 'generated')"
    )
    op.execute(
        "CREATE TYPE skill_upstream_state AS ENUM ('unknown', 'current', 'update_available')"
    )

    op.execute(
        """
        CREATE TABLE skill_source_refs (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          skill_id uuid NOT NULL UNIQUE REFERENCES skills(id) ON DELETE CASCADE,
          kind skill_source_kind NOT NULL,
          repo_url text,
          repo_ref text,
          repo_path text,
          imported_commit_sha text,
          imported_frontmatter_version text,
          last_checked_at timestamptz,
          upstream_commit_sha text,
          upstream_state skill_upstream_state NOT NULL DEFAULT 'unknown',
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # §10.1: composite indexes lead with workspace_id. The list endpoint joins
    # by skill_id (already UNIQUE, so indexed); this one serves "which of my
    # skills have updates waiting".
    op.execute(
        "CREATE INDEX skill_source_refs_workspace_kind_idx"
        " ON skill_source_refs (workspace_id, kind)"
    )

    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE skill_source_refs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE skill_source_refs FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON skill_source_refs USING"
        " (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON skill_source_refs TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON skill_source_refs FROM tamtree_app")
    op.execute("DROP TABLE IF EXISTS skill_source_refs")
    op.execute("DROP TYPE IF EXISTS skill_upstream_state")
    op.execute("DROP TYPE IF EXISTS skill_source_kind")
