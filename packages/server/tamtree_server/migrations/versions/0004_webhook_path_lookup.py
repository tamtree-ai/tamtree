"""P3.2 webhook ingress: route a public request by its path.

`webhooks` is FORCE-RLS'd by workspace (0002), but `POST /webhook/{path}`
has to answer "which workspace owns this path" *before* any workspace
context exists. Policies OR together, so this adds a SELECT-only path keyed
by `app.webhook_path` — set per-transaction by the ingress route only, so
exactly the one requested row (a ≈143-bit secret path, SEC-E3) becomes
readable. With neither setting present the table still reads as 0 rows.
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE POLICY webhook_path_lookup ON webhooks FOR SELECT USING "
        "(path = current_setting('app.webhook_path', true))"
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS webhook_path_lookup ON webhooks")
