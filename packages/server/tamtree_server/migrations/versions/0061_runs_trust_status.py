"""OB2-T8 (OB2-D4): `runs.trust_status` — the guardrail rollup on the run row.

Every decision has always been in `guardrail_events`, but "which runs did the
trust layer act on?" meant a per-run join against a month-partitioned log. The
executions list could not show it and could not filter on it, so the trust
layer was visible only to someone who went looking for it.

`NOT NULL DEFAULT 'clean'` because the absence of a verdict is not unknown —
it is the statement that nothing was done to the run. Backfilling the existing
rows would be the same claim made without evidence, so they take the default
and the log stays the record for anything older than this migration.

The CHECK pins the ladder in the database as well as in `trust.py`: the
rollup's worst-wins UPDATE compares rungs by position, so a value off the
ladder would not compare at all. A vocabulary this small is worth two places
that must agree loudly.

Grants: the update rides `PgGuardrailGateway.record_event`, which the guardrail
tiers reach on the worker's `tamtree_engine` login. That role has held
INSERT/UPDATE/DELETE on `runs` since 0002 (§10.1 files runs under the engine),
so no new grant — verified rather than assumed, because the same tiers hold
INSERT-*only* on `guardrail_events` and the asymmetry is easy to misread.
"""

from alembic import op

revision = "0061"
down_revision = "0060"
branch_labels = None
depends_on = None

_LADDER = ("clean", "flagged", "redacted", "regenerated", "escalated", "blocked")


def upgrade() -> None:
    values = ", ".join(f"'{status}'" for status in _LADDER)
    op.execute(
        "ALTER TABLE runs ADD COLUMN trust_status text NOT NULL DEFAULT 'clean'"
        f" CONSTRAINT runs_trust_status_check CHECK (trust_status IN ({values}))"
    )
    # Mirrors `runs_workspace_id_status_idx` (0002): the executions list filters
    # a workspace's runs by one low-cardinality column at a time.
    op.execute(
        "CREATE INDEX runs_workspace_id_trust_status_idx ON runs (workspace_id, trust_status)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS runs_workspace_id_trust_status_idx")
    op.execute("ALTER TABLE runs DROP COLUMN IF EXISTS trust_status")
