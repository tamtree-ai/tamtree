"""`provider_rate_buckets`: one row per provider key, shared by every worker
(crew step mode H-5b, Growth item 4, ADR O15; planning
`2026-11-05-crew-chat-answer-delivery`).

Ten parallel members on five workers, all on one OpenRouter key, bring on a
storm of 429s: each worker learns the limit alone, and every retry lands on
the exhausted key again. A row here is that key's shared state:

- `blocked_until`: a 429 parks the key, for the provider's `Retry-After`, for
  every worker at once. A call on a parked key waits instead of asking again.
- `tokens` / `refilled_at`: a token bucket, used only when a
  requests-per-minute figure is configured (`TAMTREE_CREW_PROVIDER_RPM`). It
  may go below zero: a negative balance is the calls already queued for a turn.

`bucket_key` is `<provider>:<sha256 prefix>` of the provider and the key the
profile calls with (`tamtree_ai.rate_limits.rate_key`). No secret is stored, and
no workspace either: two workspaces on the platform's own key share its limit,
which is the point. So the table is **not tenant data** and has no RLS, like
`model_pricing`.

Grants (§10.1): the **engine role** only, which the AI worker's run store
connects as. Rows are small and few (one per key ever called); none is deleted.
"""

from alembic import op

revision = "1793500000"
down_revision = "1793400000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE provider_rate_buckets (
          bucket_key     text PRIMARY KEY CHECK (char_length(bucket_key) BETWEEN 1 AND 200),
          tokens         double precision NOT NULL,
          refilled_at    timestamptz NOT NULL DEFAULT now(),
          blocked_until  timestamptz
        )
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON provider_rate_buckets TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT, INSERT, UPDATE ON provider_rate_buckets FROM tamtree_engine")
    op.execute("DROP TABLE provider_rate_buckets")
