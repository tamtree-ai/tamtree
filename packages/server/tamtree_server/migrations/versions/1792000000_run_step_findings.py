"""function-error-reporting B2: what a step found about its input, as data.

A Cloud Function that rejects its input explains why in findings: one each for
"june's face leaves the safe area at frame 940", "the subtitle covers her
face". Until now the only place they could go was `logs`, as JSON inside
strings, which the run view had to parse back out. Plugin SDK 2.7.0 gives the
envelope reply a `findings` list, and `ExecutionContext.report_findings` puts
them here.

One column, nullable:

* **`findings`**: a JSON array of `{level, message, check?, path?, at?}`
  objects, errors first. Nullable for the reason `logs` is (1788210260):
  `NULL` is *never reported* (a row from before this, the opening `running`
  upsert, any node that does not check its input), and `[]` is a measured "it
  checked and found nothing".

  A column of its own rather than a key inside `error`, because findings arrive
  on a **successful** step too, as warnings. Inside `error` they would exist
  only when the step failed, and the run view would need two places to look.

Written capped by `capped_findings` (engine `models.py`): 100 findings, errors
first, with a closing `info` finding counting what was dropped.

No index, as for `logs`: every read arrives through the run's steps, and
nothing filters on a finding.

`ADD COLUMN` on the partitioned parent cascades to every partition. Nullable
with no default makes it a catalog-only change. Grants are unchanged: the
engine's write to `run_steps` is a whole-table grant.
"""

from alembic import op

revision = "1792000000"
down_revision = "1791100000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE run_steps ADD COLUMN findings jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS findings")
