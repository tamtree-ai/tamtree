"""OB2-T10: turn a guardrail catch into an eval case.

P7.6 closed one loop — a thumbs-down becomes a regression case — and left the
other half open: the checks catch things every day and none of it becomes a
test. This is that loop. Two changes, both small:

**`eval_cases.source` gains `'guardrail'`.** The column already distinguishes
`manual` / `run` / `feedback`, and the provenance matters: a reviewer looking
at a suite should be able to see which cases came from a check firing rather
than from a person choosing them. Postgres has no ALTER for a CHECK's
expression, so the constraint is dropped and recreated — additive, so no
existing row can fail it.

**`guardrails.auto_seed`** turns the loop on per detector, default off. Every
firing becoming a case would fill the suite with the same catch a hundred
times over; a workspace opts a specific check in once it trusts it. The manual
"add to eval suite" action on the Trust feed needs no flag — a person choosing
one row is the decision.

**Grants.** 0025 gave the worker roles SELECT on the eval tables and nothing
more, because until now every case was written by a person through the API.
The automatic half is written by the *worker*, on the same connection that
records the verdict, so `tamtree_engine`/`tamtree_ai` need INSERT on
`eval_cases` and the suite's find-or-create (INSERT on `eval_suites`; the
`ON CONFLICT DO NOTHING` needs the SELECT they already hold). No UPDATE and
no DELETE: the worker adds cases, it never edits or removes one — curating the
suite stays a person's job through the API. This is the same shape as 0057's
finding, and the same reason it is worth spelling out: the seeding path is
fail-soft, so a missing grant would have shown up as cases that silently never
appeared in production and nowhere else.
"""

from alembic import op

revision = "0063"
down_revision = "0062"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE eval_cases DROP CONSTRAINT eval_cases_source_check")
    op.execute(
        "ALTER TABLE eval_cases ADD CONSTRAINT eval_cases_source_check"
        " CHECK (source IN ('manual', 'run', 'feedback', 'guardrail'))"
    )
    op.execute("ALTER TABLE guardrails ADD COLUMN auto_seed boolean NOT NULL DEFAULT false")
    op.execute("GRANT INSERT ON eval_suites TO tamtree_engine, tamtree_ai")
    op.execute("GRANT INSERT ON eval_cases TO tamtree_engine, tamtree_ai")


def downgrade() -> None:
    op.execute("REVOKE INSERT ON eval_cases FROM tamtree_engine, tamtree_ai")
    op.execute("REVOKE INSERT ON eval_suites FROM tamtree_engine, tamtree_ai")
    op.execute("ALTER TABLE guardrails DROP COLUMN IF EXISTS auto_seed")
    # Rows seeded while this migration was applied would fail the narrower
    # check, so they go back to the generic `run` provenance rather than
    # blocking the downgrade — the case itself is still a real case.
    op.execute("UPDATE eval_cases SET source = 'run' WHERE source = 'guardrail'")
    op.execute("ALTER TABLE eval_cases DROP CONSTRAINT eval_cases_source_check")
    op.execute(
        "ALTER TABLE eval_cases ADD CONSTRAINT eval_cases_source_check"
        " CHECK (source IN ('manual', 'run', 'feedback'))"
    )
