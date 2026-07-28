"""P-AGENTS.2 agents CRUD (`/api/agents`) — reusable, versioned agent
definitions (WS3, §10.2).

Versioning mirrors personas/skills (parent + immutable `agent_versions`), with
one addition personas never needed: an Agent has many content-bearing fields
(instructions + attachments), so a PATCH **copies forward** the prior version's
attachments and overlays only the fields the request actually sent — changing
just `instructions` still yields a version whose skills/tools/knowledge match
the previous one. Attachment readiness (skills clean, tools approved, refs
exist in-workspace) is validated through `attach_checks` before any write.
"""

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk.ids import uuid7

from tamtree_server.attach_checks import (
    check_knowledge_base_ids,
    check_model_profile_id,
    check_persona_id,
    check_policy_ids,
    check_skill_versions,
    check_tool_ids,
)
from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["agents_router"]

agents_router = APIRouter(prefix="/api/agents", dependencies=[Depends(require_workspace)])

_DEFAULT_INSTRUCTIONS = "You are the lead agent of this crew."

# P6.5 long-term-memory gate (agent_versions.memory_mode); default matches the
# column default and the harness `_LONG_TERM_MEMORY_MODES` gate.
_MemoryMode = Literal["none", "conversation", "summary", "long_term"]
_DEFAULT_MEMORY_MODE: _MemoryMode = "long_term"

# P6.6 routing tier (agent_versions.model_tier); NULL = no routing (use the
# pinned model / workspace default). Values match the `routing_rules` tier enum.
_ModelTier = Literal["fast", "balanced", "deep"]

# Fields that live on `agent_versions`; touching any of them bumps a version.
_VERSION_FIELDS = frozenset(
    {
        "instructions",
        "model_profile_id",
        "persona_id",
        "policy_ids",
        "allow_general_subagents",
        "memory_mode",
        "model_tier",
        "skill_version_ids",
        "tool_ids",
        "knowledge_base_ids",
    }
)


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


class AgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    # D-AI11: identity, not behaviour -- lives on `agents` beside `name`, so it
    # does not publish a version (see 0057_agent_description).
    description: str | None = Field(default=None, max_length=500)
    instructions: str = _DEFAULT_INSTRUCTIONS
    model_profile_id: str | None = None
    persona_id: str | None = None
    policy_ids: list[str] = Field(default_factory=list)
    allow_general_subagents: bool = False
    memory_mode: _MemoryMode = _DEFAULT_MEMORY_MODE
    model_tier: _ModelTier | None = None
    skill_version_ids: list[str] = Field(default_factory=list)
    tool_ids: list[str] = Field(default_factory=list)
    knowledge_base_ids: list[str] = Field(default_factory=list)


class AgentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=500)
    instructions: str | None = None
    model_profile_id: str | None = None
    persona_id: str | None = None
    policy_ids: list[str] | None = None
    allow_general_subagents: bool | None = None
    memory_mode: _MemoryMode | None = None
    model_tier: _ModelTier | None = None
    skill_version_ids: list[str] | None = None
    tool_ids: list[str] | None = None
    knowledge_base_ids: list[str] | None = None


class AgentToolSummary(BaseModel):
    id: str
    name: str
    description: str
    side_effecting: bool
    review_status: str
    mcp_server_id: str | None
    mcp_server_name: str | None
    kind: str


class AgentSkillSummary(BaseModel):
    skill_version_id: str
    skill_id: str
    name: str
    version: int
    scan_status: str


class AgentKnowledgeSummary(BaseModel):
    id: str
    name: str


class AgentOut(BaseModel):
    id: str
    name: str
    description: str | None
    version: int
    instructions: str
    model_profile_id: str | None
    model_profile_name: str | None
    persona_id: str | None
    persona_name: str | None
    policy_ids: list[str]
    allow_general_subagents: bool
    memory_mode: str
    model_tier: str | None
    skill_version_ids: list[str]
    tool_ids: list[str]
    knowledge_base_ids: list[str]
    # D-AI4 resolved attachment summaries, in `attach_order`: one fetch renders
    # the agent's whole capability surface, including status that decayed after
    # attach (a suspended tool, a quarantined skill). Additive — the id arrays
    # above stay the authoritative reference set.
    tools: list[AgentToolSummary] = Field(default_factory=list)
    skills: list[AgentSkillSummary] = Field(default_factory=list)
    knowledge: list[AgentKnowledgeSummary] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AgentPage(BaseModel):
    items: list[AgentOut]


