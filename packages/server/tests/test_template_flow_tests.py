"""Step Workbench 7.1/7.2 — template packages carry a workflow's own tests.

An `EvalSuite` with `suite_kind: flow_tests` names its Flow in `flow` and its
cases carry a `fixture` (`FlowFixture` v1). The parser refuses a suite that
names no flow in the package or carries a malformed fixture; export writes the
flow's suite with its fixtures; install binds the suite to the installed flow,
outside the name collisions that shared suites take part in, and a promote
that updates the flow replaces its cases.
"""

import base64
import io
import uuid
import zipfile
from collections.abc import AsyncIterator
from typing import Any, cast

import httpx
import pytest
import yaml
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import InMemoryObjectStore
from tamtree_kernel import PluginRegistry, spec_errors
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.template_io import TemplateError, parse_package_zip
from tamtree_server.v1 import V1Deps
from temporalio.client import Client as TemporalClient

CSRF = {"X-Tamtree-Client": "studio"}

FIXTURE: dict[str, Any] = {
    "v": 1,
    "scope": {"kind": "flow"},
    "trigger": {"items": [{"json": {"order_id": "ORD-1"}}]},
}
CHECK: dict[str, Any] = {"type": "step_status", "step": "start", "status": "succeeded"}


class FakeSystemClient:
    async def start_workflow(self, workflow: Any, arg: Any, **_: Any) -> Any:
        return object()


@pytest.fixture
def ws_app(app_engine: AsyncEngine) -> FastAPI:
    from tamtree_server.pgvector_adapter import configure as configure_pgvector

    configure_pgvector(engine=app_engine)
    registry = PluginRegistry()
    registry.discover()
    return create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            object_store=InMemoryObjectStore(),
            temporal_system=cast(TemporalClient, FakeSystemClient()),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="flow-tests-pkg-secret-0123456789abcdef"),
    )


@pytest.fixture
async def api(ws_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=ws_app)
    client = httpx.AsyncClient(transport=transport, base_url="http://test")
    resp = await client.post(
        "/api/auth/register",
        json={
            "name": "Tester",
            "email": f"flow-tests-{uuid.uuid4().hex[:10]}@example.com",
            "password": "correct horse ok",
        },
        headers=CSRF,
    )
    assert resp.status_code == 201, resp.text
    yield client
    await client.aclose()


# -- building blocks -------------------------------------------------------------


def _definition(note: str = "") -> dict[str, Any]:
    node: dict[str, Any] = {
        "id": "start",
        "type": "tamtree.manual_trigger",
        "position": [0.0, 0.0],
        "params": {},
    }
    if note:
        node["note"] = note
    return {
        "api_version": "tamtree.dev/v1",
        "flow_type": "pipeline",
        "nodes": [node],
        "connections": [],
        "nodes_in_order": ["start"],
    }


def _resource(kind: str, name: str, spec: dict[str, Any], display: str | None = None) -> str:
    metadata: dict[str, Any] = {"name": name}
    if display is not None:
        metadata["display_name"] = display
    return yaml.safe_dump(
        {"apiVersion": "tamtree.dev/v1", "kind": kind, "metadata": metadata, "spec": spec}
    )


def _suite(*cases: dict[str, Any], **spec: Any) -> str:
    return _resource(
        "EvalSuite",
        "entry-tests",
        {"suite_kind": "flow_tests", "flow": "entry", "cases": list(cases), **spec},
    )


def _case(name: str, **fields: Any) -> dict[str, Any]:
    return {"name": name, "fixture": FIXTURE, "assertions": [CHECK], **fields}


