"""P6.3 per-KB vector store choice + HNSW ANN indexing (§17.5).

Two changes land together because they share the same motivation — making
retrieval production-grade beyond the single exact-scan pgvector default:

1. `knowledge_bases.vector_store` (default 'pgvector') records which registered
   `VectorStoreAdapter` backs each KB, so a workspace can point a KB at Qdrant
   or another external store while others stay on the built-in pgvector. The
   column rides the already-granted `knowledge_bases` table (§10.1), so no
   grant changes are needed.

2. HNSW partial expression indexes on `kb_chunks`. Migration 0013 deferred ANN
   indexing: the shared `embedding` column is dimensionless (`vector`), so a
   single fixed-dimension HNSW index isn't expressible, and per-KB index DDL
   would need owner privileges the §10.1 worker roles deliberately lack. Both
   blockers dissolve here — the migration runs as the schema owner, and a
   *partial* index per known dimension (`WHERE vector_dims(embedding) = D` over
   the expression `embedding::vector(D)`) gives each dimension its own
   correctly-typed HNSW index while keeping one physical table. The dimension
   set mirrors `pgvector_adapter._HNSW_DIMS` (kept in sync by hand); 8 is the
   deterministic fake dev/test embedding profile, the rest are the common
   production embedding widths (MiniLM 384, …, OpenAI 1536/3072). A KB whose
   dimension is not in the set keeps working via exact cosine scan.

   pgvector caps an HNSW index over `vector` at 2000 dimensions, so widths above
   that (3072, OpenAI text-embedding-3-large) index the half-precision `halfvec`
   projection instead (HNSW cap 4000). Recall is effectively unchanged — the
   fp16 rounding is far below embedding noise — and the adapter mirrors the same
   cast in its ORDER BY so the planner still uses the index.
"""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

# Kept in sync with pgvector_adapter._HNSW_DIMS — see that module's comment.
HNSW_DIMS = (8, 384, 512, 768, 1024, 1536, 3072)
# pgvector's HNSW index over `vector` tops out at 2000 dims; wider embeddings
# use the `halfvec` projection (HNSW cap 4000). Mirrored in pgvector_adapter.
HNSW_MAX_VECTOR_DIM = 2000


def _index_ops(dim: int) -> tuple[str, str]:
    """`(vector_type, ops_class)` for the HNSW index on `dim`-wide embeddings."""
    if dim > HNSW_MAX_VECTOR_DIM:
        return "halfvec", "halfvec_cosine_ops"
    return "vector", "vector_cosine_ops"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN vector_store text NOT NULL DEFAULT 'pgvector'"
    )
    # One partial HNSW index per known embedding width. The expression and the
    # partial predicate must match the adapter's dense SQL exactly for the
    # planner to use the index (see pgvector_adapter._dense_order_expr).
    for dim in HNSW_DIMS:
        vec_type, ops = _index_ops(dim)
        op.execute(
            f"CREATE INDEX kb_chunks_hnsw_d{dim} ON kb_chunks"
            f" USING hnsw ((embedding::{vec_type}({dim})) {ops})"
            f" WHERE vector_dims(embedding) = {dim}"
        )


def downgrade() -> None:
    for dim in HNSW_DIMS:
        op.execute(f"DROP INDEX IF EXISTS kb_chunks_hnsw_d{dim}")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS vector_store")
