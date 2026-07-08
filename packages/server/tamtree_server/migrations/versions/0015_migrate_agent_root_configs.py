"""P-AGENTS.5 one-time data migration: convert inline Agent-root config into
standalone `agents` rows and repoint the crew node to `agent_id`.

Completes the "one way to configure a lead" goal: after this runs, every
`tamtree.agent` node references a real agent instead of carrying inline
instructions/model/tools/skills. Both the mutable `draft_definition` and the
currently-active published `flow_versions` snapshot are converted; older
published snapshots are immutable historical records and are left untouched
(nothing re-parses them — no rollback endpoint exists, and runs use the active
version or the draft).

Portability: iterates workspaces and sets `app.workspace_id` per workspace (so
it works whether the migration role bypasses RLS or is a FORCE-RLS owner) and
also filters by `workspace_id` explicitly. Idempotent: a node that already has
`agent_id` is skipped, so a retried upgrade is a no-op. In practice inline
`persona`/`policies` never exist (the node manifest never declared them, so the
flow validator rejected them) — that branch is defensive and expected dead.
This is a data migration; `downgrade` is a no-op (irreversible).
"""

import json
import uuid
from collections.abc import Sequence
from typing import Any

from alembic import op
from sqlalchemy import text
from sqlalchemy.engine import Connection

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

_AGENT_NODE_TYPE = "tamtree.agent"
_DEFAULT_INSTRUCTIONS = "You are the lead agent of this crew."
# Params that stay on the crew node (crew composition + loop knobs are not the
# agent's concern); everything else moves into the agent.
_KEEP_PARAMS = (
    "members",
    "max_iterations",
    "segment_max_turns",
    "human_input_timeout_s",
    "timeout_default",
)


def _uuids(values: Sequence[object]) -> list[str]:
    out: list[str] = []
    for value in values:
        try:
            out.append(str(uuid.UUID(str(value))))
        except (ValueError, TypeError):
            continue  # skip malformed ids rather than abort the migration
    return out


def _unique_name(bind: Connection, ws: str, table: str, base: str) -> str:
    name, n = base, 1
    while (
        bind.execute(
            text(f"SELECT 1 FROM {table} WHERE workspace_id = :ws AND name = :n"),
            {"ws": ws, "n": name},
        ).first()
        is not None
    ):
        n += 1
        name = f"{base} ({n})"
    return name


def _ensure_versioned(
    bind: Connection,
    ws: str,
    table: str,
    versions: str,
    fk: str,
    content: str,
    cache: dict[tuple[str, str], str],
) -> str:
    """Create (or reuse) a persona/policy row carrying `content` as its active
    version; returns the parent id. Deduped per (workspace, content)."""
    key = (ws, content)
    if key in cache:
        return cache[key]
    name = _unique_name(bind, ws, table, f"Migrated {table[:-1]}")
    parent_id = bind.execute(
        text(f"INSERT INTO {table} (workspace_id, name) VALUES (:ws, :n) RETURNING id"),
        {"ws": ws, "n": name},
    ).scalar_one()
    version_id = bind.execute(
        text(
            f"INSERT INTO {versions} (workspace_id, {fk}, version, content_md)"
            f" VALUES (:ws, :pid, 1, :c) RETURNING id"
        ),
        {"ws": ws, "pid": parent_id, "c": content},
    ).scalar_one()
    bind.execute(
        text(f"UPDATE {table} SET active_version_id = :vid WHERE id = :id"),
        {"vid": version_id, "id": parent_id},
    )
    cache[key] = str(parent_id)
    return str(parent_id)


def _attach(
    bind: Connection,
    ws: str,
    version_id: str,
    table: str,
    column: str,
    ref_table: str,
    ids: list[str],
) -> None:
    """Insert agent_skills/agent_tools rows, guarding against ids with no
    matching row (a dangling ref would violate the FK)."""
    valid = _uuids(ids)
    if not valid:
        return
    existing = {
        str(row.id)
        for row in bind.execute(
            text(f"SELECT id FROM {ref_table} WHERE id = ANY(CAST(:ids AS uuid[]))"),
            {"ids": valid},
        ).all()
    }
    order = 0
    for ref_id in valid:
        if ref_id not in existing:
            continue
        bind.execute(
            text(
                f"INSERT INTO {table} (workspace_id, agent_version_id, {column}, attach_order)"
                f" VALUES (:ws, :vid, :ref, :o)"
            ),
            {"ws": ws, "vid": version_id, "ref": ref_id, "o": order},
        )
        order += 1


