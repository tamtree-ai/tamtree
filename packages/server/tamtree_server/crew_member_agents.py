"""Turn a crew's blank members into workspace agents (lead agent authoring).

Every agent in a crew is a workspace agent. Migration `1793100000` converted
the members already in the database; this is the same conversion for a flow
definition arriving from outside it:

- a template package exported before the rule (LA8), whose crews still carry
  members with their fields written inline;
- an older flow version brought back by restore or rollback (LA2, D10), which
  can predate the migration.

For each `members[]` entry on the crew lead with no `agent_id`, an agent is
created from the member's own fields, and the entry is repointed to it with
every override key removed, so it ends on **Use base**. The migration keeps its
own copy of these rules (migrations stay self-contained); keep the two in step.

Three things stay on the member as overrides rather than being lost, because
no agent field can hold them: resolved `persona`/`policies` text (the inline
path, no id), a `model_profile` name with no matching profile in this
workspace, and legacy `tools` specs with no catalog row behind them (native
tools materialized by entrypoint, such as `memory.write`).
Ids that don't exist here (a package's tools and skills arrive as the
exporting workspace's ids) are dropped, which is what the harness did with
them anyway.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_kernel.ids import uuid7

__all__ = ["CREW_LEAD_TYPE", "MEMBER_OVERRIDE_KEYS", "materialize_blank_members"]

CREW_LEAD_TYPE = "tamtree.agent"

#: Every key the editor treats as a member override: the harness's
#: `_AGENT_INHERITED_FIELDS` plus the id keys resolved over them.
MEMBER_OVERRIDE_KEYS = (
    "instructions",
    "model_profile",
    "model_tier",
    "persona",
    "policies",
    "skills",
    "tools",
    "builtin_tools",
    "tool_ids",
    "persona_id",
    "policy_ids",
)


def _uuid_strs(values: object) -> list[str]:
    out: list[str] = []
    for value in values if isinstance(values, (list, tuple)) else []:
        try:
            out.append(str(uuid.UUID(str(value))))
        except (ValueError, TypeError):
            continue
    return list(dict.fromkeys(out))


async def _existing(conn: AsyncConnection, table: str, ids: list[str]) -> set[str]:
    if not ids:
        return set()
    rows = await conn.execute(
        text(f"SELECT id FROM {table} WHERE id = ANY(CAST(:ids AS uuid[]))"), {"ids": ids}
    )
    return {str(row.id) for row in rows}


async def _unique_agent_name(conn: AsyncConnection, workspace_id: str, base: str) -> str:
    taken = {
        str(row.name)
        for row in await conn.execute(
            text("SELECT name FROM agents WHERE workspace_id = :ws AND name LIKE :p"),
            {"ws": workspace_id, "p": f"{base}%"},
        )
    }
    name, n = base, 1
    while name in taken:
        n += 1
        name = f"{base} ({n})"
    return name


def _tool_ids(member: dict[str, Any]) -> list[str]:
    ids = [str(tid) for tid in (member.get("tool_ids") or []) if tid]
    if ids:
        return ids
    return [
        str(tool["id"])
        for tool in (member.get("tools") or [])
        if isinstance(tool, dict) and tool.get("id")
    ]


def _tool_autonomy(member: dict[str, Any]) -> dict[str, bool]:
    if [tid for tid in (member.get("tool_ids") or []) if tid]:
        return {}
    return {
        str(tool["id"]): True
        for tool in (member.get("tools") or [])
        if isinstance(tool, dict) and tool.get("id") and tool.get("allow_autonomous")
    }


async def _create_member_agent(
    conn: AsyncConnection, workspace_id: str, name: str, member: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    """Create the agent; returns its id and the keys the member must keep."""
    from tamtree_server.agents_api import _builtin_entries, _insert_version, _VersionFields

    keep: dict[str, Any] = {}
    model_profile_id = None
    if member.get("model_profile"):
        model_profile_id = (
            await conn.execute(
                text("SELECT id FROM model_profiles WHERE workspace_id = :ws AND name = :n"),
                {"ws": workspace_id, "n": member["model_profile"]},
            )
        ).scalar()
        if model_profile_id is None:
            keep["model_profile"] = member["model_profile"]

    persona_ids = _uuid_strs([member.get("persona_id")] if member.get("persona_id") else [])
    persona_id = next(iter(await _existing(conn, "personas", persona_ids)), None)
    if persona_id is None and member.get("persona"):
        keep["persona"] = member["persona"]
    policy_candidates = _uuid_strs(member.get("policy_ids"))
    found_policies = await _existing(conn, "policies", policy_candidates)
    policy_ids = [pid for pid in policy_candidates if pid in found_policies]
    if member.get("policies"):
        keep["policies"] = list(member["policies"])
        # Present `policies` replaces what the agent would give, so the ids
        # have to ride beside it to still add.
        if policy_ids:
            keep["policy_ids"] = policy_ids

    raw_tool_ids = _tool_ids(member)
    tool_candidates = _uuid_strs(raw_tool_ids)
    found_tools = await _existing(conn, "tools", tool_candidates)
    tool_ids = [tid for tid in tool_candidates if tid in found_tools]
    legacy = not [tid for tid in (member.get("tool_ids") or []) if tid]
    if legacy and len(tool_ids) != len(raw_tool_ids):
        # A native spec materialized by entrypoint (`memory.write`) has no
        # catalog row an agent could hold: the member keeps its `tools`.
        keep["tools"] = member["tools"]
    skill_candidates = _uuid_strs(member.get("skills"))
    found_skills = await _existing(conn, "skill_versions", skill_candidates)
    skill_ids = [sid for sid in skill_candidates if sid in found_skills]

    agent_id = str(uuid7())
    await conn.execute(
        text(
            "INSERT INTO agents (id, workspace_id, name, description)"
            " VALUES (:id, :ws, :name, :description)"
        ),
        {
            "id": agent_id,
            "ws": workspace_id,
            "name": await _unique_agent_name(conn, workspace_id, name),
            "description": member.get("description") or None,
        },
    )
    autonomy = _tool_autonomy(member)
    version_id = await _insert_version(
        conn,
        workspace_id=workspace_id,
        agent_id=agent_id,
        version=1,
        fields=_VersionFields(
            # Empty stays empty: a member is not a lead.
            instructions=str(member.get("instructions") or ""),
            model_profile_id=str(model_profile_id) if model_profile_id else None,
            persona_id=persona_id,
            policy_ids=[] if "policies" in keep else policy_ids,
            # Members ignore both (CW10); the defaults.
            allow_general_subagents=False,
            memory_mode="long_term",
            model_tier=member.get("model_tier") or None,
            skill_version_ids=skill_ids,
            tool_ids=tool_ids,
            tool_allow_autonomous={tid: True for tid in tool_ids if autonomy.get(tid)},
            knowledge_base_ids=[],
            # Empty stays empty, not the default pair new agents get (CE4).
            builtin_tools=_builtin_entries(member.get("builtin_tools")),
        ),
    )
    await conn.execute(
        text("UPDATE agents SET active_version_id = :vid, updated_at = now() WHERE id = :id"),
        {"vid": version_id, "id": agent_id},
    )
    return agent_id, keep


async def materialize_blank_members(
    conn: AsyncConnection, workspace_id: str, definition: dict[str, Any], crew_name: str
) -> list[str]:
    """Convert `definition`'s blank crew members in place, on `conn` (whose
    transaction the caller owns). Returns the ids of the agents created, in
    member order; empty when there was nothing to convert."""
    created: list[str] = []
    for node in definition.get("nodes") or []:
        if not isinstance(node, dict) or node.get("type") != CREW_LEAD_TYPE:
            continue
        members = (node.get("params") or {}).get("members")
        if not isinstance(members, list):
            continue
        for member in members:
            if not isinstance(member, dict) or member.get("agent_id"):
                continue
            name = str(member.get("name") or "Member")
            agent_id, keep = await _create_member_agent(
                conn, workspace_id, f"{crew_name} · {name}", member
            )
            for key in MEMBER_OVERRIDE_KEYS:
                member.pop(key, None)
            member.update(keep)
            member["agent_id"] = agent_id
            created.append(agent_id)
    return created
