"""flow-test-management R4: migration `1792100000` deletes the cases a test
case can no longer be — scoped to one step, or starting mid-flow — and keeps
whole-flow cases and conversation cases (no fixture) untouched.

Drives `run_migration` with a plain sync connection against the head schema,
the pattern `test_migration_0015` established."""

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
    / "1792100000_whole_flow_test_cases.py"
)


def _load_run_migration() -> Callable[[Any], None]:
    spec = importlib.util.spec_from_file_location("m_whole_flow_cases", _MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_migration  # type: ignore[no-any-return]


@pytest.fixture
def sync_engine(migrated_db: str) -> Iterator[Engine]:
    engine = create_engine(migrated_db.replace("+asyncpg", "+psycopg"))
    yield engine
    engine.dispose()


def test_only_whole_flow_and_conversation_cases_survive(sync_engine: Engine) -> None:
    run_migration = _load_run_migration()
    with sync_engine.begin() as conn:
        workspace_id = str(uuid.uuid4())
        conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, 'w', :slug)"),
            {"id": workspace_id, "slug": f"w-{uuid.uuid4().hex[:8]}"},
        )
        suite_id = str(uuid.uuid4())
        conn.execute(
            text(
                "INSERT INTO eval_suites (id, workspace_id, name, description)"
                " VALUES (:id, :ws, :name, '')"
            ),
            {"id": suite_id, "ws": workspace_id, "name": f"s-{suite_id[:8]}"},
        )
        fixtures: dict[str, Any] = {
            "flow": {"v": 1, "scope": {"kind": "flow"}, "trigger": {"items": []}},
            "no scope": {"v": 1, "trigger": {"items": []}},
            "step": {"v": 1, "scope": {"kind": "step", "node": "greet"}},
            "from": {"v": 1, "scope": {"kind": "from", "node": "greet"}},
            "conversation": None,
        }
        for name, fixture in fixtures.items():
            conn.execute(
                text(
                    "INSERT INTO eval_cases (id, workspace_id, suite_id, name, input,"
                    " assertions, weight, source, fixture)"
                    " VALUES (:id, :ws, :suite, :name, '{}'::jsonb, '[]'::jsonb, 1, 'manual',"
                    " CAST(:fixture AS jsonb))"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "ws": workspace_id,
                    "suite": suite_id,
                    "name": name,
                    "fixture": json.dumps(fixture) if fixture is not None else None,
                },
            )

        run_migration(conn)

        kept = {
            str(row.name)
            for row in conn.execute(
                text("SELECT name FROM eval_cases WHERE suite_id = :id"), {"id": suite_id}
            )
        }
    assert kept == {"flow", "no scope", "conversation"}