def _create_agent(
    bind: Connection,
    ws: str,
    flow_name: str,
    params: dict[str, Any],
    persona_cache: dict[tuple[str, str], str],
    policy_cache: dict[tuple[str, str], str],
) -> str:
    model_profile_id = None
    mp_name = params.get("model_profile")
    if mp_name:
        model_profile_id = bind.execute(
            text("SELECT id FROM model_profiles WHERE workspace_id = :ws AND name = :n"),
            {"ws": ws, "n": mp_name},
        ).scalar()

    persona_id = None
    if params.get("persona"):  # defensive; unreachable via the API (see docstring)
        persona_id = _ensure_versioned(
            bind, ws, "personas", "persona_versions", "persona_id", params["persona"], persona_cache
        )
    policy_ids = [
        _ensure_versioned(bind, ws, "policies", "policy_versions", "policy_id", text_, policy_cache)
        for text_ in (params.get("policies") or [])
        if text_
    ]

    agent_name = _unique_name(bind, ws, "agents", f"{flow_name} agent")
    agent_id = bind.execute(
        text("INSERT INTO agents (workspace_id, name) VALUES (:ws, :n) RETURNING id"),
        {"ws": ws, "n": agent_name},
    ).scalar_one()
    version_id = bind.execute(
        text(
            "INSERT INTO agent_versions (workspace_id, agent_id, version, instructions,"
            " model_profile_id, persona_id, policy_ids, allow_general_subagents)"
            " VALUES (:ws, :aid, 1, :ins, :mp, :pid, CAST(:pol AS uuid[]), :ags) RETURNING id"
        ),
        {
            "ws": ws,
            "aid": agent_id,
            "ins": params.get("instructions") or _DEFAULT_INSTRUCTIONS,
            "mp": model_profile_id,
            "pid": persona_id,
            "pol": policy_ids,
            "ags": bool(params.get("allow_general_subagents", False)),
        },
    ).scalar_one()

    _attach(
        bind,
        ws,
        version_id,
        "agent_skills",
        "skill_version_id",
        "skill_versions",
        list(params.get("skills") or []),
    )
    tool_ids = [
        tool["id"]
        for tool in (params.get("tools") or [])
        if isinstance(tool, dict) and tool.get("id")
    ]
    _attach(bind, ws, version_id, "agent_tools", "tool_id", "tools", tool_ids)

    bind.execute(
        text("UPDATE agents SET active_version_id = :vid WHERE id = :id"),
        {"vid": version_id, "id": agent_id},
    )
    return str(agent_id)


def _agent_node(data: dict[str, Any] | None) -> dict[str, Any] | None:
    for node in (data or {}).get("nodes", []):
        if isinstance(node, dict) and node.get("type") == _AGENT_NODE_TYPE:
            return node
    return None


def _is_unconverted(node: dict[str, Any] | None) -> bool:
    return node is not None and not (node.get("params") or {}).get("agent_id")


def _repoint(node: dict[str, Any], agent_id: str) -> None:
    params = node.get("params") or {}
    kept = {key: params[key] for key in _KEEP_PARAMS if key in params}
    kept["agent_id"] = agent_id
    node["params"] = kept


def run_migration(bind: Connection) -> None:
    """The conversion, factored out of `upgrade()` so it can be driven with a
    plain connection in tests (no alembic version-state churn)."""
    persona_cache: dict[tuple[str, str], str] = {}
    policy_cache: dict[tuple[str, str], str] = {}

    for ws_id in bind.execute(text("SELECT id FROM workspaces")).scalars().all():
        ws = str(ws_id)
        bind.execute(text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": ws})
        flows = (
            bind.execute(
                text(
                    "SELECT id, name, draft_definition::text AS draft, active_version_id"
                    " FROM flows WHERE workspace_id = :ws"
                ),
                {"ws": ws},
            )
            .mappings()
            .all()
        )
        for flow in flows:
            draft = json.loads(flow["draft"]) if flow["draft"] else None
            av = None
            published = None
            if flow["active_version_id"]:
                av = (
                    bind.execute(
                        text(
                            "SELECT id, version, definition::text AS def FROM flow_versions"
                            " WHERE id = :id AND workspace_id = :ws"
                        ),
                        {"id": flow["active_version_id"], "ws": ws},
                    )
                    .mappings()
                    .first()
                )
                published = json.loads(av["def"]) if av and av["def"] else None

            dnode, pnode = _agent_node(draft), _agent_node(published)
            if not _is_unconverted(dnode) and not _is_unconverted(pnode):
                continue  # no crew lead to convert, or already converted (idempotent)

            # One agent per flow: reuse an id if one side was already converted,
            # else create it from the unconverted source (draft preferred).
            existing = next(
                (
                    (node["params"] or {})["agent_id"]
                    for node in (dnode, pnode)
                    if node is not None and (node.get("params") or {}).get("agent_id")
                ),
                None,
            )
            if existing:
                agent_id = str(existing)
            else:
                source = dnode if _is_unconverted(dnode) else pnode
                assert source is not None
                agent_id = _create_agent(
                    bind, ws, flow["name"], source.get("params") or {}, persona_cache, policy_cache
                )

            if _is_unconverted(dnode) and draft is not None:
                _repoint(dnode, agent_id)  # type: ignore[arg-type]
                bind.execute(
                    text("UPDATE flows SET draft_definition = CAST(:d AS jsonb) WHERE id = :id"),
                    {"d": json.dumps(draft), "id": flow["id"]},
                )
            if not _is_unconverted(pnode) or published is None or av is None:
                continue
            _repoint(pnode, agent_id)  # type: ignore[arg-type]
            new_def = published
            # Published snapshots are immutable: write a NEW version and repoint,
            # never mutate the historical row.
            next_version = bind.execute(
                text("SELECT COALESCE(MAX(version), 0) + 1 FROM flow_versions WHERE flow_id = :id"),
                {"id": flow["id"]},
            ).scalar_one()
            new_version_id = bind.execute(
                text(
                    "INSERT INTO flow_versions (workspace_id, flow_id, version, definition, status,"
                    " eval_score, published_by, published_at)"
                    " SELECT workspace_id, flow_id, :v, CAST(:d AS jsonb), status, eval_score,"
                    " published_by, published_at FROM flow_versions WHERE id = :old RETURNING id"
                ),
                {"v": next_version, "d": json.dumps(new_def), "old": av["id"]},
            ).scalar_one()
            bind.execute(
                text("UPDATE flows SET active_version_id = :nv WHERE id = :id"),
                {"nv": new_version_id, "id": flow["id"]},
            )


def upgrade() -> None:
    run_migration(op.get_bind())


def downgrade() -> None:
    # Irreversible data migration: the created agents and rewritten definitions
    # are left in place (see module docstring).
    pass
