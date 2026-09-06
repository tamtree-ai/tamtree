"""T14: let the models API add and remove price-book rows, not only edit them.

0006 gave `tamtree_app` `UPDATE` on `model_pricing` and stopped there, because
the only surface at the time edited the rows migration 0005 had seeded. That
was survivable while the price book was a fixed list of the models Tamtree
shipped knowing about. It is not survivable now: `resolve_cost`'s `listed` rung
is where an operator's own negotiated rate lives, and a workspace running a
model 0005 never heard of had no way to price it at all — the call fell through
to `catalog`, or to `unpriced`, and the operator could see the gap (T10 counts
it) without being able to close it.

`model_pricing` has no `workspace_id` and no RLS: it is the *global* price book
(0002's docstring). A grant here is therefore deployment-wide, which is why the
routes behind it are session-authed operator surface and not part of `/v1`.
"""

from alembic import op

revision = "0095"
down_revision = "0094"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT INSERT, DELETE ON model_pricing TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE INSERT, DELETE ON model_pricing FROM tamtree_app")
