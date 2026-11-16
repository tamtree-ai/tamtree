"""Lead agent authoring LA1: blank crew members -> workspace agents.

Drives `run_migration` (factored out of the alembic `upgrade`) with a plain
sync connection against the head schema, as `test_migration_0015` does.
Covers: one agent per member shared by draft and snapshot, the full override
key strip, draft-only differences kept as overrides, the immutable
new-published-version repoint with CE19 pins, every field kind, resolved
persona/policy text, an unresolved model profile, an already-based member, a
name collision, and idempotency.
"""

import importlib.util
import json
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import tamtree_server
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

_MIGRATION = (
    Path(tamtree_server.__file__).parent
    / "migrations"
    / "versions"
    / "1793100000_migrate_blank_crew_members.py"
)

_OVERRIDE_KEYS = {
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
}


def _load_run_migration() -> Callable[[Any], None]:
    spec = importlib.util.spec_from_file_location("m1793100000", _MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_migration  # type: ignore[no-any-return]


@pytest.fixture
def sync_engine(migrated_db: str) -> Iterator[Engine]:
    engine = create_engine(migrated_db.replace("+asyncpg", "+psycopg"))
    yield engine
    engine.dispose()


def _crew_def(members: list[dict[str, Any]], lead_agent: str) -> dict[str, Any]:
    return {
        "flow_type": "crew",
        "nodes": [
            {
                "id": "lead",
                "type": "tamtree.agent",
                "position": [0.0, 0.0],
                "params": {"agent_id": lead_agent, "members": members},
            }
        ],
        "connections": [],
        "nodes_in_order": ["lead"],
    }


def _agent(conn: Connection, ws: str, name: str) -> str:
    agent_id = conn.execute(
        text("INSERT INTO agents (workspace_id, name) VALUES (:ws, :n) RETURNING id"),
        {"ws": ws, "n": name},
    ).scalar_one()
    version_id = conn.execute(
        text(
            "INSERT INTO agent_versions (workspace_id, agent_id, version, instructions)"
            " VALUES (:ws, :aid, 1, 'lead') RETURNING id"
        ),
        {"ws": ws, "aid": agent_id},
    ).scalar_one()
    conn.execute(
        text("UPDATE agents SET active_version_id = :v WHERE id = :id"),
        {"v": version_id, "id": agent_id},
    )
    return str(agent_id)


def _seed(engine: Engine) -> dict[str, Any]:
    ws = str(uuid.uuid4())
    ids: dict[str, Any] = {"ws": ws}
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, 'la1', :slug)"),
            {"id": ws, "slug": f"la1-{ws[:8]}"},
        )
        skill_id, sv1 = str(uuid.uuid4()), str(uuid.uuid4())
        conn.execute(
            text("INSERT INTO skills (id, workspace_id, name) VALUES (:id, :ws, 'refunds')"),
            {"id": skill_id, "ws": ws},
        )
        conn.execute(
            text(
                "INSERT INTO skill_versions (id, workspace_id, skill_id, version, content_md,"
                " scan_status) VALUES (:id, :ws, :sid, 1, 'body', 'clean')"
            ),
            {"id": sv1, "ws": ws, "sid": skill_id},
        )
        tool_a, tool_b = str(uuid.uuid4()), str(uuid.uuid4())
        for tool_id, name in ((tool_a, "lookup"), (tool_b, "refund")):
            conn.execute(
                text(
                    "INSERT INTO tools (id, workspace_id, name, kind) VALUES"
                    " (:id, :ws, :n, CAST('native' AS tool_kind))"
                ),
                {"id": tool_id, "ws": ws, "n": name},
            )
        conn.execute(
            text(
                "INSERT INTO model_profiles (workspace_id, name, provider, model)"
                " VALUES (:ws, 'smart', 'anthropic', 'claude-x')"
            ),
            {"ws": ws},
        )
        persona_id = str(uuid.uuid4())
        conn.execute(
            text("INSERT INTO personas (id, workspace_id, name) VALUES (:id, :ws, 'Calm')"),
            {"id": persona_id, "ws": ws},
        )
        lead = _agent(conn, ws, "Crew lead")
        based_on = _agent(conn, ws, "Billing specialist")
        # The migrated name "Crew · Writer" is already taken.
        _agent(conn, ws, "Crew · Writer")

        researcher = {
            "name": "Researcher",
            "description": "Finds things",
            "instructions": "Dig deep.",
            "model_profile": "smart",
            "model_tier": "deep",
            "persona_id": persona_id,
            "skills": [sv1],
            "tool_ids": [tool_a],
            "builtin_tools": [{"id": "web_fetch", "allow_autonomous": True}],
        }
        writer = {
            "name": "Writer",
            "description": "Writes",
            "instructions": "",
            "persona": "Warm and brief.",
            "policies": ["Never promise refunds."],
            "tools": [{"id": tool_b, "kind": "native", "allow_autonomous": True}],
            "model_profile": "no-such-profile",
        }
        billing = {"name": "Billing", "description": "Bills", "agent_id": based_on}
        # A native tool materialized by entrypoint: no catalog row behind it.
        notary = {
            "name": "Notary",
            "instructions": "Record decisions.",
            "tools": [{"id": "memory.write", "kind": "native", "entrypoint": "memory.write"}],
        }
        published: list[dict[str, Any]] = [researcher, writer, billing, notary]
        # The draft: Researcher edited (instructions, tools); Writer unchanged;
        # a new draft-only member.
        draft = json.loads(json.dumps(published))
        draft[0]["instructions"] = "Dig deeper."
        draft[0]["tool_ids"] = [tool_a, tool_b]
        draft.append({"name": "Drafty", "description": "New", "instructions": "Hi."})

        flow_id, fv1 = str(uuid.uuid4()), str(uuid.uuid4())
        conn.execute(
            text(
                "INSERT INTO flows (id, workspace_id, name, flow_type, draft_definition)"
                " VALUES (:id, :ws, 'Crew', 'crew', CAST(:d AS jsonb))"
            ),
            {"id": flow_id, "ws": ws, "d": json.dumps(_crew_def(draft, lead))},
        )
        conn.execute(
            text(
                "INSERT INTO flow_versions (id, workspace_id, flow_id, version, definition,"
                " status, note) VALUES (:id, :ws, :fid, 1, CAST(:d AS jsonb), 'published', 'v1')"
            ),
            {"id": fv1, "ws": ws, "fid": flow_id, "d": json.dumps(_crew_def(published, lead))},
        )
        conn.execute(
            text("UPDATE flows SET active_version_id = :fv WHERE id = :id"),
            {"fv": fv1, "id": flow_id},
        )
    ids.update(
        flow_id=flow_id,
        fv1=fv1,
        sv1=sv1,
        tool_a=tool_a,
        tool_b=tool_b,
        persona_id=persona_id,
        lead=lead,
        based_on=based_on,
    )
    return ids


