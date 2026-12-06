"""P1.1 acceptance: migration 0002 — upgrade/downgrade round-trip; every new
table has workspace_id + FORCE RLS; UNIQUE(workspace_id, idempotency_key) on
runs; run_steps monthly partitioning (§10.4); §10.1 ownership-map grants.

`model_pricing` is excluded from the tenant-scoped sweep: §10.2 defines it as
the global per-provider price book with no workspace column (Session-notes
deviation from the blanket accept line). The two H11 `plugin_set_*` tables are
excluded for the same class of reason: plugins are installed per *deployment*
(SEC-G1 — code arrives in the image and loads at boot for every workspace at
once), so a workspace-scoped desired state would be a claim the deployment
cannot honour. Their access control is the §10.1 grants in migration 0055,
including no UPDATE/DELETE on the revisions table for any role the API uses.

`error_reports` (D-E7, migration 0083) is excluded for a third reason: it is
operator data *about* tenant runs, not tenant data. Its `workspace_id` exists
to scope a triage query, never to authorize a read — the rows hold tracebacks
that can contain tenant values, so nothing but the owner may read them at all.
A tenant policy would be strictly weaker than that, and would imply a read
path that must not exist. Its access control is the absence of every grant
except INSERT/DELETE to the worker roles; `test_errorstore.py` asserts both
the worker and the API role are refused a SELECT.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import tamtree_server
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db import create_engine, create_session_factory, workspace_session
from testcontainers.postgres import PostgresContainer

MIGRATIONS_DIR = Path(tamtree_server.__file__).parent / "migrations"
NON_TENANT_TABLES = {
    "alembic_version",
    "users",
    "workspaces",
    "model_pricing",
    # Instance-scoped by design (H11, migration 0055) — see the module docstring.
    "plugin_set_revisions",
    "plugin_set_boot_reports",
    # Operator-scoped by design (D-E7, migration 0083) — see the module docstring.
    "error_reports",
    # Crew step mode H-5b (migration 1793500000): one row per provider key,
    # named by a hash of the provider and key, with no workspace. Workspaces on
    # the platform's own key share its limit, which is the point.
    "provider_rate_buckets",
    # user-profile (migration 1794800000): a pending email change belongs to an
    # account, like `users`, not to any one workspace.
    "email_change_requests",
    # The second factor (migration 1795900000): an account's second factor and
    # its recovery codes, account-wide for the same reason.
    "user_mfa",
    "user_recovery_codes",
    # Linked identities (migration 1796000000): a provider sign-in belongs to
    # an account too.
    "user_identities",
}
ENGINE_ROLE_PASSWORD = "engine-test-password"  # test-container-only


def _url(container: PostgresContainer, user: str, password: str) -> str:
    host = container.get_container_host_ip()
    port = container.get_exposed_port(5432)
    return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/test"


@pytest.fixture
async def engine_role_engine(
    pg_container: PostgresContainer, admin_engine: AsyncEngine
) -> AsyncIterator[AsyncEngine]:
    """Connection as the non-owner, NOBYPASSRLS engine role."""
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(f"ALTER ROLE tamtree_engine WITH LOGIN PASSWORD '{ENGINE_ROLE_PASSWORD}'")
        )
    engine = create_engine(_url(pg_container, "tamtree_engine", ENGINE_ROLE_PASSWORD))
    yield engine
    await engine.dispose()


async def _seed_workspace(admin_engine: AsyncEngine) -> str:
    ws_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": ws_id, "slug": f"ws-{ws_id[:8]}"},
        )
    return ws_id


async def test_every_tenant_scoped_table_has_workspace_id_and_force_rls(
    admin_engine: AsyncEngine,
) -> None:
    async with admin_engine.connect() as conn:
        tables = (
            (
                await conn.execute(
                    text(
                        """
                        SELECT c.relname FROM pg_class c
                        JOIN pg_namespace n ON n.oid = c.relnamespace
                        WHERE n.nspname = 'public'
                          AND c.relkind IN ('r', 'p')
                          AND NOT c.relispartition
                        """
                    )
                )
            )
            .scalars()
            .all()
        )
        tenant_tables = sorted(set(tables) - NON_TENANT_TABLES)
        assert len(tenant_tables) >= 15  # 0001's two + 0002's thirteen

        for table in tenant_tables:
            column = (
                await conn.execute(
                    text(
                        "SELECT is_nullable FROM information_schema.columns "
                        "WHERE table_schema = 'public' AND table_name = :t "
                        "AND column_name = 'workspace_id'"
                    ),
                    {"t": table},
                )
            ).one_or_none()
            assert column is not None, f"{table}: missing workspace_id"
            if table == "audit_log":
                # 0036: instance-level events (SEC-G1 boot plugin inventory)
                # carry a NULL workspace; a dedicated INSERT policy admits
                # them and the tenant policy keeps them invisible to reads.
                assert column.is_nullable == "YES"
            else:
                assert column.is_nullable == "NO", f"{table}: workspace_id must be NOT NULL"

            rls = (
                await conn.execute(
                    text(
                        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
                        "WHERE relname = :t AND relnamespace = 'public'::regnamespace"
                    ),
                    {"t": table},
                )
            ).one()
            assert rls.relrowsecurity, f"{table}: RLS not enabled"
            assert rls.relforcerowsecurity, f"{table}: RLS not forced"

            policy = (
                await conn.execute(
                    text(
                        "SELECT 1 FROM pg_policies WHERE schemaname = 'public' "
                        "AND tablename = :t AND policyname = 'tenant_isolation'"
                    ),
                    {"t": table},
                )
            ).one_or_none()
            assert policy is not None, f"{table}: tenant_isolation policy missing"


async def test_runs_unique_workspace_idempotency_key(admin_engine: AsyncEngine) -> None:
    async with admin_engine.connect() as conn:
        indexdefs = (
            (
                await conn.execute(
                    text(
                        "SELECT indexdef FROM pg_indexes "
                        "WHERE schemaname = 'public' AND tablename = 'runs'"
                    )
                )
            )
            .scalars()
            .all()
        )
    assert any("UNIQUE" in d and "(workspace_id, idempotency_key)" in d for d in indexdefs), (
        indexdefs
    )


async def test_run_steps_partitioned_by_month(admin_engine: AsyncEngine) -> None:
    async with admin_engine.connect() as conn:
        strategy = (
            await conn.execute(
                text(
                    "SELECT partstrat::text FROM pg_partitioned_table "
                    "WHERE partrelid = 'run_steps'::regclass"
                )
            )
        ).scalar_one()
        assert strategy == "r"  # RANGE

        partitions = (
            (
                await conn.execute(
                    text(
                        "SELECT inhrelid::regclass::text FROM pg_inherits "
                        "WHERE inhparent = 'run_steps'::regclass"
                    )
                )
            )
            .scalars()
            .all()
        )
    assert len(partitions) >= 2  # current + next month pre-created (§10.4)
    assert all(p.startswith("run_steps_") for p in partitions)


async def test_engine_role_run_lifecycle_and_idempotency_conflict(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Engine role writes a flow → run → run_step under RLS; a duplicate
    (workspace_id, idempotency_key) is rejected; the step lands in a partition."""
    ws_id = await _seed_workspace(admin_engine)
    factory = create_session_factory(engine_role_engine)
    flow_id, run_id = str(uuid.uuid4()), str(uuid.uuid4())

    async with workspace_session(factory, ws_id) as session:
        await session.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, 'p1-smoke')"),
            {"id": flow_id, "ws": ws_id},
        )
        await session.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, trigger_type, idempotency_key) "
                "VALUES (:id, :ws, :flow, 'api', 'idem-1')"
            ),
            {"id": run_id, "ws": ws_id, "flow": flow_id},
        )
        await session.execute(
            text(
                "INSERT INTO run_steps (run_id, workspace_id, step_index, node_type, status) "
                "VALUES (:run, :ws, 0, 'set', 'succeeded')"
            ),
            {"run": run_id, "ws": ws_id},
        )

    async with workspace_session(factory, ws_id) as session:
        steps = (
            (
                await session.execute(
                    text("SELECT step_index FROM run_steps WHERE run_id = :run"),
                    {"run": run_id},
                )
            )
            .scalars()
            .all()
        )
        assert steps == [0]

    with pytest.raises(IntegrityError, match="runs_workspace_id_idempotency_key_key"):
        async with workspace_session(factory, ws_id) as session:
            await session.execute(
                text(
                    "INSERT INTO runs (workspace_id, flow_id, trigger_type, idempotency_key) "
                    "VALUES (:ws, :flow, 'api', 'idem-1')"
                ),
                {"ws": ws_id, "flow": flow_id},
            )

    # NULL idempotency keys never conflict (ad-hoc runs).
    async with workspace_session(factory, ws_id) as session:
        for _ in range(2):
            await session.execute(
                text(
                    "INSERT INTO runs (workspace_id, flow_id, trigger_type) "
                    "VALUES (:ws, :flow, 'api')"
                ),
                {"ws": ws_id, "flow": flow_id},
            )


