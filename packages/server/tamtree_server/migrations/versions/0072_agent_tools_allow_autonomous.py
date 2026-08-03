"""`agent_tools.allow_autonomous` — the product half of §6.8's per-attachment
opt-out from the untrusted-channel human-in-the-loop gate
(`changes/2026-08-01-hil-gate-triage/implementation-plan.md` §3.1).

The runtime half already exists: `ToolSpec.allow_autonomous` (SDK) is read by
`harness.py:_approval_gate`, which skips a tool's approval interrupt when it
is set. Nothing has ever written it — no column, no API field, no UI. This
migration adds the column the resolver (`agentresolver.py`) and the `/api/
agents` attachment payload need to actually set it.

Per-attachment, not per-tool or per-workspace: "GitHub `create_issue` is fine
for the Triage agent and still gated for the customer-facing one" is the
decision an operator needs, and only the attachment row can carry it. v1
covers reusable agents (`agent_tools`) only — a crew member with a bare
`tool_ids` list has no attachment row to hang this on (see the plan §2).

Default `false`: existing attachments stay exactly as gated as they are today
— this column only ever *relaxes* the gate on an explicit, later write.

**Grant:** `0014_agents` already grants table-level SELECT/INSERT/UPDATE/
DELETE on `agent_tools` to `tamtree_app`, and SELECT to `tamtree_engine`/
`tamtree_ai` (the worker roles the resolver runs as); a new column needs
nothing further.

No index: read alongside the attachment row, never filtered or sorted on.
"""

from alembic import op

revision = "0072"
down_revision = "0071"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE agent_tools ADD COLUMN allow_autonomous boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE agent_tools DROP COLUMN allow_autonomous")