def _package(suite: str, *, source_flow_id: str | None = None, note: str = "") -> bytes:
    resources = {
        "flows/entry.yaml": _resource("Flow", "entry", _definition(note), "Invoice reminders"),
        "evals/entry-tests.yaml": suite,
    }
    metadata: dict[str, Any] = {"name": "entry", "version": "1.0.0"}
    if source_flow_id is not None:
        metadata["source"] = {
            "instance": "http://local.test",
            "flow_id": source_flow_id,
            "version": 1,
            "content_sha": "0" * 64,
        }
    manifest = yaml.safe_dump(
        {
            "apiVersion": "tamtree.dev/v1",
            "kind": "Template",
            "metadata": metadata,
            "spec": {"requires": {}, "resources": sorted(resources)},
        }
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("template.yaml", manifest)
        for path, content in resources.items():
            archive.writestr(path, content)
    return buffer.getvalue()


async def _import(api: httpx.AsyncClient, package: bytes, mode: str = "install") -> Any:
    resp = await api.post(
        "/api/templates/import",
        json={"data_base64": base64.b64encode(package).decode(), "mode": mode},
        headers=CSRF,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _flow_suite(engine: AsyncEngine, flow_id: str) -> tuple[str, str, list[Any]]:
    async with engine.connect() as conn:
        suite = (
            await conn.execute(
                text("SELECT id, name FROM eval_suites WHERE flow_id = :f AND kind = 'flow_tests'"),
                {"f": flow_id},
            )
        ).one()
        cases = list(
            await conn.execute(
                text("SELECT name, fixture, assertions FROM eval_cases WHERE suite_id = :s"),
                {"s": suite.id},
            )
        )
    return str(suite.id), str(suite.name), cases


# -- 7.1: the package contract (no database) ------------------------------------


def test_a_flow_tests_suite_parses_with_its_flow_and_fixtures() -> None:
    package = parse_package_zip(_package(_suite(_case("happy path"))))
    [suite] = package.by_kind("EvalSuite")
    assert suite.spec["flow"] == "entry"
    assert suite.spec["cases"][0]["fixture"] == FIXTURE


@pytest.mark.parametrize(
    ("spec", "problem"),
    [
        ({"suite_kind": "flow_tests"}, "must name its `flow`"),
        ({"suite_kind": "flow_tests", "flow": "x", "cases": [{"name": "a"}]}, "needs a `fixture`"),
        ({"flow": "x"}, "only a `flow_tests` suite"),
    ],
)
def test_the_kernel_holds_flow_and_fixture_to_the_suite_kind(
    spec: dict[str, Any], problem: str
) -> None:
    assert any(problem in error for error in spec_errors("EvalSuite", spec))


def test_a_suite_naming_a_flow_the_package_lacks_is_refused() -> None:
    with pytest.raises(TemplateError, match="no Flow for"):
        parse_package_zip(_package(_suite(_case("a"), flow="elsewhere")))


def test_a_malformed_fixture_is_refused_naming_the_case() -> None:
    bad = {"v": 1, "scope": {"kind": "step"}}  # a step scope must name its node
    with pytest.raises(TemplateError, match="case 'broken': invalid fixture"):
        parse_package_zip(_package(_suite(_case("broken", fixture=bad))))


def test_a_conversation_suite_still_parses_without_a_flow() -> None:
    suite = _resource("EvalSuite", "chat", {"cases": [{"name": "hi", "input": {"message": "hi"}}]})
    package = parse_package_zip(_package(suite))
    assert package.by_kind("EvalSuite")[0].spec.get("flow") is None


# -- 7.2: install and export -----------------------------------------------------


async def test_install_binds_the_suite_to_the_installed_flow(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    result = await _import(api, _package(_suite(_case("happy path"), _case("no email"))))
    flow_id = result["flows"]["entry"]
    suite_id, name, cases = await _flow_suite(admin_engine, flow_id)
    assert result["eval_suites"]["entry-tests"] == suite_id
    assert name == "Tests · Invoice reminders"
    assert sorted(case.name for case in cases) == ["happy path", "no email"]
    assert all(case.fixture["trigger"]["items"] == FIXTURE["trigger"]["items"] for case in cases)

    # The editor's Test with menu reads them as the flow's own suite.
    resp = await api.get(f"/api/flows/{flow_id}/eval-suites")
    assert resp.status_code == 200, resp.text
    assert resp.json()["own"]["suite"]["id"] == suite_id


async def test_two_installs_give_two_flows_their_own_suites_without_a_collision(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    package = _package(_suite(_case("a")))
    first = await _import(api, package)
    report = await api.post(
        "/api/templates/inspect",
        json={"data_base64": base64.b64encode(package).decode(), "mode": "install"},
        headers=CSRF,
    )
    assert report.status_code == 200, report.text
    assert all(c["kind"] != "eval_suite" for c in report.json()["collisions"]), report.json()
    second = await _import(api, package)
    one, _, _ = await _flow_suite(admin_engine, first["flows"]["entry"])
    two, _, _ = await _flow_suite(admin_engine, second["flows"]["entry"])
    assert one != two


async def test_promoting_again_replaces_the_flows_tests(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    source = str(uuid.uuid4())
    first = await _import(api, _package(_suite(_case("old")), source_flow_id=source), "promote")
    flow_id = first["flows"]["entry"]
    suite_id, _, _ = await _flow_suite(admin_engine, flow_id)

    package = _package(_suite(_case("new"), _case("newer")), source_flow_id=source, note="v2")
    second = await _import(api, package, "promote")
    assert second["flows"]["entry"] == flow_id
    again, _, cases = await _flow_suite(admin_engine, flow_id)
    assert again == suite_id
    assert sorted(case.name for case in cases) == ["new", "newer"]


async def test_export_writes_the_flows_suite_with_its_fixtures(api: httpx.AsyncClient) -> None:
    resp = await api.post(
        "/api/flows",
        json={"name": "Invoice reminders", "definition": _definition()},
        headers=CSRF,
    )
    assert resp.status_code == 201, resp.text
    flow_id = resp.json()["id"]
    resp = await api.post(
        f"/api/flows/{flow_id}/test-cases",
        json={"name": "happy path", "fixture": FIXTURE, "assertions": [CHECK]},
        headers=CSRF,
    )
    assert resp.status_code == 201, resp.text

    # Opt-in, like every suite (D4).
    plain = parse_package_zip((await api.get(f"/api/flows/{flow_id}/export")).content)
    assert plain.by_kind("EvalSuite") == []

    resp = await api.get(f"/api/flows/{flow_id}/export?include_evals=true")
    assert resp.status_code == 200, resp.text
    package = parse_package_zip(resp.content)
    [suite] = package.by_kind("EvalSuite")
    assert suite.spec["suite_kind"] == "flow_tests"
    assert suite.spec["flow"] == package.manifest.metadata.name
    assert suite.spec["gates"] == []
    [case] = suite.spec["cases"]
    assert case["name"] == "happy path"
    assert case["fixture"]["trigger"]["items"] == FIXTURE["trigger"]["items"]
    assert case["assertions"] == [CHECK]
