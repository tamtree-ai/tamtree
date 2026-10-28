"""knowledge-plugins C3 (ADR D2): a knowledge base's ingest pipeline, as data.

`pipeline` names the parser, the chunker and the ordered enrichers a KB's
documents go through, and what to do when one of them fails:

    {"parser": {"name": ..., "params": {...}} | null,
     "chunker": {"name": ..., "params": {...}} | null,
     "enrichers": [{"name": ..., "params": {...}}, ...],
     "on_error": "fallback" | "fail"}

NULL — every existing row, and the default — means the built-in behaviour
exactly as before: a parser chosen by mime type, `chunk_strategy`, no enrichers.
`prep` stays its own column and its own step (decided 2026-10-28): redaction,
summarize and code run on the whole document before chunking, which is where
they have to run.
"""

from alembic import op

revision = "1793200000"
down_revision = "1793100000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN pipeline jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS pipeline")
