"""D-E5 follow-up: let the runtime roles read `alembic_version`, so the boot
preflight can actually conclude something.

`alembic_version` is created by alembic itself, owned by the migration owner,
and never appeared in any grant migration — §10.1 enumerates *product* tables.
So every non-owner role was refused SELECT on it, and the one query the boot
preflight makes is a SELECT on it. On a dev box (and any deployment) running
the role split, `make worker` printed:

    worker: could not read alembic_version (InsufficientPrivilegeError:
    permission denied for table alembic_version); skipping preflight

That branch is deliberate — anything that prevents *concluding* drift warns
rather than exits, because a guard that fails closed on its own uncertainty is
worse than the drift it guards against. But it was firing on every single boot,
which means the worker's fatal preflight (§6.14) had been unconditionally
degraded to a warning since the role split landed: the whole
`platform.schema_drift` class was back to surfacing one failed tenant run at a
time, and the log line that said so scrolled past as routine startup noise. The
same is true of the API's warn-only check.

SELECT only, and only for the two roles that run the preflight: the API as
`tamtree_app` (§6.14 warn) and the worker as `tamtree_engine` (fatal). Alembic
itself writes the table as the owner during `db upgrade`, so no runtime role
needs INSERT/UPDATE/DELETE — and a runtime role that could rewrite the revision
row could silence its own drift guard. `tamtree_threads` and `tamtree_ai` never
call the preflight and are not granted.
"""

from alembic import op

revision = "1785892607"
down_revision = "0084"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON alembic_version TO tamtree_app")
    op.execute("GRANT SELECT ON alembic_version TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON alembic_version FROM tamtree_engine")
    op.execute("REVOKE SELECT ON alembic_version FROM tamtree_app")
