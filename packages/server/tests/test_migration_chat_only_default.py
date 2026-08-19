"""Phase-B migration: chat-only workspace default + the knowledge-base pin.

Drives `run_migration` (factored out of the alembic `upgrade`) with a plain sync
connection against the head schema, so it exercises the real SQL without
touching alembic version state — the pattern `test_migration_0015` established.

The three statements have to travel together, and each test here is one of the
holes that opens if they do not: a workspace left with no default at all, and a
knowledge base whose embedding model changes under its existing vectors.
"""

import importlib.util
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
    / "1787098341_chat_only_default_and_kb_pin.py"
)


def _load_run_migration() -> Callable[[Any], None]:
    spec = importlib.util.spec_from_file_location("m_chat_only_default", _MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_migration  # type: ignore[no-any-return]


@pytest.fixture
def sync_engine(migrated_db: str) -> Iterator[Engine]:
    engine = create_engine(migrated_db.replace("+asyncpg", "+psycopg"))
    yield engine
    engine.dispose()


def _workspace(conn: Any, label: str) -> str:
    workspace_id = str(uuid.uuid4())
    conn.execute(
        text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :name, :slug)"),
        {"id": workspace_id, "name": label, "slug": f"{label}-{uuid.uuid4().hex[:8]}"},
    )
    return workspace_id


def _profile(
    conn: Any,
    workspace_id: str,
    name: str,
    *,
    provider: str = "openai",
    model: str = "gpt-test",
    modality: str = "chat",
    is_default: bool = False,
    created_at: str = "2026-01-01",
) -> str:
    return str(
        conn.execute(
            text(
                "INSERT INTO model_profiles"
                " (workspace_id, name, provider, model, modality, is_default, created_at)"
                " VALUES (:ws, :name, :provider, :model, :modality, :is_default, :created_at)"
                " RETURNING id"
            ),
            {
                "ws": workspace_id,
                "name": name,
                "provider": provider,
                "model": model,
                "modality": modality,
                "is_default": is_default,
                "created_at": created_at,
            },
        ).scalar_one()
    )


def _knowledge_base(
    conn: Any, workspace_id: str, name: str, *, embed_profile: str, embed_model: str
) -> None:
    conn.execute(
        text(
            "INSERT INTO knowledge_bases (workspace_id, name, embed_profile, embed_model)"
            " VALUES (:ws, :name, :embed_profile, :embed_model)"
        ),
        {
            "ws": workspace_id,
            "name": name,
            "embed_profile": embed_profile,
            "embed_model": embed_model,
        },
    )


def _defaults(conn: Any, workspace_id: str) -> list[str]:
    return [
        str(row.name)
        for row in conn.execute(
            text(
                "SELECT name FROM model_profiles"
                " WHERE workspace_id = :ws AND is_default ORDER BY name"
            ),
            {"ws": workspace_id},
        ).all()
    ]


def _pins(conn: Any, workspace_id: str) -> dict[str, str]:
    return {
        str(row.name): str(row.embed_profile)
        for row in conn.execute(
            text("SELECT name, embed_profile FROM knowledge_bases WHERE workspace_id = :ws"),
            {"ws": workspace_id},
        ).all()
    }


def test_a_non_chat_default_is_cleared_and_the_oldest_chat_profile_promoted(
    sync_engine: Engine,
) -> None:
    """The dangerous shape: the workspace's only default is an embedding
    profile. Clearing it alone would leave the workspace with no default at all,
    which makes `ExecutionContext.model_profile` raise and fails *every* run —
    not only the embedding ones."""
    run_migration = _load_run_migration()
    with sync_engine.begin() as conn:
        ws = _workspace(conn, "promote")
        _profile(conn, ws, "embed", modality="embedding", is_default=True, created_at="2026-01-01")
        _profile(conn, ws, "chat-older", created_at="2026-02-01")
        _profile(conn, ws, "chat-newer", created_at="2026-03-01")

        run_migration(conn)

        assert _defaults(conn, ws) == ["chat-older"]


