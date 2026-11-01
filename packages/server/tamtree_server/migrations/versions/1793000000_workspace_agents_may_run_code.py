"""Crew essentials CE15 (planning `2026-10-31-crew-essentials`): "Agents may run code".

`workspaces.agents_may_run_code` is the admin's "Agents may run code" setting.
`code_run` (model-written Python in the sandbox) is off at two levels: this
switch, and the per-agent built-in. An author can switch the built-in on only
while this is on, and the engine checks it again before every call, so turning
it off stops agents that already have the tool.

Defaulted to false, so no existing workspace gains it. It is changed through
the admin-only `PATCH /workspaces`, audited as `workspace.update`.
`tamtree_app` already holds UPDATE on `workspaces`, so no grant changes.
"""

from alembic import op

revision = "1793000000"
down_revision = "1792900000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE workspaces ADD COLUMN agents_may_run_code boolean NOT NULL DEFAULT false"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE workspaces DROP COLUMN agents_may_run_code")