@dataclass(frozen=True)
class _VersionFields:
    """The `agent_versions` field set for one write — typed so create and the
    copy-forward PATCH share the same insert path."""

    instructions: str
    model_profile_id: str | None
    persona_id: str | None
    policy_ids: list[str]
    allow_general_subagents: bool
    memory_mode: str
    model_tier: str | None
    skill_version_ids: list[str]
    tool_ids: list[str]
    knowledge_base_ids: list[str]


def _ids(value: object) -> list[str]:
    return [str(item) for item in value] if isinstance(value, (list, tuple)) else []


def _agent_out(row: object) -> AgentOut:
    return AgentOut(
        id=str(row.id),  # type: ignore[attr-defined]
        name=str(row.name),  # type: ignore[attr-defined]
        description=row.description,  # type: ignore[attr-defined]
        version=int(row.version or 0),  # type: ignore[attr-defined]
        instructions=str(row.instructions or ""),  # type: ignore[attr-defined]
        model_profile_id=str(row.model_profile_id) if row.model_profile_id else None,  # type: ignore[attr-defined]
        model_profile_name=row.model_profile_name,  # type: ignore[attr-defined]
        persona_id=str(row.persona_id) if row.persona_id else None,  # type: ignore[attr-defined]
        persona_name=row.persona_name,  # type: ignore[attr-defined]
        policy_ids=_ids(row.policy_ids),  # type: ignore[attr-defined]
        allow_general_subagents=bool(row.allow_general_subagents),  # type: ignore[attr-defined]
        memory_mode=str(row.memory_mode or _DEFAULT_MEMORY_MODE),  # type: ignore[attr-defined]
        model_tier=str(row.model_tier) if row.model_tier else None,  # type: ignore[attr-defined]
        skill_version_ids=_ids(row.skill_version_ids),  # type: ignore[attr-defined]
        tool_ids=_ids(row.tool_ids),  # type: ignore[attr-defined]
        knowledge_base_ids=_ids(row.knowledge_base_ids),  # type: ignore[attr-defined]
        created_at=row.created_at,  # type: ignore[attr-defined]
        updated_at=row.updated_at,  # type: ignore[attr-defined]
    )


_SELECT = (
    "SELECT a.id, a.name, a.description, a.created_at, a.updated_at,"
    " COALESCE(v.version, 0) AS version,"
    " COALESCE(v.instructions, '') AS instructions,"
    " v.model_profile_id, mp.name AS model_profile_name,"
    " v.persona_id, p.name AS persona_name,"
    " COALESCE(v.policy_ids, '{}') AS policy_ids,"
    " COALESCE(v.allow_general_subagents, false) AS allow_general_subagents,"
    " COALESCE(v.memory_mode, 'long_term') AS memory_mode,"
    " v.model_tier,"
    " COALESCE((SELECT array_agg(s.skill_version_id ORDER BY s.attach_order)"
    "  FROM agent_skills s WHERE s.agent_version_id = v.id), '{}') AS skill_version_ids,"
    " COALESCE((SELECT array_agg(t.tool_id ORDER BY t.attach_order)"
    "  FROM agent_tools t WHERE t.agent_version_id = v.id), '{}') AS tool_ids,"
    " COALESCE((SELECT array_agg(k.knowledge_base_id ORDER BY k.attach_order)"
    "  FROM agent_knowledge k WHERE k.agent_version_id = v.id), '{}') AS knowledge_base_ids"
    " FROM agents a"
    " LEFT JOIN agent_versions v ON v.id = a.active_version_id"
    " LEFT JOIN model_profiles mp ON mp.id = v.model_profile_id"
    " LEFT JOIN personas p ON p.id = v.persona_id"
)


_TOOL_SUMMARY_SQL = (
    "SELECT t.id, t.name, t.description, t.kind::text AS kind, t.side_effecting,"
    " t.review_status::text AS review_status, t.mcp_server_id,"
    " s.name AS mcp_server_name"
    " FROM tools t LEFT JOIN mcp_servers s ON s.id = t.mcp_server_id"
    " WHERE t.id = ANY(CAST(:ids AS uuid[]))"
)
_SKILL_SUMMARY_SQL = (
    "SELECT v.id, v.skill_id, s.name, v.version, v.scan_status::text AS scan_status"
    " FROM skill_versions v JOIN skills s ON s.id = v.skill_id"
    " WHERE v.id = ANY(CAST(:ids AS uuid[]))"
)
_KNOWLEDGE_SUMMARY_SQL = "SELECT id, name FROM knowledge_bases WHERE id = ANY(CAST(:ids AS uuid[]))"


