"""Task 5.5 (D-AI11): a one-line `description` for an agent.

The agent page's hero opens with a plain-language sentence saying what the agent
is for, and the agents *listing* needs the same line -- today the only way to
learn what an agent does is to open it and read its instructions.

**On `agents`, not `agent_versions`**, mirroring `name` exactly. Description is
identity, not behaviour: `agentresolver` never reads it, so versioning it would
make a typo fix publish a new immutable version with no run-time effect.

Nullable with no default, so every existing agent stays NULL and the API can
tell "never written" from "deliberately blank".

**Grant:** `0014_agents` grants table-level SELECT/INSERT/UPDATE/DELETE on
`agents` to `tamtree_app`, so the new column is already covered -- unlike the
column-scoped flow grants that `0050_flow_managed_by` had to extend. The worker
roles hold SELECT on the table and need nothing more; they never read this.

No index: `description` is only ever read alongside the agent row it belongs to,
and is never filtered or sorted on.
"""

from alembic import op

revision = "0066"
down_revision = "0065"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE agents ADD COLUMN description text NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE agents DROP COLUMN description")
