"""P5 (D-K5, §9 WS3): what a model profile is *for*, and per-KB re-ranking.

One migration for the whole phase, as the plan asks and as this branch's own
0066 collision argues for independently.

**`model_profiles.modality`** (`chat` | `embedding` | `rerank`, default `chat`).
Every profile has been implicitly a chat profile since P4.1 — `test_connection`
probes with a completion, and the models page offers no other kind — while
`embed_texts` has quietly resolved profiles through the same table. The result
is a knowledge base that can point its `embed_profile` at a chat model and fail
at ingest with a provider error nobody can act on ("Unable to determine bedrock
embedding provider" is the real one, from this repo's own dev workspace). The
column is what lets the KB picker offer only models that can embed, and what
lets the probe use the right call.

Defaulting to `chat` is the honest backfill: every existing row was created
through a UI that only made chat profiles. A profile that was *actually* being
used to embed keeps working — nothing reads `modality` at call time, only at
pick time — and its owner can relabel it.

**`knowledge_bases.rerank_profile` / `rerank_top_n`** (both NULL) carry the
per-KB re-ranking defaults for 5.2. NULL means "no re-ranking", which is the
behaviour every existing KB has, so BC1 holds by construction rather than by
argument: a KB with an untouched config runs exactly the pipeline it ran before.

Additive throughout (BC2): two new nullable columns and one new column with a
default, no backfill, no index. `model_profiles` is small (one row per model a
workspace uses), so the CHECK is validated on a table where that costs nothing.
"""

from alembic import op

revision = "0072"
down_revision = "0071"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE model_profiles ADD COLUMN modality text NOT NULL DEFAULT 'chat'")
    op.execute(
        "ALTER TABLE model_profiles ADD CONSTRAINT model_profiles_modality_check"
        " CHECK (modality IN ('chat', 'embedding', 'rerank'))"
    )
    # No vendor and no provider name in either column or constraint (BC5): what
    # is recorded is the *kind of work* a profile does, which is a platform
    # concept, and which providers can do it is LiteLLM's problem at call time.
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN rerank_profile text")
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN rerank_top_n integer")


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS rerank_top_n")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN IF EXISTS rerank_profile")
    op.execute("ALTER TABLE model_profiles DROP CONSTRAINT IF EXISTS model_profiles_modality_check")
    op.execute("ALTER TABLE model_profiles DROP COLUMN IF EXISTS modality")
