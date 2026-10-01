"""`app_versions.build_timeouts`: how many builds of this version ran out of time.

D16-M3. A builder that overruns `app_build_timeout_s` came back as "the builder
could not be reached" — our fault — and the version went back to `pending`,
so a tree whose dependency install hangs cycled `pending` → `building` forever,
one builder per attempt. The count lets Pipeline B tell "our outage" (retry)
from "this tree does not build in time" (fail it, with a reason, after a few).

A counter of *timeouts*, not of attempts: a builder that could not start at
all is still ours and still retried without limit, so a BuildKit outage never
fails every publish made during it.

Grants (§10.1): the column is Pipeline B's, so it joins the engine role's
column-scoped UPDATE grant beside `status` (the list
`_BUILD_COLUMNS` in `1788037460_apps_and_app_versions` granted).
"""

from alembic import op

revision = "1790809559"
down_revision = "1788210260"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE app_versions ADD COLUMN build_timeouts integer NOT NULL DEFAULT 0")
    op.execute("GRANT UPDATE (build_timeouts) ON app_versions TO tamtree_engine")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (build_timeouts) ON app_versions FROM tamtree_engine")
    op.execute("ALTER TABLE app_versions DROP COLUMN build_timeouts")
