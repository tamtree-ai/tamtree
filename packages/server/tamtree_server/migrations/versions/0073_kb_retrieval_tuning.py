"""P1.1 (D-K1, D-K2): per-KB retrieval tuning — hybrid weight + distance metric.

Two columns, both chosen so that every KB that exists before this migration
retrieves *identically* after it (BC1).

`retriever_hybrid_alpha` is the neural weight: 0 leans entirely on keywords, 1
entirely on meaning. It is **nullable with no default**, and that is the whole
BC1 argument rather than an oversight. NULL means "unweighted", which the fusion
binds as 0.5/0.5 — and a uniform weight scales every fused RRF score by the same
factor, so it preserves ordering exactly. A `DEFAULT 0.5` would have been the
same arithmetic but a different claim: it would say every existing KB had chosen
a balance, when what is true is that none of them has expressed one yet. The
distinction is visible in the UI, which shows an untouched slider rather than
one parked in the middle.

`distance_metric` is NOT NULL DEFAULT 'cosine' because the opposite is true
there — cosine is not an absent choice, it is what every existing KB has been
computing since 0013, so backfilling it states a fact rather than inventing one.

The CHECK on the metric lists three values and **no vendor name** (BC5): these
are the platform's own vocabulary, which each adapter maps onto its store's
terms and declares through `AdapterCapabilities.fixed_metric`. A migration that
named stores would need editing every time one was added, which is precisely the
failure mode BC5 exists to prevent.

Both are plain additive column adds (BC2). No index: `distance_metric` is read
on the KB row already being fetched for retriever config, never filtered on.
"""

from alembic import op

revision = "0073"
down_revision = "0072"
branch_labels = None
depends_on = None

_METRICS = ("cosine", "dot", "l2")


def upgrade() -> None:
    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN retriever_hybrid_alpha real NULL"
        " CONSTRAINT knowledge_bases_retriever_hybrid_alpha_check"
        " CHECK (retriever_hybrid_alpha >= 0 AND retriever_hybrid_alpha <= 1)"
    )
    values = ", ".join(f"'{metric}'" for metric in _METRICS)
    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN distance_metric text NOT NULL DEFAULT 'cosine'"
        " CONSTRAINT knowledge_bases_distance_metric_check"
        f" CHECK (distance_metric IN ({values}))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS distance_metric")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS retriever_hybrid_alpha")
