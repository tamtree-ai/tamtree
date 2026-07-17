"""P12.2 TR10e: the app role may write `trigger_state` health fields.

0041 gave `tamtree_app` SELECT only, and recorded why: registration and the
poll activity both run as `tamtree_engine`, so no app-role write existed yet.
Phase 2 creates one — the webhook ingress (`webhook.py`, an app-surface route)
records `last_fire_at`/`last_status`/`fired_count` after it admits a run, so a
webhook trigger's health is as visible as a poll's.

The grant is UPDATE only, and deliberately not INSERT: rows are still seeded
by registration in the engine-owned `triggers` transaction, so the app role
can only ever amend a row that already exists for a trigger it can see through
RLS. No DELETE either — the FK cascade still owns removal.

§10.1 ownership map after this migration:
  tamtree_engine — SELECT, INSERT, UPDATE  (registration seed; poll fire)
  tamtree_app    — SELECT, UPDATE          (health surface; ingress health write)
"""

from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT UPDATE ON trigger_state TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE UPDATE ON trigger_state FROM tamtree_app")
