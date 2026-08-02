"""P7.3 (D-K14, D-K16): where a knowledge base says what to do to a document
before it is chunked.

One additive jsonb column with a `'{}'` default (BC2), which reads as "no
preparation" — byte-identical to every ingest before this. The per-source
override rides in `kb_documents.source_config` and needs no column of its own:
that dict is already the document's own configuration, and a second column would
mean two places to look for one answer.

A jsonb blob rather than five typed columns because the block is a closed set
that varies *together*: `mode: summarize` gives `profile`/`prompt`/`output`
meaning and `mode: code` gives `script` meaning, so typed columns would be five
nullable fields with an implicit CHECK nobody writes. It is also read as a whole,
hashed as a whole into the config fingerprint, and edited as a whole by one
settings card.

**No CHECK on `mode`.** The valid set is `PREP_MODES` in
`tamtree_nodes.prep`, the API validates against it, and an unknown value falls
back to `none` on the ingest path — a constraint here would add a third place
that has to agree, and a migration per mode added later.
"""

from alembic import op

revision = "0077"
down_revision = "0076"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN prep jsonb NOT NULL DEFAULT '{}'::jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS prep")
