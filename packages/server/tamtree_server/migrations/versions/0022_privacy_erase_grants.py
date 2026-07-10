"""P6.8 GDPR erase grants (§7, §10.3, §11.2).

`POST /api/privacy/erase` runs as the API role (`tamtree_app`) and purges a data
subject (an `end_users` row) across every store it is privileged for: the
subject's `end_users`/`end_user_identities` rows and scope=user `agent_memories`
(already DELETE-grantable to `tamtree_app` since 0018), plus the subject's KB
documents (0013). The one gap is the run history: `runs`/`run_steps`/
`conversations` were DELETE-grantable only to the worker roles (0002 §10.1
ownership map), because the worker is the single run-status *writer*. GDPR erase
is a control-plane purge, not a run write, so this grants the API role the
DELETE it needs to remove a subject's runs and conversations.

`run_steps` is covered by the `runs` FK `ON DELETE CASCADE`, but the grant is
added explicitly so the erase may also delete steps directly (and so the
partitioned parent carries the privilege).

The thread store (LangGraph checkpoints) stays worker-only (§10.3/§19.4): the
`threads` schema is unreachable from `tamtree_app`, so its erase is dispatched
to the tamtree-system `PrivacyEraseWorkflow` and is not granted here.
"""

from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None

_TABLES = ("runs", "run_steps", "conversations")


def upgrade() -> None:
    for table in _TABLES:
        op.execute(f"GRANT DELETE ON {table} TO tamtree_app")


def downgrade() -> None:
    for table in _TABLES:
        op.execute(f"REVOKE DELETE ON {table} FROM tamtree_app")
