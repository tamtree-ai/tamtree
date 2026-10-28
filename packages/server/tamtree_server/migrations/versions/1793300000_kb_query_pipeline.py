"""knowledge-plugins D3: a knowledge base's query pipeline, as data.

`query_pipeline` names the query transforms a search of this KB runs before it
retrieves, in order, and how much this KB counts in a federated search:

    {"transforms": [{"name": "condense", "params": {...}},
                    {"name": "multi_query", "params": {"n": 3}}, ...],
     "profile": "",      # chat model profile for the transforms; "" = default
     "weight": 1.0}      # this KB's weight in fusion

NULL — every existing row, and the default — means no transforms and weight
1.0: the question is searched exactly as asked, as before. A caller may
override `transforms` per search.
"""

from alembic import op

revision = "1793300000"
down_revision = "1793200000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN query_pipeline jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS query_pipeline")