def test_a_workspace_with_no_chat_profile_is_left_without_a_default(
    sync_engine: Engine,
) -> None:
    """Nothing is promoted if nothing can chat. A default that cannot serve a
    chat call is the defect being removed, so inventing one would be worse than
    leaving the workspace to say 'add a model'."""
    run_migration = _load_run_migration()
    with sync_engine.begin() as conn:
        ws = _workspace(conn, "nochat")
        _profile(conn, ws, "only-embed", modality="embedding", is_default=True)

        run_migration(conn)

        assert _defaults(conn, ws) == []


def test_a_healthy_chat_default_is_untouched(sync_engine: Engine) -> None:
    run_migration = _load_run_migration()
    with sync_engine.begin() as conn:
        ws = _workspace(conn, "healthy")
        _profile(conn, ws, "chatty", is_default=True)
        _profile(conn, ws, "embed", modality="embedding")

        run_migration(conn)

        assert _defaults(conn, ws) == ["chatty"]


def test_knowledge_bases_are_pinned_to_the_model_they_actually_used(
    sync_engine: Engine,
) -> None:
    """The highest-risk statement in the subproject. Phase B repoints the embed
    paths at the Embedding collection; without this, a KB that already holds
    vectors either hard-fails ingestion on `guard_embedding_drift` or — on the
    query side, which has no guard — silently embeds into an unrelated space and
    returns plausible nonsense."""
    run_migration = _load_run_migration()
    with sync_engine.begin() as conn:
        ws = _workspace(conn, "pin")
        _profile(conn, ws, "chatty", provider="anthropic", model="claude", is_default=True)
        _profile(
            conn, ws, "embedder", provider="openai", model="text-embedding-3", modality="embedding"
        )

        _knowledge_base(
            conn, ws, "matched", embed_profile="", embed_model="openai/text-embedding-3"
        )
        # Embedded by a *chat* model — the bug. Its vectors live in that model's
        # space, so it pins there: wrong-but-consistent beats silently moved.
        _knowledge_base(conn, ws, "chat-embedded", embed_profile="", embed_model="anthropic/claude")
        # Recorded a model this workspace no longer has ⇒ the workspace default,
        # which is what an unpinned KB resolved to at the time.
        _knowledge_base(conn, ws, "orphan", embed_profile="", embed_model="cohere/embed-v3")
        # Never embedded ⇒ stays blank, free to follow the collection.
        _knowledge_base(conn, ws, "virgin", embed_profile="", embed_model="")
        # Already pinned ⇒ untouched.
        _knowledge_base(
            conn, ws, "explicit", embed_profile="embedder", embed_model="openai/text-embedding-3"
        )

        run_migration(conn)

        assert _pins(conn, ws) == {
            "matched": "embedder",
            "chat-embedded": "chatty",
            "orphan": "chatty",
            "virgin": "",
            "explicit": "embedder",
        }


def test_running_twice_changes_nothing(sync_engine: Engine) -> None:
    """It is a data migration over live rows, so a re-run — a retried deploy, a
    replayed history — must be a no-op rather than promoting a second default or
    re-pinning a KB to whatever the default happens to be now."""
    run_migration = _load_run_migration()
    with sync_engine.begin() as conn:
        ws = _workspace(conn, "twice")
        _profile(conn, ws, "embed", modality="embedding", is_default=True, created_at="2026-01-01")
        _profile(conn, ws, "chatty", created_at="2026-02-01")
        _knowledge_base(conn, ws, "kb", embed_profile="", embed_model="cohere/embed-v3")

        run_migration(conn)
        first = (_defaults(conn, ws), _pins(conn, ws))
        run_migration(conn)

        assert (_defaults(conn, ws), _pins(conn, ws)) == first
        assert first == (["chatty"], {"kb": "chatty"})
