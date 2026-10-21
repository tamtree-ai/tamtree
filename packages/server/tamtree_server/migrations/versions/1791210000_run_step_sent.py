"""`run_steps.sent`: what a step sent, or in a dry run would have sent.

Step Workbench 1.4 (G5). A 4xx from an HTTP step, or an odd reply from an LLM
step, could not be diagnosed: nothing recorded the request that went out. A
node now reports it (`ctx.report_sent`: the HTTP method, URL, query, headers and
body; the model, params and final message list), and the engine stores it here,
on the step row rather than in the output items, so downstream data is
unchanged. The engine redacts before it writes: every value of a credential the
step read, and secret-shaped keys (`redact_sent`).

No index: every read arrives through the run's step list, as `logs` does. The
engine's whole-table grant on `run_steps` covers the column, as it did `logs`.
Existing rows stay NULL ("reported nothing").
"""

from alembic import op

revision = "1791210000"
down_revision = "1791200000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE run_steps ADD COLUMN sent jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE run_steps DROP COLUMN IF EXISTS sent")
