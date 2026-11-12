"""knowledge-plugins H2: draft knowledge bases.

The create page is a numbered wizard that saves as you go. What it has saved
before Finish is a **draft**: it is listed, flagged, and can be picked up again,
but nothing can use it — agents cannot attach it and no search, workflow node or
index step will touch it.

- `status`: `draft` while the wizard is in progress, `active` once published.
  `active` — every existing row and the default — is the behaviour before H2.
- `draft`: the wizard's own state (which step, the use-case card, the staged
  source and its asset ids), so a draft reopens where it was left. Cleared on
  publish; never read by retrieval or ingest.
"""

from alembic import op

revision = "1794300000"
down_revision = "1794200000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN status text NOT NULL DEFAULT 'active'"
        " CONSTRAINT knowledge_bases_status CHECK (status IN ('draft', 'active'))"
    )
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN draft jsonb NOT NULL DEFAULT '{}'::jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS draft")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS status")