async def test_ownership_map_denies_cross_domain_writes(
    admin_engine: AsyncEngine, app_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """§10.1: neither runtime role may write outside its map — the app role
    cannot re-tenant an engine-owned row, and tamtree_engine cannot write
    server-owned tables. Denied at the GRANT layer, not in application code."""
    ws_id = await _seed_workspace(admin_engine)

    # The app role's flow writes are the ones the API performs — INSERT (0035
    # template install), DELETE and a column-scoped UPDATE (0053 admission).
    # `workspace_id` is in none of them: re-tenanting a row stays owner-only,
    # which is what keeps the column-scoped grant from being a verb-wide one.
    with pytest.raises(ProgrammingError, match="permission denied"):
        async with workspace_session(create_session_factory(app_engine), ws_id) as session:
            await session.execute(
                text("UPDATE flows SET workspace_id = :ws WHERE workspace_id = :ws"),
                {"ws": ws_id},
            )

    with pytest.raises(ProgrammingError, match="permission denied"):
        async with workspace_session(create_session_factory(engine_role_engine), ws_id) as session:
            await session.execute(
                text(
                    "INSERT INTO credentials (workspace_id, name, type, data_enc) "
                    "VALUES (:ws, 'nope', 'apiKey', :enc)"
                ),
                {"ws": ws_id, "enc": b"\x00"},
            )


def test_upgrade_downgrade_round_trip() -> None:
    """Full 0002 round-trip on a dedicated cluster (roles are cluster-wide,
    so the session-scoped container must stay untouched)."""
    with PostgresContainer(
        # pgvector image: migration 0013 creates the `vector` extension (§17.5).
        "pgvector/pgvector:pg16",
        username="test",
        password="test",
        dbname="test",
    ) as container:
        url = _url(container, "test", "test")
        config = Config()
        config.set_main_option("script_location", str(MIGRATIONS_DIR))
        config.set_main_option("sqlalchemy.url", url)

        async def snapshot() -> tuple[set[str], set[str], set[str]]:
            engine = create_engine(url)
            try:
                async with engine.connect() as conn:
                    tables = set(
                        (
                            await conn.execute(
                                text(
                                    "SELECT c.relname FROM pg_class c "
                                    "JOIN pg_namespace n ON n.oid = c.relnamespace "
                                    "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') "
                                    "AND NOT c.relispartition"
                                )
                            )
                        )
                        .scalars()
                        .all()
                    )
                    enums = set(
                        (
                            await conn.execute(
                                text("SELECT typname FROM pg_type WHERE typtype = 'e'")
                            )
                        )
                        .scalars()
                        .all()
                    )
                    roles = set(
                        (
                            await conn.execute(
                                text("SELECT rolname FROM pg_roles WHERE rolname LIKE 'tamtree_%'")
                            )
                        )
                        .scalars()
                        .all()
                    )
                return tables, enums, roles
            finally:
                await engine.dispose()

        command.upgrade(config, "head")
        tables, enums, roles = asyncio.run(snapshot())
        assert {"flows", "runs", "run_steps", "model_pricing"} <= tables
        assert {"flow_kind", "run_status", "step_status"} <= enums
        assert {"tamtree_app", "tamtree_engine", "tamtree_ai"} <= roles

        command.downgrade(config, "0001")
        tables, enums, roles = asyncio.run(snapshot())
        assert not ({"flows", "runs", "run_steps", "model_pricing"} & tables)
        assert not ({"flow_kind", "run_status", "step_status"} & enums)
        assert roles == {"tamtree_app"}
        assert "workspaces" in tables  # 0001 untouched

        command.upgrade(config, "head")
        tables, _, roles = asyncio.run(snapshot())
        assert {"flows", "runs", "run_steps"} <= tables
        assert {"tamtree_engine", "tamtree_ai"} <= roles
