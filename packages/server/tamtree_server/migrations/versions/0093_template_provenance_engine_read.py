"""Template provenance — the engine read `_FLOW_SELECT` needed.

0089 granted `template_installs` / `template_install_resources` to
`tamtree_app` alone, on the reasoning that "the engine executes flows and
never needs to know where they came from." That held until the studio
listing itself started reading provenance: `_FLOW_SELECT` (the query behind
`list_flows`/`get_flow`) now LEFT JOINs `template_install_resources` to
surface `template_install_id`/`template_package_name` on every row (P9.4
follow-on, `/flows` grouping), and that query runs on `deps.db` — the
`tamtree_engine` connection (§10.1, V1Deps). Every studio flow read has been
failing with `permission denied for table template_install_resources` since,
caught by finally running the `studio`/`template`/`flow` test slice this
subproject's handover had been carrying as unrun.

The same narrow shape 0035 used for the mirror-image gap (`tamtree_app`
needed one verb on an engine-owned table): grant exactly the verb the read
needs, nothing else. `tamtree_ai` still gets nothing — it has no reason to
read provenance either.
"""

from alembic import op

revision = "0093"
down_revision = "0092"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("template_installs", "template_install_resources"):
        op.execute(f"GRANT SELECT ON {table} TO tamtree_engine")


def downgrade() -> None:
    for table in ("template_install_resources", "template_installs"):
        op.execute(f"REVOKE SELECT ON {table} FROM tamtree_engine")
