"""P-AGENTS.4 worker-side agent source: the harness `AgentSource` seam backed
by `agents`/`agent_versions` (WS3, §10.2).

When a crew's Agent root node references a standalone `agent_id`, the worker
resolves its active version into a `CrewConfig`-shaped dict at graph build:
instructions + model-profile name + persona/policy content (joined through
their active versions) + skill-version pins + tool specs. `members` is never
part of this — crew composition stays per-flow (decision 1). Lives in
`packages/server` (never `packages/ai`) for the same import-linter reason as
`PostgresSkillResolver`.
"""

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = ["PostgresAgentResolver"]

_HEAD_SQL = text(
    "SELECT v.id AS version_id, v.instructions, v.allow_general_subagents,"
    " v.memory_mode,"
    " v.model_tier,"
    " mp.name AS model_profile_name,"
    " pv.content_md AS persona_content,"
    " v.policy_ids"
    " FROM agents a"
    " JOIN agent_versions v ON v.id = a.active_version_id"
    " LEFT JOIN model_profiles mp ON mp.id = v.model_profile_id"
    " LEFT JOIN personas p ON p.id = v.persona_id"
    " LEFT JOIN persona_versions pv ON pv.id = p.active_version_id"
    " WHERE a.id = :agent_id"
)

_SKILLS_SQL = text(
    "SELECT skill_version_id FROM agent_skills WHERE agent_version_id = :vid ORDER BY attach_order"
)

_TOOLS_SQL = text(
    "SELECT t.id, t.kind::text AS kind, t.side_effecting, t.endpoint, t.entrypoint,"
    " t.mcp_tool_name, t.mcp_server_id"
    " FROM agent_tools at JOIN tools t ON t.id = at.tool_id"
    " WHERE at.agent_version_id = :vid ORDER BY at.attach_order"
)

# Policies resolve to their active version's markdown, array order preserved.
_POLICIES_SQL = text(
    "SELECT pvv.content_md"
    " FROM unnest(CAST(:policy_ids AS uuid[])) WITH ORDINALITY AS pid(id, ord)"
    " JOIN policies pol ON pol.id = pid.id"
    " LEFT JOIN policy_versions pvv ON pvv.id = pol.active_version_id"
    " ORDER BY pid.ord"
)

# P7.2 governance: every mandatory policy auto-attaches to every workspace
# agent — no per-agent opt-out. The explicit workspace filter is defense in
# depth on top of RLS (worker roles are RLS-scoped anyway).
_MANDATORY_POLICIES_SQL = text(
    "SELECT pol.id, pvv.content_md"
    " FROM policies pol"
    " JOIN policy_versions pvv ON pvv.id = pol.active_version_id"
    " WHERE pol.workspace_id = :ws AND pol.enforcement = 'mandatory'"
    " ORDER BY pol.name"
)


class PostgresAgentResolver:
    def __init__(self, db: AsyncEngine) -> None:
        self._db = db

    async def resolve_agent(self, workspace_id: str, agent_id: str) -> dict[str, Any] | None:
        async with self._db.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            head = (await conn.execute(_HEAD_SQL, {"agent_id": agent_id})).first()
            if head is None:  # agent gone, or no published active version
                return None
            version_id = str(head.version_id)
            skills = [
                str(row.skill_version_id)
                for row in (await conn.execute(_SKILLS_SQL, {"vid": version_id})).all()
            ]
            tools = [
                {
                    "id": str(row.id),
                    "kind": row.kind,
                    "side_effecting": bool(row.side_effecting),
                    "endpoint": row.endpoint,
                    "entrypoint": row.entrypoint or row.mcp_tool_name,
                    "mcp_server_id": str(row.mcp_server_id) if row.mcp_server_id else None,
                }
                for row in (await conn.execute(_TOOLS_SQL, {"vid": version_id})).all()
            ]
            policy_ids = [str(pid) for pid in (head.policy_ids or [])]
            policies = [
                row.content_md
                for row in (await conn.execute(_POLICIES_SQL, {"policy_ids": policy_ids})).all()
                if row.content_md
            ]
            # P7.2 mandatory auto-attach: union in every workspace mandatory
            # policy the version didn't list — explicit policies first (array
            # order), then the rest ordered by name, de-duped by policy id.
            listed = set(policy_ids)
            policies.extend(
                row.content_md
                for row in (await conn.execute(_MANDATORY_POLICIES_SQL, {"ws": workspace_id})).all()
                if str(row.id) not in listed and row.content_md
            )
        return {
            "instructions": head.instructions,
            "model_profile": head.model_profile_name,  # None => workspace default
            "model_tier": head.model_tier,  # P6.6 tier routing; None => no routing
            "persona": head.persona_content or "",
            "policies": policies,
            "allow_general_subagents": bool(head.allow_general_subagents),
            "memory_mode": head.memory_mode,  # P6.5 recall/extraction gate
            "skills": skills,
            "tools": tools,
        }
