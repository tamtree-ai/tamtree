"""P9.4 template packages: the install grant the app role lacked.

`install_template_package` writes a whole package — personas, policies,
skills, knowledge bases, agents (all app-role tables) *and* the flow drafts —
inside one transaction, so a mid-install failure can never leave a partial
template behind. Flow DML has belonged to `tamtree_engine` alone since 0002
(§10.1 WRITE_GRANTS); no single role could run the install (the exact P6.8 /
migration-0023 situation, resolved the same way): grant `tamtree_app` the
one verb the installer needs — INSERT on `flows`. Updates, publishes, and
deletes stay engine-only; imported flows are drafts and only ever activate
through the normal publish + promotion-gate path.
"""

from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT INSERT ON flows TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE INSERT ON flows FROM tamtree_app")
