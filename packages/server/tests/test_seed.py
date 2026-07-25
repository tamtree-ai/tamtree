"""P2.9 acceptance: `tamtree seed --dev` — a second run creates no
duplicates, login with the printed credentials shows the populated WS9
gallery, and the verb exits non-zero under `TAMTREE_ENV=prod` before
touching anything (SEC-A3 boot-refusal pattern)."""

import io
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_evals import parse_assertions
from tamtree_sdk import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.cli import main as cli_main
from tamtree_server.seed import (
    DEV_API_KEY_NAME,
    DEV_EMAIL,
    DEV_PASSWORD,
    SUPPORT_TRIAGE_SUITE,
    default_examples_dir,
    seed_dev,
)
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}


@pytest.fixture(scope="module")
def registry() -> PluginRegistry:
    reg = PluginRegistry()
    reg.discover()
    return reg


async def _dev_rows(engine: AsyncEngine, workspace_id: str) -> tuple[int, int, int, int]:
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        users = (
            await conn.execute(
                text("SELECT count(*) FROM users WHERE email = :email"), {"email": DEV_EMAIL}
            )
        ).scalar_one()
        memberships = (
            await conn.execute(
                text("SELECT count(*) FROM workspace_memberships WHERE workspace_id = :ws"),
                {"ws": workspace_id},
            )
        ).scalar_one()
        flows = (
            await conn.execute(
                text("SELECT count(*) FROM flows WHERE workspace_id = :ws"), {"ws": workspace_id}
            )
        ).scalar_one()
        profiles = (
            await conn.execute(
                text("SELECT count(*) FROM model_profiles WHERE workspace_id = :ws"),
                {"ws": workspace_id},
            )
        ).scalar_one()
    return int(users), int(memberships), int(flows), int(profiles)


async def test_seed_twice_creates_no_duplicates(
    admin_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    # seed runs as the dev-compose DB owner (`tamtree`); admin mirrors that
    corpus = len(list(default_examples_dir().glob("*.flow.json")))
    assert corpus >= 5  # P1.9 golden corpus

    first = await seed_dev(admin_engine, registry, ollama=True, out=io.StringIO())
    second = await seed_dev(admin_engine, registry, ollama=True, out=io.StringIO())

    # The seed installs the corpus plus one extra fixture beyond it: the
    # P10.11/CW6 crew-HiL demo crew (its own flow + scripted model profile).
    total_flows = corpus + 1
    assert second.workspace_id == first.workspace_id
    assert second.user_id == first.user_id
    assert first.flows_created + first.flows_existing == total_flows
    assert second.flows_created == 0
    assert second.flows_existing == total_flows
    assert second.profiles_created == 0
    assert second.profiles_existing == 3  # FakeModel + Ollama + Scripted HiL

    users, memberships, flows, profiles = await _dev_rows(admin_engine, first.workspace_id)
    assert (users, memberships, flows, profiles) == (1, 1, total_flows, 3)


@pytest.fixture
async def api(
    app_engine: AsyncEngine, engine_role_engine: AsyncEngine, registry: PluginRegistry
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(
        V1Deps(db=engine_role_engine, registry=registry, workspace_id=str(uuid.uuid4())),
        auth=AuthDeps(db=app_engine, jwt_secret="seed-test-secret-0123456789abcdef"),
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_printed_credentials_open_the_gallery(
    api: httpx.AsyncClient, admin_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    await seed_dev(admin_engine, registry, out=io.StringIO())

    login = await api.post(
        "/api/auth/login", json={"email": DEV_EMAIL, "password": DEV_PASSWORD}, headers=CSRF
    )
    assert login.status_code == 200, login.text
    assert login.json()["workspace_name"] == "Tamtree Dev"

    gallery = (await api.get("/api/flows")).json()
    names = [flow["name"] for flow in gallery["items"]]
    assert "Set fields with expressions" in names
    assert len(names) >= 5
    # seeded drafts are editable definitions, not empty shells
    seeded = next(f for f in gallery["items"] if f["name"] == "Set fields with expressions")
    assert seeded["definition"]["nodes_in_order"][0] == "start"


async def test_seed_installs_support_triage_suite(
    admin_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    # DP-C/E2: the journey's `tamtree eval run support-triage --flow intake
    # --min-score 1.0` gate needs this suite to exist; seeding it here means
    # `tamtree seed --dev` alone stands the journey up.
    first = await seed_dev(admin_engine, registry, out=io.StringIO())
    second = await seed_dev(admin_engine, registry, out=io.StringIO())

    # Idempotent: seeded exactly once (this module shares one dev workspace, so
    # an earlier test may have created it), then only ever "already present".
    assert first.suites_created + first.suites_existing == 1
    assert (second.suites_created, second.suites_existing) == (0, 1)

    async with admin_engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"),
            {"ws": first.workspace_id},
        )
        suite = (
            await conn.execute(
                text("SELECT id FROM eval_suites WHERE workspace_id = :ws AND name = :name"),
                {"ws": first.workspace_id, "name": SUPPORT_TRIAGE_SUITE},
            )
        ).one()
        cases = (
            await conn.execute(
                text(
                    "SELECT name, input, assertions FROM eval_cases"
                    " WHERE suite_id = :suite ORDER BY name"
                ),
                {"suite": suite.id},
            )
        ).all()

    # A rerun adds no duplicate cases, and every case is catalog-valid and
    # asserts the deterministic `sentiment` label the pure-Python node emits —
    # the property that lets the suite score 1.0 with no model wired.
    assert len(cases) == 3
    for case in cases:
        assertions = case.assertions
        parse_assertions(assertions)  # raises if a seeded case drifts from the WS4 catalog
        assert case.input.get("body")
        assert len(assertions) == 1
        only = assertions[0]
        assert only["type"] == "equals"
        assert only["path"] == "sentiment"
        assert only["value"] in {"positive", "neutral", "negative"}


async def test_seeded_key_carries_the_scopes_the_journey_needs(
    admin_engine: AsyncEngine, registry: PluginRegistry
) -> None:
    # DP-C/E2: the first thing a developer does with the seeded key is
    # `tamtree push`, and `POST /v1/sync/import` is gated on `admin` — so a
    # non-admin seeded key would 403 the journey at step 6 (USER-GUIDE §3.1).
    summary = await seed_dev(admin_engine, registry, out=io.StringIO())

    async with admin_engine.begin() as conn:
        scopes = (
            await conn.execute(
                text(
                    "SELECT scopes FROM api_keys WHERE workspace_id = :ws"
                    " AND name = :name AND revoked_at IS NULL"
                ),
                {"ws": summary.workspace_id, "name": DEV_API_KEY_NAME},
            )
        ).scalar_one()

    assert set(scopes) == {"admin", "run:flow", "read:runs", "write:flows"}


def test_seed_refuses_prod(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_ENV", "prod")
    assert cli_main(["seed", "--dev"]) != 0


def test_examples_dir_honors_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # P10.6: the production image sets TAMTREE_EXAMPLES_DIR because a
    # --no-editable install can't resolve examples/ relative to the package.
    monkeypatch.setenv("TAMTREE_EXAMPLES_DIR", str(tmp_path))
    assert default_examples_dir() == tmp_path


def test_examples_dir_falls_back_to_source(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAMTREE_EXAMPLES_DIR", raising=False)
    resolved = default_examples_dir()
    assert resolved.name == "examples"
    assert (resolved / "kernel-smoke.flow.json").exists()
