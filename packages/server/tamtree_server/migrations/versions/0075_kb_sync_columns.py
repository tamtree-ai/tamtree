"""P6.1 (D-K7): scheduled re-sync — the schedule on the KB, the change
detection on the document.

All four columns are additive with defaults (BC2), and the defaults are chosen
so an existing installation behaves exactly as it did until someone opts in.

**`knowledge_bases.sync_frequency`** defaults to `'manual'`, which is the
pre-P6.1 behaviour spelled out: nothing re-ingests unless a user asks. The
sweep's scan predicate excludes `'manual'`, so a KB that never opts in is never
even considered — the feature ships off, per KB, rather than on with an opt-out.

**`knowledge_bases.last_synced_at`** is NULL for every existing KB, and NULL
reads as "never swept", which makes the first tick after a KB opts in eligible
immediately. The alternative (defaulting to `now()`) would silently delay the
first sync by a whole period, which looks like the setting not working.

**`kb_documents.content_hash`** is the sha256 of the bytes an ingest fetched,
and **`config_fingerprint`** is the sha256 of the settings that decide what
those bytes become (embedding profile, chunk strategy/target/overlap, field
map — prep config and DOM selectors join it in P6.2/P7.3). Equal on both ⇒ the
re-ingest would produce byte-identical chunks and vectors, so it is skipped
before parsing rather than after embedding, which is where the cost is.

Both default to `''` rather than NULL, and `''` means "nothing recorded yet".
That is deliberately *not* a hash that could collide with a real one: a
document ingested before this release has no recorded hash, so its next sync
takes the full path once and records both. Same posture as 0073's
`embed_model` — no backfill inventing a fact about bytes nobody re-fetched.

No CHECK constraint on `sync_frequency` naming values would be wrong here — the
set is closed, platform-owned and vendor-free (`manual|6h|daily|weekly`), so
unlike a vendor list (BC5) it does not grow per integration. The API validates
against the same set with a pattern, and the CHECK is the backstop for writers
that are not the API.
"""

from alembic import op

revision = "0075"
down_revision = "0074"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN sync_frequency text NOT NULL DEFAULT 'manual'"
    )
    op.execute(
        "ALTER TABLE knowledge_bases ADD CONSTRAINT knowledge_bases_sync_frequency_check"
        " CHECK (sync_frequency IN ('manual', '6h', 'daily', 'weekly'))"
    )
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN last_synced_at timestamptz NULL")
    op.execute("ALTER TABLE kb_documents ADD COLUMN content_hash text NOT NULL DEFAULT ''")
    op.execute("ALTER TABLE kb_documents ADD COLUMN config_fingerprint text NOT NULL DEFAULT ''")


def downgrade() -> None:
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS config_fingerprint")
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS content_hash")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS last_synced_at")
    op.execute(
        "ALTER TABLE knowledge_bases DROP CONSTRAINT IF EXISTS knowledge_bases_sync_frequency_check"
    )
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS sync_frequency")
