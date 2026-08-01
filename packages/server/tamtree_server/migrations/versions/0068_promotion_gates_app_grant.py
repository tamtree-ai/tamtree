"""Fix: `tamtree_app` couldn't read or write its own `promotion_gates` rows.

0027 granted `promotion_gates` to `tamtree_engine`/`tamtree_ai` on the theory
that the studio flow editor runs under the engine role "like `flows`/
`flow_versions`". That was wrong even at the time: SEC-C1 (§10.1,
`docs/architecture.md`) has the API process connecting as exactly one role,
`tamtree_app`, for every request-path statement — `flows`/`flow_versions`
included. So `tamtree_app` never got a grant on `promotion_gates` at all, and
every studio path that touches it 500s with `InsufficientPrivilegeError`:
`gate_suites` (publish's gate lookup, `publishing.py`), `upsert_gate`
(`PUT /api/flows/{id}/gates/{suite_id}`, an `INSERT ... ON CONFLICT DO
UPDATE` — needs `SELECT` to detect the conflict per the 0058 precedent), and
`remove_gate` (`DELETE`).

`eval_suites`/`eval_cases` already grant `tamtree_app` full access (0025), and
`policies` does too (0008) — `promotion_gates` was the one table this missed.
"""

from alembic import op

revision = "0068"
down_revision = "0067"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON promotion_gates TO tamtree_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT, INSERT, UPDATE, DELETE ON promotion_gates FROM tamtree_app")
