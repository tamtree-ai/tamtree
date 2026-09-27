"""D16 batch 3 — `waking`: the state between "scaled to zero" and "serving".

Scale-to-zero (D-RT1) gives `sleeping` a producer at last: an idle runtime is
scaled to zero and costs nothing until someone runs a step. That step is what
this status exists for. Waking a pod takes seconds, and during those seconds the
row has to say something true — `sleeping` is no longer true, `ready` is not yet
true, and `provisioning` would be a lie about what is happening (nothing is being
created; something is being scaled back up, and if it fails the runtime is still
there).

The alternative considered and rejected was reusing `provisioning`. It would have
saved this migration and cost the distinction that matters when a wake fails:
provisioning that fails ends in `failed` and an operator; waking that fails ends
in `unhealthy`, because the runtime exists and the next tick will roll it.

The CHECK is `text` + constraint rather than an enum precisely so this is one
`DROP/ADD CONSTRAINT` instead of type surgery — see 1787519060, which said so.
Every reader still fails closed on anything it does not recognise, so an older
process meeting a `waking` row refuses rather than misbehaves.
"""

from alembic import op

revision = "1787691860"
down_revision = "1787605460"
branch_labels = None
depends_on = None

_STATUSES = (
    "requested",
    "provisioning",
    "ready",
    "sleeping",
    "waking",
    "unhealthy",
    "deprovisioning",
    "failed",
)


def upgrade() -> None:
    op.execute("ALTER TABLE workspace_runtimes DROP CONSTRAINT workspace_runtimes_status_check")
    op.execute(
        "ALTER TABLE workspace_runtimes ADD CONSTRAINT workspace_runtimes_status_check"
        f" CHECK (status IN ({', '.join(repr(status) for status in _STATUSES)}))"
    )


def downgrade() -> None:
    # A row mid-wake would violate the narrower constraint, and there is exactly
    # one honest place to put it: asleep, which is where it came from and where
    # the next dispatch will find it wakeable again.
    op.execute("UPDATE workspace_runtimes SET status = 'sleeping' WHERE status = 'waking'")
    op.execute("ALTER TABLE workspace_runtimes DROP CONSTRAINT workspace_runtimes_status_check")
    op.execute(
        "ALTER TABLE workspace_runtimes ADD CONSTRAINT workspace_runtimes_status_check"
        " CHECK (status IN ('requested', 'provisioning', 'ready', 'sleeping',"
        " 'unhealthy', 'deprovisioning', 'failed'))"
    )
