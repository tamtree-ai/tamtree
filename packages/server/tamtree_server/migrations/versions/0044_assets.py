"""P14 Phase 1 — the workspace asset library (`assets`).

An `assets` row is a durable, listable, cross-run binary object: an uploaded
brand asset (logo, banner, font, intro/outro clip, music bed) or a
workflow-generated one (everything the `Save Asset` node persists). It is the
fourth object-store namespace (`ws/{ws}/assets/{asset_id}`) — a *library*,
unlike the run-scoped `ws/{ws}/runs/…` transport that the retention purge
(§10.4) reclaims. State the exemption now so `assets/` is never "cleaned up"
by accident; it is included in GDPR erase + workspace deletion (both the row,
via the FK cascade, and the object, via the delete path).

Product decisions folded in (2026-07-18, with the owner): assets are
**immutable** (a revision is a new id with `metadata.supersedes`); `Save Asset`
**dedupes by `content_hash` within a workspace** at write time (a hash match
returns the existing row instead of storing a duplicate) — so `content_hash`
carries a plain lookup index, not a UNIQUE constraint (an explicit override may
intentionally store the same bytes twice). `collection_id` is present but
unused in Phase 1 (tags-only decision: tags live in `metadata.tags[]`).

§10.1 ownership: **owner = server** (the `/api/assets` control plane, the 0040
`widgets` precedent). Write grants: `tamtree_app` full CRUD (the studio Assets
section); `tamtree_engine` **INSERT + SELECT** — the `Save Asset` node runs in
the worker and records run-generated assets through the AssetStore seam, and
`Load/List Asset` read them back, but nodes never update or delete library
rows (immutability + the delete guard live in the app control plane).
"""

from alembic import op

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # IF NOT EXISTS: DBs that applied the pre-renumber `0042_assets` revision
    # already have this table; after the 0042/0043 → 0044/0045 renumber those
    # DBs must re-run this revision (stamp back to 0041 first) without failing.
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS assets (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
          name text NOT NULL,
          kind text NOT NULL
            CHECK (kind IN ('image','video','audio','font','logo','banner','other')),
          mime_type text NOT NULL,
          size_bytes bigint NOT NULL,
          storage_key text NOT NULL,
          metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
          collection_id uuid,
          created_by_run_id uuid,
          content_hash text,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # Listing (§10.1: composite indexes lead with workspace_id) and the
    # write-time dedupe lookup (workspace_id, content_hash).
    op.execute(
        "CREATE INDEX IF NOT EXISTS assets_workspace_kind_created_idx "
        "ON assets (workspace_id, kind, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS assets_workspace_content_hash_idx "
        "ON assets (workspace_id, content_hash) "
        "WHERE content_hash IS NOT NULL"
    )

    # §10.3 RLS template (tenant_isolation on workspace_id, ENABLE + FORCE).
    op.execute("ALTER TABLE assets ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE assets FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        DO $$ BEGIN
          CREATE POLICY tenant_isolation ON assets USING
            (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid);
        EXCEPTION
          WHEN duplicate_object THEN NULL;
        END $$
        """
    )

    # §10.1 ownership map (explicit, never GRANT ALL): the app role runs the
    # `/api/assets` CRUD control plane; the engine role records run-generated
    # assets (`Save Asset`) and reads them back (`Load`/`List Asset`) — INSERT +
    # SELECT only, never UPDATE/DELETE (immutability + the delete guard are
    # app-side).
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON assets TO tamtree_app")
    op.execute("GRANT SELECT, INSERT ON assets TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT, INSERT ON assets FROM tamtree_engine")
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON assets FROM tamtree_app")
    op.execute("DROP TABLE IF EXISTS assets")
