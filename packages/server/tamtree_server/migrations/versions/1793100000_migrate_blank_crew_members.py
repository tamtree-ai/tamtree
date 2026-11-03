"""Lead agent authoring LA1 (planning `2026-11-02-lead-agent-authoring`): blank
crew members become workspace agents.

Every agent in a crew is now a workspace agent: the lead already is (0015), and
this does the same for members. A `members[]` entry on a `tamtree.agent` node
with no `agent_id` gets a real `agents` row built from its own fields, and the
entry is repointed to it with every override key removed, so it ends on
**Use base** with nothing overridden.

- **One agent per member, shared by the draft and the active snapshot**, keyed
  by member name (0015's one-agent-per-flow rule, per member). The agent is
  built from the active snapshot's member, or the draft's when the member is
  only in the draft. Where the draft's member differs from the snapshot's, the
  draft keeps the difference as overrides, so unpublished edits survive
  without a second agent.
- **The active snapshot is never mutated.** As 0015 does, a new
  `flow_versions` row carries the repointed definition and becomes active;
  each repointed member is pinned to its new agent's version (CE19). The draft
  gets no pin.
- **Older snapshots are left alone.** Rollback and restore can bring one back;
  they convert it on the way (LA2, D10), not this migration.
- Resolved `persona`/`policies` text (the inline path, no id) becomes
  persona/policy rows, as 0015 did for the lead. Two things stay on the member
  as overrides, because no agent field can hold them: a `model_profile` name
  with no matching profile (dropping it would move the member to the workspace
  default model), and legacy `tools` specs with no catalog row behind them
  (native tools materialized by entrypoint, such as `memory.write`).

Portability and idempotency as 0015: per workspace with `app.workspace_id` set,
a member that already has `agent_id` is skipped. Helpers are copied from 0015,
not imported: migrations stay self-contained. This is a data migration;
`downgrade` is a no-op (irreversible).
"""

import json
import logging
import uuid
from collections.abc import Sequence
from typing import Any

from alembic import op
from sqlalchemy import text
from sqlalchemy.engine import Connection

revision = "1793100000"
down_revision = "1793000000"
branch_labels = None
depends_on = None

_log = logging.getLogger(__name__)

_AGENT_NODE_TYPE = "tamtree.agent"
# Every key the editor treats as a member override: `_AGENT_INHERITED_FIELDS`
# (harness.py) plus the id keys resolved over it (`tool_ids`, `persona_id`,
# `policy_ids`). Left on a repointed member, `tool_ids` would still replace the
# agent's tools and `policy_ids` would re-add its policies.
_OVERRIDE_KEYS = (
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
# Facets compared between the draft and the snapshot, each with the member
# keys that make it up.
_FACETS: dict[str, tuple[str, ...]] = {
    "instructions": ("instructions",),
    "model_profile": ("model_profile",),
    "model_tier": ("model_tier",),
    "skills": ("skills",),
    "tools": ("tool_ids", "tools"),
    "builtin_tools": ("builtin_tools",),
    "persona": ("persona_id", "persona"),
    "policies": ("policy_ids", "policies"),
}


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
    autonomous: dict[str, bool] | None = None,
) -> None:
    """Insert agent_skills/agent_tools rows, guarding against ids with no
    matching row (a dangling ref would violate the FK). `autonomous` only
    applies to `agent_tools`."""
    valid = list(dict.fromkeys(_uuids(ids)))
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
        if autonomous is None:
            bind.execute(
                text(
                    f"INSERT INTO {table} (workspace_id, agent_version_id, {column}, attach_order)"
                    f" VALUES (:ws, :vid, :ref, :o)"
                ),
                {"ws": ws, "vid": version_id, "ref": ref_id, "o": order},
            )
        else:
            bind.execute(
                text(
                    f"INSERT INTO {table} (workspace_id, agent_version_id, {column}, attach_order,"
                    f" allow_autonomous) VALUES (:ws, :vid, :ref, :o, :auto)"
                ),
                {
                    "ws": ws,
                    "vid": version_id,
                    "ref": ref_id,
                    "o": order,
                    "auto": bool(autonomous.get(ref_id, False)),
                },
            )
        order += 1