async def _summaries(conn: AsyncConnection, sql: str, ids: set[str]) -> dict[str, object]:
    """Map id → row for one attachment kind. RLS keeps this workspace-scoped, so
    a foreign-workspace id simply resolves to nothing (IA5)."""
    if not ids:
        return {}
    rows = (await conn.execute(text(sql), {"ids": sorted(ids)})).all()
    return {str(row.id): row for row in rows}


async def _hydrate(conn: AsyncConnection, agents: Sequence[AgentOut]) -> None:
    """Fill the D-AI4 summaries on already-projected agents. Three queries for
    the whole batch (so the list endpoint stays O(1) in agents, not N+1); the
    per-agent mapping then replays each agent's own `attach_order`. A reference
    whose row is gone is skipped here but kept in the id array — the UI shows it
    as "unavailable" rather than silently dropping it.
    """
    if not agents:
        return
    tools = await _summaries(
        conn, _TOOL_SUMMARY_SQL, {tid for agent in agents for tid in agent.tool_ids}
    )
    skills = await _summaries(
        conn, _SKILL_SUMMARY_SQL, {sid for agent in agents for sid in agent.skill_version_ids}
    )
    knowledge = await _summaries(
        conn,
        _KNOWLEDGE_SUMMARY_SQL,
        {kid for agent in agents for kid in agent.knowledge_base_ids},
    )
    for agent in agents:
        agent.tools = [
            AgentToolSummary(
                id=str(row.id),  # type: ignore[attr-defined]
                name=str(row.name),  # type: ignore[attr-defined]
                description=str(row.description or ""),  # type: ignore[attr-defined]
                side_effecting=bool(row.side_effecting),  # type: ignore[attr-defined]
                review_status=str(row.review_status),  # type: ignore[attr-defined]
                mcp_server_id=str(row.mcp_server_id) if row.mcp_server_id else None,  # type: ignore[attr-defined]
                mcp_server_name=row.mcp_server_name,  # type: ignore[attr-defined]
                kind=str(row.kind),  # type: ignore[attr-defined]
            )
            for row in (tools.get(tool_id) for tool_id in agent.tool_ids)
            if row is not None
        ]
        agent.skills = [
            AgentSkillSummary(
                skill_version_id=str(row.id),  # type: ignore[attr-defined]
                skill_id=str(row.skill_id),  # type: ignore[attr-defined]
                name=str(row.name),  # type: ignore[attr-defined]
                version=int(row.version),  # type: ignore[attr-defined]
                scan_status=str(row.scan_status),  # type: ignore[attr-defined]
            )
            for row in (skills.get(version_id) for version_id in agent.skill_version_ids)
            if row is not None
        ]
        agent.knowledge = [
            AgentKnowledgeSummary(id=str(row.id), name=str(row.name))  # type: ignore[attr-defined]
            for row in (knowledge.get(kb_id) for kb_id in agent.knowledge_base_ids)
            if row is not None
        ]


async def _load(conn: AsyncConnection, agent_id: str) -> AgentOut:
    row = (await conn.execute(text(f"{_SELECT} WHERE a.id = :id"), {"id": agent_id})).first()
    if row is None:
        raise ApiError(404, "not_found", f"agent {agent_id} not found")
    agent = _agent_out(row)
    await _hydrate(conn, [agent])
    return agent


async def _validate_attachments(conn: AsyncConnection, fields: _VersionFields) -> None:
    await check_model_profile_id(conn, fields.model_profile_id)
    await check_persona_id(conn, fields.persona_id)
    await check_policy_ids(conn, fields.policy_ids)
    await check_skill_versions(conn, fields.skill_version_ids)
    await check_tool_ids(conn, fields.tool_ids)
    await check_knowledge_base_ids(conn, fields.knowledge_base_ids)


