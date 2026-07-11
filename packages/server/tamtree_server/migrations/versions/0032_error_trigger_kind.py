"""P9.2 error workflows: the `error` trigger kind.

A failed top-level run whose flow names an on-failure handler
(`FlowDefinition.settings.error_flow_id`) dispatches one run of that handler
with the error payload as its trigger items. Those handler runs are ordinary
`runs` rows with `trigger_type = 'error'` — the value is also the cascade
guard: `create_error_run` refuses to dispatch a handler for a run that was
itself an error run.

Enum-only migration: the worker roles already hold the `runs` INSERT they
use for schedule fires, so no new grants are needed.
"""

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PG12+: ADD VALUE is transactional as long as the new value is not used
    # in the same transaction — it is only ever used at runtime.
    op.execute("ALTER TYPE trigger_kind ADD VALUE IF NOT EXISTS 'error'")


def downgrade() -> None:
    # The 'error' trigger_kind value stays: Postgres cannot drop enum values.
    pass
