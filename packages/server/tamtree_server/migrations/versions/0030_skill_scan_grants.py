"""P7.8 skill-scan grants (WS3, D6).

`SkillScanWorkflow` runs its verdict write in tamtree-system as a worker role.
0009/0014 gave the worker roles only SELECT on `skill_versions` and
`agent_skills` (config is read-only for the worker — CRUD is the API role's
job). The async scan is the one exception: on a quarantine flip it must set
`skill_versions.scan_status` and detach the version from every agent
(`agent_skills`). This grants exactly those two verbs — UPDATE on
`skill_versions`, DELETE on `agent_skills` — to `tamtree_engine`/`tamtree_ai`;
INSERT into `audit_log` is already theirs from 0024. Grant-only, mirroring
0023's style; RLS still fences every write to the caller's workspace.
"""

from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None

_WORKERS = "tamtree_engine, tamtree_ai"


def upgrade() -> None:
    op.execute(f"GRANT UPDATE ON skill_versions TO {_WORKERS}")
    op.execute(f"GRANT DELETE ON agent_skills TO {_WORKERS}")


def downgrade() -> None:
    op.execute(f"REVOKE UPDATE ON skill_versions FROM {_WORKERS}")
    op.execute(f"REVOKE DELETE ON agent_skills FROM {_WORKERS}")