async def _insert_version(
    conn: AsyncConnection, *, workspace_id: str, agent_id: str, version: int, fields: _VersionFields
) -> str:
    """Insert an `agent_versions` row + its attachment join rows; return its id.
    The caller repoints `agents.active_version_id` to it."""
    version_id = str(uuid7())
    await conn.execute(
        text(
            "INSERT INTO agent_versions"
            " (id, workspace_id, agent_id, version, instructions, model_profile_id,"
            " persona_id, policy_ids, allow_general_subagents, memory_mode, model_tier)"
            " VALUES (:id, :ws, :agent_id, :version, :instructions, :model_profile_id,"
            " :persona_id, CAST(:policy_ids AS uuid[]), :allow_general_subagents, :memory_mode,"
            " :model_tier)"
        ),
        {
            "id": version_id,
            "ws": workspace_id,
            "agent_id": agent_id,
            "version": version,
            "instructions": fields.instructions,
            "model_profile_id": fields.model_profile_id,
            "persona_id": fields.persona_id,
            "policy_ids": list(fields.policy_ids),
            "allow_general_subagents": fields.allow_general_subagents,
            "memory_mode": fields.memory_mode,
            "model_tier": fields.model_tier,
        },
    )
    await _insert_join(
        conn, workspace_id, version_id, "agent_skills", "skill_version_id", fields.skill_version_ids
    )
    await _insert_join(conn, workspace_id, version_id, "agent_tools", "tool_id", fields.tool_ids)
    await _insert_join(
        conn,
        workspace_id,
        version_id,
        "agent_knowledge",
        "knowledge_base_id",
        fields.knowledge_base_ids,
    )
    return version_id


async def _insert_join(
    conn: AsyncConnection,
    workspace_id: str,
    version_id: str,
    table: str,
    column: str,
    ids: Sequence[str],
) -> None:
    for order, ref_id in enumerate(ids):
        await conn.execute(
            text(
                f"INSERT INTO {table} (id, workspace_id, agent_version_id, {column}, attach_order)"
                f" VALUES (:id, :ws, :version_id, :ref_id, :attach_order)"
            ),
            {
                "id": str(uuid7()),
                "ws": workspace_id,
                "version_id": version_id,
                "ref_id": ref_id,
                "attach_order": order,
            },
        )


@agents_router.get("")
async def list_agents(ctx: WorkspaceDep, deps: DepsDep) -> AgentPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (await conn.execute(text(f"{_SELECT} ORDER BY a.name"))).all()
        items = [_agent_out(row) for row in rows]
        await _hydrate(conn, items)
    return AgentPage(items=items)


@agents_router.get("/{agent_id}")
async def get_agent(agent_id: str, ctx: WorkspaceDep, deps: DepsDep) -> AgentOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        return await _load(conn, agent_id)


@agents_router.post("", status_code=201)
async def create_agent(body: AgentCreate, ctx: WorkspaceDep, deps: DepsDep) -> AgentOut:
    agent_id = str(uuid7())
    fields = _VersionFields(
        instructions=body.instructions,
        model_profile_id=body.model_profile_id or None,
        persona_id=body.persona_id or None,
        policy_ids=body.policy_ids,
        allow_general_subagents=body.allow_general_subagents,
        memory_mode=body.memory_mode,
        model_tier=body.model_tier,
        skill_version_ids=body.skill_version_ids,
        tool_ids=body.tool_ids,
        knowledge_base_ids=body.knowledge_base_ids,
    )
    async with _tx(deps, ctx.workspace_id) as conn:
        await _validate_attachments(conn, fields)
        try:
            await conn.execute(
                text(
                    "INSERT INTO agents (id, workspace_id, name, description)"
                    " VALUES (:id, :ws, :name, :description)"
                ),
                {
                    "id": agent_id,
                    "ws": ctx.workspace_id,
                    "name": body.name,
                    "description": body.description,
                },
            )
        except IntegrityError as error:
            raise ApiError(
                409, "conflict", f"an agent named {body.name!r} already exists"
            ) from error
        version_id = await _insert_version(
            conn, workspace_id=ctx.workspace_id, agent_id=agent_id, version=1, fields=fields
        )
        await conn.execute(
            text("UPDATE agents SET active_version_id = :vid, updated_at = now() WHERE id = :id"),
            {"vid": version_id, "id": agent_id},
        )
        return await _load(conn, agent_id)


