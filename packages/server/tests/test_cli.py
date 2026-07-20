from pathlib import Path

import pytest
import tamtree_server
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from tamtree_server.cli import _all_services, _Service, _Supervisor, main
from tamtree_server.db import create_engine


def test_db_upgrade_is_idempotent(migrated_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_DATABASE_URL", migrated_db)
    assert main(["db", "upgrade"]) == 0


async def test_db_upgrade_stamped_head(migrated_db: str) -> None:
    engine = create_engine(migrated_db)
    async with engine.connect() as conn:
        version = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
    await engine.dispose()

    config = Config()
    config.set_main_option(
        "script_location", str(Path(tamtree_server.__file__).parent / "migrations")
    )
    assert version == ScriptDirectory.from_config(config).get_current_head()


def test_db_upgrade_repairs_pre_renumber_assets_stamp(
    migrated_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pre-renumber DBs stamped old `0042_assets` as '0042' must self-heal.

    After assets was renumbered to 0044/0045, that stamp collides with main's
    real 0042 (trigger_state UPDATE). Simulate the fingerprint — assets table
    present, last_workspace_id absent, version_num='0042' — and assert
    `tamtree db upgrade` rewinds and reaches head.
    """
    import asyncio

    async def _simulate_collision() -> None:
        engine = create_engine(migrated_db)
        try:
            async with engine.begin() as conn:
                await conn.execute(text("REVOKE UPDATE ON trigger_state FROM tamtree_app"))
                await conn.execute(text("ALTER TABLE users DROP COLUMN last_workspace_id"))
                await conn.execute(
                    text("REVOKE UPDATE (metadata, updated_at) ON assets FROM tamtree_engine")
                )
                await conn.execute(text("UPDATE alembic_version SET version_num = '0042'"))
        finally:
            await engine.dispose()

    asyncio.run(_simulate_collision())
    monkeypatch.setenv("TAMTREE_DATABASE_URL", migrated_db)
    assert main(["db", "upgrade"]) == 0

    async def _assert_healed() -> None:
        engine = create_engine(migrated_db)
        try:
            async with engine.connect() as conn:
                version = (
                    await conn.execute(text("SELECT version_num FROM alembic_version"))
                ).scalar_one()
                has_last_ws = (
                    await conn.execute(
                        text(
                            "SELECT 1 FROM information_schema.columns "
                            "WHERE table_name = 'users' "
                            "AND column_name = 'last_workspace_id'"
                        )
                    )
                ).scalar()
                app_update = (
                    await conn.execute(
                        text(
                            "SELECT 1 FROM information_schema.role_table_grants "
                            "WHERE table_name = 'trigger_state' "
                            "AND grantee = 'tamtree_app' "
                            "AND privilege_type = 'UPDATE'"
                        )
                    )
                ).scalar()
                engine_meta_update = (
                    await conn.execute(
                        text(
                            "SELECT 1 FROM information_schema.column_privileges "
                            "WHERE table_name = 'assets' "
                            "AND grantee = 'tamtree_engine' "
                            "AND column_name = 'metadata' "
                            "AND privilege_type = 'UPDATE'"
                        )
                    )
                ).scalar()
            config = Config()
            config.set_main_option(
                "script_location",
                str(Path(tamtree_server.__file__).parent / "migrations"),
            )
            assert version == ScriptDirectory.from_config(config).get_current_head()
            assert has_last_ws == 1
            assert app_update == 1
            assert engine_meta_update == 1
        finally:
            await engine.dispose()

    asyncio.run(_assert_healed())


def test_worker_rejects_unknown_queue() -> None:
    with pytest.raises(SystemExit, match="unknown task queue 'tq-bogus'"):
        main(["worker", "--queues", "tq-bogus"])


def test_worker_default_queues_include_tq_crew(monkeypatch: pytest.MonkeyPatch) -> None:
    """P4.11 browser-verify finding: `tamtree worker` with no `--queues` must
    still poll `tq-crew`, or every `CrewWorkflow` run (chat, crew-as-node)
    sits `queued` forever — no worker ever picks it up."""
    captured: dict[str, object] = {}
    monkeypatch.setattr(
        "tamtree_server.cli._run_worker",
        lambda queues, namespace: captured.update(queues=queues, namespace=namespace),
    )
    assert main(["worker"]) == 0
    assert captured["queues"] == ["tq-default", "tq-crew", "tq-heavy", "tq-io"]


def test_all_services_maps_the_six_d14_services() -> None:
    """`tamtree all` runs api + webhook + a runs-namespace worker (covering
    orchestrator/engine/ai) + a tamtree-system batch worker (§4/§18.2)."""
    services = _all_services()
    labels = [s.label for s in services]
    assert labels == ["api", "webhook", "worker-runs", "worker-system"]
    runs = next(s for s in services if s.label == "worker-runs")
    assert runs.args == ["worker", "--queues", "tq-default,tq-crew,tq-heavy,tq-io"]
    system = next(s for s in services if s.label == "worker-system")
    # the system worker must poll tq-heavy/tq-default so KB ingest, eval fan-out,
    # scans, and the online-eval schedule get a poller in tamtree-system.
    assert system.args == [
        "worker",
        "--queues",
        "tq-default,tq-crew,tq-heavy,tq-io",
        "--namespace",
        "tamtree-system",
    ]


class _FakeProc:
    """Duck-typed `_Proc`: `exit_code=None` stays alive; otherwise `poll` reports
    a crash immediately."""

    def __init__(self, exit_code: int | None) -> None:
        self._exit_code = exit_code
        self.terminated = False
        self.killed = False

    def poll(self) -> int | None:
        return self._exit_code

    def terminate(self) -> None:
        self.terminated = True

    def kill(self) -> None:
        self.killed = True

    def wait(self, timeout: float | None = None) -> int:
        return self._exit_code or 0


def test_supervisor_exits_nonzero_when_a_child_flaps() -> None:
    """A child that crashes on every spawn exceeds the restart budget inside the
    flap window, so the supervisor tears down and exits non-zero (§18.2)."""
    clock = [0.0]
    calls = [0]

    def monotonic() -> float:
        return clock[0]

    def sleep(seconds: float) -> None:
        calls[0] += 1
        if calls[0] > 1000:  # the loop must terminate via the flap path, not hang
            raise AssertionError("supervisor did not detect the flap")
        clock[0] += seconds

    spawned: list[_FakeProc] = []

    def spawn(_service: _Service) -> _FakeProc:
        proc = _FakeProc(exit_code=1)
        spawned.append(proc)
        return proc

    supervisor = _Supervisor(
        [_Service("crasher", ["worker"])],
        spawn=spawn,
        monotonic=monotonic,
        sleep=sleep,
        install_signals=False,
        max_restarts=3,
        backoff_cap=2.0,
        poll_interval=1.0,
    )
    assert supervisor.run() == 1
    # first spawn + >max_restarts respawns before the flap trips
    assert len(spawned) >= 4


def test_supervisor_stop_signal_tears_down_children() -> None:
    """A stop request drains the loop and terminates every live child, exit 0."""
    procs: list[_FakeProc] = []

    def spawn(_service: _Service) -> _FakeProc:
        proc = _FakeProc(exit_code=None)  # healthy, never exits on its own
        procs.append(proc)
        return proc

    supervisor = _Supervisor(
        [_Service("api", ["api"]), _Service("worker", ["worker"])],
        spawn=spawn,
        install_signals=False,
        poll_interval=0.0,
    )

    def sleep(_seconds: float) -> None:
        supervisor._request_stop()

    supervisor._sleep = sleep
    assert supervisor.run() == 0
    assert len(procs) == 2
    assert all(proc.terminated for proc in procs)


def test_all_dispatches_to_the_supervisor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("tamtree_server.cli._run_all", lambda: 7)
    assert main(["all"]) == 7
