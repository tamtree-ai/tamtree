"""P-AGENTS.5 one-time migration: inline Agent-root config -> agents rows.

Drives `run_migration` (factored out of the alembic `upgrade`) with a plain
sync connection against the head schema, so it exercises the real conversion
SQL without touching alembic version state. Covers: one agent per flow (draft
+ published share it), node repoint keeping members/loop-knobs, the immutable
new-published-version repoint, the tool-FK guard, and idempotency.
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
from sqlalchemy.engine import Engine

_MIGRATION = (
    Path(tamtree_server.__file__).parent
    / "migrations"
    / "versions"
    / "0015_migrate_agent_root_configs.py"
)


def _load_run_migration() -> Callable[[Any], None]:
    spec = importlib.util.spec_from_file_location("m0015", _MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_migration  # type: ignore[no-any-return]


@pytest.fixture
def sync_engine(migrated_db: str) -> Iterator[Engine]:
    # migrated_db runs the migrations and returns the admin URL.
    engine = create_engine(migrated_db.replace("+asyncpg", "+psycopg"))
    yield engine
    engine.dispose()


def _crew_def(params: dict[str, Any]) -> dict[str, Any]:
    return {
        "flow_type": "crew",
        "nodes": [
            {"id": "lead", "type": "tamtree.agent", "position": [0.0, 0.0], "params": params}
        ],
        "connections": [],
        "nodes_in_order": ["lead"],
    }


def _seed(engine: Engine) -> dict[str, str]:
    ws = str(uuid.uuid4())
    skill_id, sv1 = str(uuid.uuid4()), str(uuid.uuid4())
    tool_id = str(uuid.uuid4())
    dangling_tool = str(uuid.uuid4())
    flow_id, fv1 = str(uuid.uuid4()), str(uuid.uuid4())
    inline = {
        "instructions": "Be great.",
        "skills": [sv1],
        "tools": [
            {"id": tool_id, "kind": "native", "side_effecting": False},
            {"id": dangling_tool, "kind": "native"},  # no matching tools row -> FK guard skips
        ],
        "members": [{"name": "Billing"}],
        "max_iterations": 20,
    }
    definition = json.dumps(_crew_def(inline))
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, 'm15', :slug)"),
            {"id": ws, "slug": f"m15-{ws[:8]}"},
        )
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
        conn.execute(
            text(
                "INSERT INTO tools (id, workspace_id, name, kind) VALUES"
                " (:id, :ws, 'lookup', CAST('native' AS tool_kind))"
            ),
            {"id": tool_id, "ws": ws},
        )
        conn.execute(
            text(
                "INSERT INTO flows (id, workspace_id, name, flow_type, draft_definition)"
                " VALUES (:id, :ws, 'Crew', 'crew', CAST(:d AS jsonb))"
            ),
            {"id": flow_id, "ws": ws, "d": definition},
        )
        conn.execute(
            text(
                "INSERT INTO flow_versions (id, workspace_id, flow_id, version, definition, status)"
                " VALUES (:id, :ws, :fid, 1, CAST(:d AS jsonb), 'published')"
            ),
            {"id": fv1, "ws": ws, "fid": flow_id, "d": definition},
        )
        conn.execute(
            text("UPDATE flows SET active_version_id = :fv WHERE id = :id"),
            {"fv": fv1, "id": flow_id},
        )
    return {"ws": ws, "flow_id": flow_id, "fv1": fv1, "sv1": sv1, "tool_id": tool_id}


def test_migration_converts_inline_config(sync_engine: Engine) -> None:
    seed = _seed(sync_engine)
    ws, flow_id, fv1 = seed["ws"], seed["flow_id"], seed["fv1"]
    run_migration = _load_run_migration()
    with sync_engine.begin() as conn:
        run_migration(conn)

    with sync_engine.connect() as conn:
        # Exactly one agent for the flow; draft + published share it.
        agents = conn.execute(
            text(
                "SELECT a.id, av.instructions FROM agents a"
                " JOIN agent_versions av ON av.id = a.active_version_id"
                " WHERE a.workspace_id = :ws"
            ),
            {"ws": ws},
        ).all()
        assert len(agents) == 1
        agent_id, instructions = str(agents[0].id), agents[0].instructions
        assert instructions == "Be great."

        # Draft node repointed to agent_id; members + loop knobs kept, inline dropped.
        draft = conn.execute(
            text("SELECT draft_definition FROM flows WHERE id = :id"), {"id": flow_id}
        ).scalar_one()
        params = draft["nodes"][0]["params"]
        assert params["agent_id"] == agent_id
        assert params["members"] == [{"name": "Billing"}]
        assert params["max_iterations"] == 20
        assert "instructions" not in params and "skills" not in params and "tools" not in params

        # Attachments: valid skill + valid tool; the dangling tool id is skipped.
        av_id = conn.execute(
            text("SELECT active_version_id FROM agents WHERE id = :id"), {"id": agent_id}
        ).scalar_one()
        skills = (
            conn.execute(
                text("SELECT skill_version_id FROM agent_skills WHERE agent_version_id = :v"),
                {"v": av_id},
            )
            .scalars()
            .all()
        )
        tools = (
            conn.execute(
                text("SELECT tool_id FROM agent_tools WHERE agent_version_id = :v"), {"v": av_id}
            )
            .scalars()
            .all()
        )
        assert [str(s) for s in skills] == [seed["sv1"]]
        assert [str(t) for t in tools] == [seed["tool_id"]]  # dangling one dropped

        # Published version: a NEW immutable row was created and made active;
        # the original snapshot is untouched.
        active = conn.execute(
            text("SELECT active_version_id FROM flows WHERE id = :id"), {"id": flow_id}
        ).scalar_one()
        assert str(active) != fv1
        new_version = conn.execute(
            text("SELECT version, definition FROM flow_versions WHERE id = :id"), {"id": active}
        ).first()
        assert new_version is not None
        assert new_version.version == 2
        assert new_version.definition["nodes"][0]["params"]["agent_id"] == agent_id
        old = conn.execute(
            text("SELECT definition FROM flow_versions WHERE id = :id"), {"id": fv1}
        ).scalar_one()
        assert old["nodes"][0]["params"]["instructions"] == "Be great."  # frozen


def test_migration_is_idempotent(sync_engine: Engine) -> None:
    seed = _seed(sync_engine)
    ws = seed["ws"]
    run_migration = _load_run_migration()
    for _ in range(2):
        with sync_engine.begin() as conn:
            run_migration(conn)
    with sync_engine.connect() as conn:
        count = conn.execute(
            text("SELECT count(*) FROM agents WHERE workspace_id = :ws"), {"ws": ws}
        ).scalar_one()
    assert count == 1  # second run is a no-op
