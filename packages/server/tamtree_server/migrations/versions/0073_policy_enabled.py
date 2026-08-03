"""`policies.enabled` — a written rule can be switched off without deleting it.

Voice & brand was the one group on `/trust` whose rows had no on/off of their
own: a check in Safety & privacy or Quality & accuracy can be switched off and
back on, but a policy could only be removed — which throws away its version
history, the one thing a governance document exists to keep. This column is
the missing switch.

**What "off" means.** The document and its whole `policy_versions` history stay
exactly as they are; the policy simply stops being *applied*. Every read on the
enforcement path filters on it:

- `agentresolver` — off means the markdown is not assembled into slot ① of the
  prompt, whether the policy is attached explicitly or auto-attached because it
  is mandatory.
- `guardrail_gateway.policy_docs` — off means the `policy_compliance` detector
  is never handed the text, so no reply is judged against it.
- the three `EXISTS (... enforcement = 'mandatory')` guards
  (`guardrail_gateway`, `publishing`, `guardrails_api`) — a mandatory policy
  that is switched off no longer pins `policy_compliance` on, no longer forces
  the compliance eval gate on a publish, and no longer blocks the disable.

That last group is why switching a **mandatory** policy off is treated by
`policies_api` exactly like downgrading one to advisory: owner/admin only, and
audited (`policy.disable` / `policy.enable`). Without that it would be a way
around P7.2 governance that costs one click and leaves no trace.

Default `true`: every policy that exists today is being applied today, and
this column may only ever take one out of the enforcement path on an explicit,
later write.

**Grant:** `0008_personas_policies` already grants `tamtree_app` table-level
SELECT/INSERT/UPDATE/DELETE on `policies`, and SELECT to the `tamtree_engine`/
`tamtree_ai` worker roles the resolver and gateway run as; a new column on an
already-granted table needs nothing further.

No index: it is read alongside the policy row on lookups that are already
workspace-scoped and tiny, never as the leading filter of a scan.
"""

from alembic import op

revision = "0073"
down_revision = "0072"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE policies ADD COLUMN enabled boolean NOT NULL DEFAULT true")


def downgrade() -> None:
    op.execute("ALTER TABLE policies DROP COLUMN enabled")
