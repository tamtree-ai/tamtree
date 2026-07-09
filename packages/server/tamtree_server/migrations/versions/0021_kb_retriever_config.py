"""P6.7 retriever configuration surface (WS3, §17.5/§17.6).

Adds the per-KB retrieval knobs the managed `knowledge.search` tool reads as
defaults (each also overridable per call):

- `retriever_top_k` — default number of chunks a search returns (1..50). The
  tool already clamps a per-call `k` to the same range; this is the KB default
  when a call omits `k`.
- `retriever_min_score` — an optional score floor (NULL = no floor). Applied by
  the tool as a post-filter on the returned score. The score scale is
  mode-dependent (dense = 1 - cosine_distance, keyword = ts_rank_cd, hybrid = RRF),
  so a threshold is interpreted against whichever mode ran.
- `retriever_filters` — default metadata equality filters (`{key: value}`) the
  adapter applies to the candidate set (jsonb containment). A per-call `filters`
  map merges over these. `'{}'` = no default filter.

All three are columns on the existing `knowledge_bases` table, so they inherit
its RLS policy and grants (0013) — no new grants needed.
"""

from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE knowledge_bases"
        " ADD COLUMN retriever_top_k integer NOT NULL DEFAULT 5"
        " CONSTRAINT knowledge_bases_retriever_top_k_check"
        " CHECK (retriever_top_k BETWEEN 1 AND 50)"
    )
    op.execute(
        "ALTER TABLE knowledge_bases"
        " ADD COLUMN retriever_min_score double precision"
        " CONSTRAINT knowledge_bases_retriever_min_score_check"
        " CHECK (retriever_min_score IS NULL OR retriever_min_score >= 0)"
    )
    op.execute(
        "ALTER TABLE knowledge_bases"
        " ADD COLUMN retriever_filters jsonb NOT NULL DEFAULT '{}'::jsonb"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS retriever_filters")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS retriever_min_score")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS retriever_top_k")