@agents_router.patch("/{agent_id}")
async def update_agent(
    agent_id: str, body: AgentUpdate, ctx: WorkspaceDep, deps: DepsDep
) -> AgentOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        base = (await conn.execute(text(f"{_SELECT} WHERE a.id = :id"), {"id": agent_id})).first()
        if base is None:
            raise ApiError(404, "not_found", f"agent {agent_id} not found")

        if body.name is not None:
            try:
                await conn.execute(
                    text("UPDATE agents SET name = :name, updated_at = now() WHERE id = :id"),
                    {"name": body.name, "id": agent_id},
                )
            except IntegrityError as error:
                raise ApiError(
                    409, "conflict", f"an agent named {body.name!r} already exists"
                ) from error

        # Keyed on `model_fields_set`, not `is not None`: an explicit `null`
        # clears the description, while omitting the key leaves it alone. The
        # `name` branch above cannot make that distinction and does not need to
        # (min_length=1 forbids clearing a name). Deliberately outside the
        # `_VERSION_FIELDS` check -- editing a description must not publish an
        # immutable version, because nothing at run time reads it (D-AI11).
        if "description" in body.model_fields_set:
            await conn.execute(
                text("UPDATE agents SET description = :d, updated_at = now() WHERE id = :id"),
                {"d": body.description, "id": agent_id},
            )

        if _VERSION_FIELDS & body.model_fields_set:
            fields = _merge_version(body, base)
            await _validate_attachments(conn, fields)
            next_version = (
                await conn.execute(
                    text(
                        "SELECT COALESCE(MAX(version), 0) + 1 FROM agent_versions"
                        " WHERE agent_id = :id"
                    ),
                    {"id": agent_id},
                )
            ).scalar_one()
            version_id = await _insert_version(
                conn,
                workspace_id=ctx.workspace_id,
                agent_id=agent_id,
                version=next_version,
                fields=fields,
            )
            await conn.execute(
                text(
                    "UPDATE agents SET active_version_id = :vid, updated_at = now() WHERE id = :id"
                ),
                {"vid": version_id, "id": agent_id},
            )
        return await _load(conn, agent_id)


def _merge_version(body: AgentUpdate, base: object) -> _VersionFields:
    """Overlay the request's version-bearing fields onto the current active
    version; omitted fields copy forward from `base` (§P-AGENTS.2)."""
    fields_set = body.model_fields_set

    def scalar(field: str, current: str | None) -> str | None:
        if field not in fields_set:
            return current
        return getattr(body, field) or None  # "" / None => detach

    def lst(field: str, current: object) -> list[str]:
        if field not in fields_set:
            return _ids(current)
        return [str(item) for item in (getattr(body, field) or [])]

    instructions = (
        body.instructions
        if "instructions" in fields_set and body.instructions is not None
        else str(base.instructions or _DEFAULT_INSTRUCTIONS)  # type: ignore[attr-defined]
    )
    allow_general = (
        body.allow_general_subagents
        if "allow_general_subagents" in fields_set and body.allow_general_subagents is not None
        else bool(base.allow_general_subagents)  # type: ignore[attr-defined]
    )
    memory_mode = (
        body.memory_mode
        if "memory_mode" in fields_set and body.memory_mode is not None
        else str(base.memory_mode or _DEFAULT_MEMORY_MODE)  # type: ignore[attr-defined]
    )
    return _VersionFields(
        instructions=instructions,
        model_profile_id=scalar(
            "model_profile_id",
            str(base.model_profile_id) if base.model_profile_id else None,  # type: ignore[attr-defined]
        ),
        persona_id=scalar(
            "persona_id",
            str(base.persona_id) if base.persona_id else None,  # type: ignore[attr-defined]
        ),
        policy_ids=lst("policy_ids", base.policy_ids),  # type: ignore[attr-defined]
        allow_general_subagents=allow_general,
        memory_mode=memory_mode,
        model_tier=scalar(
            "model_tier",
            str(base.model_tier) if base.model_tier else None,  # type: ignore[attr-defined]
        ),
        skill_version_ids=lst("skill_version_ids", base.skill_version_ids),  # type: ignore[attr-defined]
        tool_ids=lst("tool_ids", base.tool_ids),  # type: ignore[attr-defined]
        knowledge_base_ids=lst("knowledge_base_ids", base.knowledge_base_ids),  # type: ignore[attr-defined]
    )


@agents_router.delete("/{agent_id}", status_code=204, response_class=Response)
async def delete_agent(agent_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM agents WHERE id = :id RETURNING id"), {"id": agent_id}
        )
        if result.first() is None:
            raise ApiError(404, "not_found", f"agent {agent_id} not found")
    return Response(status_code=204)
