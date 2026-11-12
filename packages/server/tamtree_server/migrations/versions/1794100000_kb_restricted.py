"""knowledge-plugins G2: restricted knowledge bases.

`restricted` marks a knowledge base whose passages are not for everyone an
agent talks to. A restricted base is searched only on behalf of a known end
user (the run's principal), and only through a source that can filter by who
is asking: a vector store reads each chunk's `allowed_principals` metadata, a
provider must declare `acl`. Anything else is refused, never searched.

`false` — every existing row and the default — is the behaviour before G2.
"""

from alembic import op

revision = "1794100000"
down_revision = "1794000000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN restricted boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS restricted")