def _tool_ids(member: dict[str, Any]) -> list[str]:
    """The member's tools as catalog ids: a non-empty `tool_ids` wins, else
    the legacy `tools` dicts' ids (CW-MC 1.2, and 0015's rule)."""
    ids = [str(tid) for tid in (member.get("tool_ids") or []) if tid]
    if ids:
        return ids
    return [
        str(tool["id"])
        for tool in (member.get("tools") or [])
        if isinstance(tool, dict) and tool.get("id")
    ]


def _tool_autonomy(member: dict[str, Any]) -> dict[str, bool]:
    """Per-tool `allow_autonomous` from legacy `tools` dicts; `tool_ids`
    carries none, which is the column's default (False)."""
    if [tid for tid in (member.get("tool_ids") or []) if tid]:
        return {}
    autonomy: dict[str, bool] = {}
    for tool in member.get("tools") or []:
        if isinstance(tool, dict) and tool.get("id"):
            for ref in _uuids([tool["id"]]):
                autonomy[ref] = bool(tool.get("allow_autonomous", False))
    return autonomy


def _builtins(member: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for entry in member.get("builtin_tools") or []:
        if isinstance(entry, dict) and entry.get("id"):
            out.append(
                {"id": str(entry["id"]), "allow_autonomous": bool(entry.get("allow_autonomous"))}
            )
    return out


class _Caches:
    def __init__(self) -> None:
        self.persona: dict[tuple[str, str], str] = {}
        self.policy: dict[tuple[str, str], str] = {}


def _unresolved_legacy_tools(bind: Connection, member: dict[str, Any]) -> bool:
    """Whether the member's legacy `tools` dicts hold a spec with no catalog
    row behind it — a native tool materialized by entrypoint (`memory.write`).
    An agent can't hold one, so the member keeps its `tools` as an override."""
    if [tid for tid in (member.get("tool_ids") or []) if tid]:
        return False
    raw = [
        str(tool["id"])
        for tool in (member.get("tools") or [])
        if isinstance(tool, dict) and tool.get("id")
    ]
    if not raw:
        return False
    valid = _uuids(raw)
    if len(valid) != len(raw):
        return True
    found = {
        str(row.id)
        for row in bind.execute(
            text("SELECT id FROM tools WHERE id = ANY(CAST(:ids AS uuid[]))"), {"ids": valid}
        ).all()
    }
    return not set(valid) <= found


def _create_agent(
    bind: Connection, ws: str, name: str, member: dict[str, Any], caches: _Caches
) -> tuple[str, str, dict[str, Any]]:
    """Insert the agent for one member; returns (agent id, version id, the
    keys the member keeps as overrides because no agent field can hold them)."""
    kept: dict[str, Any] = {}
    model_profile_id = None
    mp_name = member.get("model_profile")
    if mp_name:
        model_profile_id = bind.execute(
            text("SELECT id FROM model_profiles WHERE workspace_id = :ws AND name = :n"),
            {"ws": ws, "n": mp_name},
        ).scalar()
    if mp_name and model_profile_id is None:
        kept["model_profile"] = mp_name
    if _unresolved_legacy_tools(bind, member):
        kept["tools"] = member["tools"]

    # A non-empty `persona_id` wins over resolved text, as in the harness.
    persona_ids = _uuids([member["persona_id"]]) if member.get("persona_id") else []
    persona_id = persona_ids[0] if persona_ids else None
    if persona_id is None and member.get("persona"):
        persona_id = _ensure_versioned(
            bind,
            ws,
            "personas",
            "persona_versions",
            "persona_id",
            member["persona"],
            caches.persona,
        )
    policy_ids = _uuids(list(member.get("policy_ids") or []))
    policy_ids += [
        _ensure_versioned(bind, ws, "policies", "policy_versions", "policy_id", body, caches.policy)
        for body in (member.get("policies") or [])
        if isinstance(body, str) and body
    ]

    agent_name = _unique_name(bind, ws, "agents", name)
    agent_id = bind.execute(
        text("INSERT INTO agents (workspace_id, name) VALUES (:ws, :n) RETURNING id"),
        {"ws": ws, "n": agent_name},
    ).scalar_one()
    # `memory_mode` and `allow_general_subagents` keep their column defaults:
    # members ignore both (CW10).
    version_id = bind.execute(
        text(
            "INSERT INTO agent_versions (workspace_id, agent_id, version, instructions,"
            " model_profile_id, model_tier, persona_id, policy_ids, builtin_tools)"
            " VALUES (:ws, :aid, 1, :ins, :mp, :tier, :pid, CAST(:pol AS uuid[]),"
            " CAST(:bt AS jsonb)) RETURNING id"
        ),
        {
            "ws": ws,
            "aid": agent_id,
            # Empty stays empty: a member is not a lead, so no lead default.
            "ins": member.get("instructions") or "",
            "mp": model_profile_id,
            "tier": member.get("model_tier") or None,
            "pid": persona_id,
            "pol": list(dict.fromkeys(policy_ids)),
            # Empty stays empty, not the default pair new agents get (CE4).
            "bt": json.dumps(_builtins(member)),
        },
    ).scalar_one()

    _attach(
        bind,
        ws,
        version_id,
        "agent_skills",
        "skill_version_id",
        "skill_versions",
        [str(sid) for sid in (member.get("skills") or [])],
    )
    _attach(
        bind,
        ws,
        version_id,
        "agent_tools",
        "tool_id",
        "tools",
        _tool_ids(member),
        autonomous=_tool_autonomy(member),
    )
    bind.execute(
        text("UPDATE agents SET active_version_id = :vid WHERE id = :id"),
        {"vid": version_id, "id": agent_id},
    )
    return str(agent_id), str(version_id), kept


def _facet(member: dict[str, Any], facet: str) -> object:
    """The member's value for one facet, normalized so the draft and the
    snapshot compare equal when they would build the same member."""
    if facet == "tools":
        return (_tool_ids(member), sorted(_tool_autonomy(member).items()))
    if facet == "persona":
        return member.get("persona_id") or None, member.get("persona") or ""
    if facet == "policies":
        return list(member.get("policy_ids") or []), list(member.get("policies") or [])
    if facet == "builtin_tools":
        return _builtins(member)
    if facet == "skills":
        return list(member.get("skills") or [])
    return member.get(facet) or None


def _divergent_overrides(draft: dict[str, Any], base: dict[str, Any]) -> dict[str, Any]:
    """The keys a draft member keeps when its agent was built from `base`: for
    each facet where the two differ, the draft's own value, written so the
    harness reads it as an override (a present key wins, a blank included)."""
    kept: dict[str, Any] = {}
    for facet, keys in _FACETS.items():
        if _facet(draft, facet) == _facet(base, facet):
            continue
        if facet == "tools":
            if [tid for tid in (draft.get("tool_ids") or []) if tid]:
                kept["tool_ids"] = draft["tool_ids"]
            elif draft.get("tools"):
                kept["tools"] = draft["tools"]
            else:
                kept["tools"] = []  # none, not "inherit the agent's"
        elif facet == "persona":
            if draft.get("persona_id"):
                kept["persona_id"] = draft["persona_id"]
            else:
                kept["persona"] = draft.get("persona") or ""
        elif facet == "policies":
            # Policies only ever add, so replace the agent's with the draft's
            # text (or none), then add the draft's ids on top.
            kept["policies"] = list(draft.get("policies") or [])
            if draft.get("policy_ids"):
                kept["policy_ids"] = draft["policy_ids"]
        else:
            (key,) = keys
            kept[key] = draft.get(key, [] if facet in ("skills", "builtin_tools") else None)
            if facet == "instructions" and kept[key] is None:
                kept[key] = ""
    return kept


def _repoint(member: dict[str, Any], agent_id: str, keep: dict[str, Any], pin: str | None) -> None:
    for key in _OVERRIDE_KEYS:
        member.pop(key, None)
    member.update(keep)
    member["agent_id"] = agent_id
    if pin is not None:
        member["agent_version_id"] = pin


def _crew_node(data: dict[str, Any] | None) -> dict[str, Any] | None:
    for node in (data or {}).get("nodes", []):
        if isinstance(node, dict) and node.get("type") == _AGENT_NODE_TYPE:
            return node
    return None


def _members(node: dict[str, Any] | None) -> list[dict[str, Any]]:
    if node is None:
        return []
    members = (node.get("params") or {}).get("members")
    if not isinstance(members, list):
        return []
    return [member for member in members if isinstance(member, dict)]


def _keyed(members: list[dict[str, Any]]) -> dict[tuple[str, int], dict[str, Any]]:
    """Members by (name, occurrence): names are unique in practice, and the
    occurrence keeps a duplicated name from merging two members."""
    seen: dict[str, int] = {}
    keyed: dict[tuple[str, int], dict[str, Any]] = {}
    for member in members:
        name = str(member.get("name") or "")
        index = seen.get(name, 0)
        seen[name] = index + 1
        keyed[(name, index)] = member
    return keyed


def _is_blank(member: dict[str, Any] | None) -> bool:
    return member is not None and not member.get("agent_id")


def _convert_flow(
    bind: Connection,
    ws: str,
    flow_name: str,
    draft: dict[str, Any] | None,
    published: dict[str, Any] | None,
    caches: _Caches,
) -> tuple[bool, bool]:
    """Convert one flow's blank members in place; returns (draft changed,
    snapshot changed)."""
    draft_members = _keyed(_members(_crew_node(draft)))
    pub_members = _keyed(_members(_crew_node(published)))
    draft_changed = pub_changed = False

    for key in list(dict.fromkeys([*pub_members, *draft_members])):
        pmember, dmember = pub_members.get(key), draft_members.get(key)
        if not _is_blank(pmember) and not _is_blank(dmember):
            continue
        name = key[0] or "Member"

        # A side already converted (a retried run) names the agent to reuse.
        existing = next(
            (str(m["agent_id"]) for m in (pmember, dmember) if m and m.get("agent_id")), None
        )
        source = pmember if _is_blank(pmember) else dmember
        assert source is not None
        kept: dict[str, Any] = {}
        if existing is not None:
            agent_id, version_id = existing, None
        else:
            agent_id, version_id, kept = _create_agent(
                bind, ws, f"{flow_name} · {name}", source, caches
            )
        if kept:
            _log.warning(
                "crew %r member %r: %s kept as an override (no agent field holds it)",
                flow_name,
                name,
                ", ".join(sorted(kept)),
            )

        # Compare the draft with the source before either side is repointed:
        # repointing strips the source's keys in place.
        draft_keep: dict[str, Any] = {}
        if _is_blank(dmember) and dmember is not source:
            assert dmember is not None
            draft_keep = _divergent_overrides(dmember, source)
        for field, value in kept.items():
            # The draft changed that facet itself: its own value is the override.
            if field not in draft_keep and not (field == "tools" and "tool_ids" in draft_keep):
                draft_keep[field] = value

        if _is_blank(pmember):
            assert pmember is not None
            _repoint(pmember, agent_id, dict(kept), version_id)
            pub_changed = True
        if _is_blank(dmember):
            assert dmember is not None
            _repoint(dmember, agent_id, draft_keep, None)
            draft_changed = True
    return draft_changed, pub_changed


def run_migration(bind: Connection) -> None:
    """The conversion, factored out of `upgrade()` so it can be driven with a
    plain connection in tests (no alembic version-state churn)."""
    caches = _Caches()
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
                            "SELECT id, definition::text AS def FROM flow_versions"
                            " WHERE id = :id AND workspace_id = :ws"
                        ),
                        {"id": flow["active_version_id"], "ws": ws},
                    )
                    .mappings()
                    .first()
                )
                published = json.loads(av["def"]) if av and av["def"] else None

            draft_changed, pub_changed = _convert_flow(
                bind, ws, flow["name"], draft, published, caches
            )
            if draft_changed and draft is not None:
                bind.execute(
                    text("UPDATE flows SET draft_definition = CAST(:d AS jsonb) WHERE id = :id"),
                    {"d": json.dumps(draft), "id": flow["id"]},
                )
            if not pub_changed or published is None or av is None:
                continue
            # Published snapshots are immutable: write a NEW version and repoint,
            # never mutate the historical row.
            next_version = bind.execute(
                text("SELECT COALESCE(MAX(version), 0) + 1 FROM flow_versions WHERE flow_id = :id"),
                {"id": flow["id"]},
            ).scalar_one()
            new_version_id = bind.execute(
                text(
                    "INSERT INTO flow_versions (workspace_id, flow_id, version, definition, status,"
                    " eval_score, published_by, published_at, note)"
                    " SELECT workspace_id, flow_id, :v, CAST(:d AS jsonb), status, eval_score,"
                    " published_by, published_at, note FROM flow_versions WHERE id = :old"
                    " RETURNING id"
                ),
                {"v": next_version, "d": json.dumps(published), "old": av["id"]},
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