def _members(definition: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {m["name"]: m for m in definition["nodes"][0]["params"]["members"]}


def _migrate(engine: Engine) -> None:
    run_migration = _load_run_migration()
    with engine.begin() as conn:
        run_migration(conn)


def _version(conn: Connection, agent_id: str) -> Any:
    return conn.execute(
        text(
            "SELECT a.name, av.id, av.instructions, av.model_profile_id, av.model_tier,"
            " av.persona_id, av.policy_ids, av.builtin_tools, av.memory_mode,"
            " av.allow_general_subagents"
            " FROM agents a JOIN agent_versions av ON av.id = a.active_version_id"
            " WHERE a.id = :id"
        ),
        {"id": agent_id},
    ).one()


def _tools(conn: Connection, version_id: str) -> list[tuple[str, bool]]:
    rows = conn.execute(
        text(
            "SELECT tool_id, allow_autonomous FROM agent_tools"
            " WHERE agent_version_id = :v ORDER BY attach_order"
        ),
        {"v": version_id},
    ).all()
    return [(str(row.tool_id), row.allow_autonomous) for row in rows]


def test_blank_members_become_agents(sync_engine: Engine) -> None:
    seed = _seed(sync_engine)
    _migrate(sync_engine)

    with sync_engine.connect() as conn:
        flow = conn.execute(
            text("SELECT draft_definition, active_version_id FROM flows WHERE id = :id"),
            {"id": seed["flow_id"]},
        ).one()
        draft = _members(flow.draft_definition)

        # The snapshot was not mutated; a new version is active.
        assert str(flow.active_version_id) != seed["fv1"]
        old = conn.execute(
            text("SELECT definition FROM flow_versions WHERE id = :id"), {"id": seed["fv1"]}
        ).scalar_one()
        assert "agent_id" not in _members(old)["Researcher"]
        new = conn.execute(
            text("SELECT version, definition, status, note FROM flow_versions WHERE id = :id"),
            {"id": flow.active_version_id},
        ).one()
        assert (new.version, new.status, new.note) == (2, "published", "v1")
        live = _members(new.definition)

        # One agent per member, shared by draft and snapshot.
        researcher_id = live["Researcher"]["agent_id"]
        writer_id = live["Writer"]["agent_id"]
        assert draft["Researcher"]["agent_id"] == researcher_id
        assert draft["Writer"]["agent_id"] == writer_id

        # Researcher: every field kind mapped onto the agent.
        r = _version(conn, researcher_id)
        assert r.name == "Crew · Researcher"
        assert r.instructions == "Dig deep."  # from the snapshot, not the draft
        assert r.model_profile_id is not None
        assert r.model_tier == "deep"
        assert str(r.persona_id) == seed["persona_id"]
        assert r.builtin_tools == [{"id": "web_fetch", "allow_autonomous": True}]
        assert (r.memory_mode, r.allow_general_subagents) == ("long_term", False)
        assert _tools(conn, str(r.id)) == [(seed["tool_a"], False)]
        skills = conn.execute(
            text("SELECT skill_version_id FROM agent_skills WHERE agent_version_id = :v"),
            {"v": r.id},
        ).scalars()
        assert [str(s) for s in skills] == [seed["sv1"]]

        # Snapshot members: no override keys, name/description kept, pinned.
        assert set(live["Researcher"]) == {"name", "description", "agent_id", "agent_version_id"}
        assert live["Researcher"]["agent_version_id"] == str(r.id)
        assert live["Researcher"]["description"] == "Finds things"

        # Draft Researcher: no pin; keeps only the facets it changed.
        assert "agent_version_id" not in draft["Researcher"]
        assert draft["Researcher"]["instructions"] == "Dig deeper."
        assert draft["Researcher"]["tool_ids"] == [seed["tool_a"], seed["tool_b"]]
        assert not (set(draft["Researcher"]) & _OVERRIDE_KEYS) - {"instructions", "tool_ids"}

        # Writer: resolved persona/policy text became rows, legacy tools kept
        # their autonomy, empty instructions stayed empty, no default built-ins,
        # and the unknown profile stayed on the member as an override.
        w = _version(conn, writer_id)
        assert w.name == "Crew · Writer (2)"  # collision
        assert w.instructions == ""
        assert w.model_profile_id is None
        assert w.builtin_tools == []
        assert w.persona_id is not None and len(w.policy_ids) == 1
        persona_text = conn.execute(
            text("SELECT content_md FROM persona_versions WHERE persona_id = :p"),
            {"p": w.persona_id},
        ).scalar_one()
        assert persona_text == "Warm and brief."
        assert _tools(conn, str(w.id)) == [(seed["tool_b"], True)]
        for member in (live["Writer"], draft["Writer"]):
            assert set(member) & _OVERRIDE_KEYS == {"model_profile"}
            assert member["model_profile"] == "no-such-profile"

        # The already-based member is untouched.
        assert live["Billing"] == {
            "name": "Billing",
            "description": "Bills",
            "agent_id": seed["based_on"],
        }
        assert draft["Billing"]["agent_id"] == seed["based_on"]

        # The draft-only member got its own agent, built from the draft.
        drafty = draft["Drafty"]
        assert set(drafty) == {"name", "description", "agent_id"}
        assert _version(conn, drafty["agent_id"]).instructions == "Hi."
        assert "Drafty" not in live

        # Notary: its native tool has no catalog row an agent could hold, so
        # the member keeps its `tools` as an override, on both sides.
        for member in (live["Notary"], draft["Notary"]):
            assert set(member) & _OVERRIDE_KEYS == {"tools"}
            assert member["tools"][0]["entrypoint"] == "memory.write"
        n = _version(conn, live["Notary"]["agent_id"])
        assert n.instructions == "Record decisions."
        assert _tools(conn, str(n.id)) == []

        # The lead is not touched.
        assert new.definition["nodes"][0]["params"]["agent_id"] == seed["lead"]


def test_draft_removing_a_facet_overrides_with_blank(sync_engine: Engine) -> None:
    """A draft that dropped a field the snapshot set must not inherit the
    snapshot's value back from the new agent."""
    seed = _seed(sync_engine)
    with sync_engine.begin() as conn:
        draft = conn.execute(
            text("SELECT draft_definition FROM flows WHERE id = :id"), {"id": seed["flow_id"]}
        ).scalar_one()
        researcher = draft["nodes"][0]["params"]["members"][0]
        for key in ("tool_ids", "persona_id", "builtin_tools", "model_tier"):
            researcher.pop(key)
        researcher["instructions"] = "Dig deep."  # back to the snapshot's
        conn.execute(
            text("UPDATE flows SET draft_definition = CAST(:d AS jsonb) WHERE id = :id"),
            {"d": json.dumps(draft), "id": seed["flow_id"]},
        )
    _migrate(sync_engine)

    with sync_engine.connect() as conn:
        draft = conn.execute(
            text("SELECT draft_definition FROM flows WHERE id = :id"), {"id": seed["flow_id"]}
        ).scalar_one()
        member = _members(draft)["Researcher"]
        assert member["tools"] == []
        assert member["persona"] == ""
        assert member["builtin_tools"] == []
        assert member["model_tier"] is None
        assert "instructions" not in member  # same as the snapshot: inherited


def test_migration_is_idempotent(sync_engine: Engine) -> None:
    seed = _seed(sync_engine)
    _migrate(sync_engine)
    with sync_engine.connect() as conn:
        before = conn.execute(
            text("SELECT count(*) FROM agents WHERE workspace_id = :ws"), {"ws": seed["ws"]}
        ).scalar_one()
        versions_before = conn.execute(
            text("SELECT count(*) FROM flow_versions WHERE flow_id = :id"),
            {"id": seed["flow_id"]},
        ).scalar_one()
    _migrate(sync_engine)
    with sync_engine.connect() as conn:
        after = conn.execute(
            text("SELECT count(*) FROM agents WHERE workspace_id = :ws"), {"ws": seed["ws"]}
        ).scalar_one()
        versions_after = conn.execute(
            text("SELECT count(*) FROM flow_versions WHERE flow_id = :id"),
            {"id": seed["flow_id"]},
        ).scalar_one()
    assert (after, versions_after) == (before, versions_before)
    # 3 seeded agents + Researcher, Writer, Notary, Drafty.
    assert before == 7
