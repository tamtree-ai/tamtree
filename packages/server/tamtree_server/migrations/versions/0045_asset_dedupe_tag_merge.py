"""P14 Phase 1 review (R7) — let the engine role merge tags on a dedupe hit.

`Save Asset` dedupes by `content_hash` within a workspace: a re-save of
identical bytes returns the existing row instead of storing a duplicate. The
original design discarded the new call's metadata, so a re-save that added a
tag (`tags: ['approved']`) left the tag off the row and List-by-tag missed it.

The fix set-unions the new tags into the existing row's `metadata.tags`. That
is a targeted UPDATE from the `Save Asset` node, which runs as the engine role
— granted INSERT + SELECT only by 0044. This adds a **column-scoped** UPDATE on
`(metadata, updated_at)` so the engine can merge tags and bump the timestamp,
but still cannot rewrite name/kind/bytes/provenance (asset immutability holds).

§10.1 ownership stays: owner = server. The engine grant is now
INSERT + SELECT + UPDATE(metadata, updated_at); the app role keeps full CRUD.
"""

from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT UPDATE (metadata, updated_at) ON assets TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (metadata, updated_at) ON assets FROM tamtree_engine")
