"""SEC-C1 follow-up: give `tamtree_app` the promotion-gate access publishing needs.

The third `InsufficientPrivilegeError` of the same shape as 0053 and 0057, and
the most expensive one: **publishing a flow 500s on every shipped shape.** Both
paths fail, because both stage through the one shared publish core (P9.1):

    POST /api/flows/{id}/publish   (studio)
    POST /v1/flows                 (public API)

    asyncpg.exceptions.InsufficientPrivilegeError:
        permission denied for table promotion_gates

`promotion_gates` (0027) was created without any grant to the runtime roles. A
repo-wide audit of `information_schema.role_table_grants` finds it is the
**only** table in `public` with no `tamtree_app` grant at all — every sibling in
the publish path (`flows`, `flow_versions`, `eval_suites`, `eval_cases`,
`eval_runs`, `change_proposals`) has one. So this is a single missed table, not
a systematic gap, and after this migration the audit comes back clean.

Nothing caught it because the gate lookup only runs as the **non-owner** app
role. `make dev` connects as the migration owner, which bypasses table ACLs
entirely, so the failure appears exclusively in the shapes that ship — Compose
and Helm both point the api at `TAMTREE_DATABASE_URL_RUNTIME`.

The four verbs are what the two call sites actually execute:

- `SELECT` — the gate lookup in `publishing.py` (which suites gate this flow)
  and the two studio reads in `studio.py`.
- `INSERT` + `UPDATE` — gate attach is
  `INSERT ... ON CONFLICT (flow_id, suite_id) DO UPDATE SET threshold`. As 0057
  established for `plugin_set_boot_reports`, the `DO UPDATE` arm needs
  table-level SELECT to arbitrate the conflict *and* UPDATE to apply it.
- `DELETE` — gate detach (`studio.py`).

`tamtree_engine` is deliberately left out. The worker never reads gates: the
promotion workflow evaluates suites and calls back through the server's
`PromotionGateway` finalize seam, so the gate decision stays on the api side
where the mandatory-policy auto-attach also lives.

Found while standing up the P1.2 sizing measurement, which cannot generate load
without publishing a flow.
"""

from alembic import op

# Rebased 0059 -> 0065 at the deployment-infra merge. This branch and `main`
# both took 0059 off 0058 while running in parallel (`main` used it for the
# observability partition-maintenance DDL and continued to 0064), so the two
# were sibling revisions sharing an id and alembic saw two heads. This grant
# is order-independent of that chain, so rebasing it onto the tip is the
# whole fix — no SQL changed.
revision = "0065"
down_revision = "0064"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON promotion_gates TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON promotion_gates FROM tamtree_app")
