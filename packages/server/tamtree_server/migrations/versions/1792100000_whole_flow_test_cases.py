"""Test cases are whole-flow: delete the step and from-step cases.

flow-test-management R4. A test case tests the whole flow, from its trigger,
under an input and a configuration (`FlowFixture` now rejects any other scope).
The cases a bench attempt saved (`scope.kind = 'step'`) and any case that
started mid-flow (`'from'`) no longer validate, so they are deleted rather than
left to fail every run.

Nothing references `eval_cases` by foreign key; past eval runs keep their own
record of each case's result.

`downgrade()` does not bring the deleted cases back: they are gone.
"""

from alembic import op

revision = "1792100000"
down_revision = "1791300000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM eval_cases"
        " WHERE fixture IS NOT NULL"
        " AND COALESCE(fixture->'scope'->>'kind', 'flow') <> 'flow'"
    )


def downgrade() -> None:
    # The deleted cases can't be restored; the schema itself is unchanged.
    pass
