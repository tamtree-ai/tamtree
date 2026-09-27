"""OB2-T11: workspace observability connectors — schema, presets, CRUD.

The feature moves the egress "yes" from the operator to a workspace admin
(OB2-D6), so most of what is pinned here is a *refusal*: no operator flag ⇒ the
surface does not exist; no entitlement ⇒ 402; a tenant-supplied endpoint aimed
at the metadata service ⇒ 422; another workspace's connectors ⇒ invisible; and
no response, ever, carries the credential or the full URL.

Per-role authorization (admin-only) is covered generically by the authz-matrix
suite via this router's `STUDIO_AUTHZ_MATRIX` entries.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_kernel import PluginRegistry
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.observability_presets import PRESETS, build_headers, resolve_endpoint, trace_url
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}
ROOT_KEY = b"\x07" * 32

#: TEST-NET-2. An IP literal so nothing here needs DNS, and `is_private` is
#: True for it — which is why the happy-path tests leave the egress block off
#: (the dev default) and the blocking test turns it on explicitly.
TEST_HOST = "https://198.51.100.7:4318"
#: The cloud metadata service — the SSRF target this validation exists for.
METADATA = "https://169.254.169.254"
#: A self-hosted Langfuse, as an IP literal for the same no-DNS reason. Its
#: deep links must point back at *it*, not at the vendor's cloud.
LANGFUSE_HOST = "https://198.51.100.9/api/public/otel"


@pytest.fixture(scope="module")
def registry() -> PluginRegistry:
    reg = PluginRegistry()
    reg.discover()
    return reg


@pytest.fixture(autouse=True)
def _workspace_export_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """The operator's half of OB2-D6, on for every test except the one that
    pins what happens when it is off."""
    monkeypatch.setenv("TAMTREE_WORKSPACE_EXPORT", "1")


@pytest.fixture
def app(app_engine: AsyncEngine, registry: PluginRegistry) -> FastAPI:
    return create_app(
        V1Deps(
            db=app_engine,
            registry=registry,
            workspace_id=str(uuid.uuid4()),
            crypto=EnvelopeCrypto(ROOT_KEY),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="connectors-test-secret-0123456789"),
    )


@pytest.fixture
async def api(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        register = await client.post(
            "/api/auth/register",
            json={
                "name": "Connector Admin",
                "email": f"conn-{uuid.uuid4().hex[:10]}@example.com",
                "password": "correct horse ok",
            },
            headers=CSRF,
        )
        assert register.status_code == 201, register.text
        yield client


async def _workspace_id(api: httpx.AsyncClient) -> str:
    """The registered session's workspace. Tests that read the database
    directly need it: `audit_log` and `credentials` are workspace-scoped, and
    the client only ever names the workspace through its cookie."""
    resp = await api.get("/api/auth/me", headers=CSRF)
    assert resp.status_code == 200, resp.text
    return str(resp.json()["workspace_id"])


async def _seed_run(admin_engine: AsyncEngine, workspace_id: str) -> str:
    """One run to hang a trace link off. Written directly: what is under test is
    the link, not how the run got there."""
    run_id, flow_id = str(uuid.uuid4()), str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, 'Linked')"),
            {"id": flow_id, "ws": workspace_id},
        )
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status, trigger_type)"
                " VALUES (:id, :ws, :flow, 1, 'succeeded', 'api')"
            ),
            {"id": run_id, "ws": workspace_id, "flow": flow_id},
        )
    return run_id


async def _create(api: httpx.AsyncClient, **body: Any) -> httpx.Response:
    payload: dict[str, Any] = {
        "name": "Vendor",
        "preset": "generic-otlp",
        "endpoint": TEST_HOST,
    }
    payload.update(body)
    return await api.post("/api/observability/connectors", json=payload, headers=CSRF)


async def _list(api: httpx.AsyncClient) -> list[dict[str, Any]]:
    resp = await api.get("/api/observability/connectors", headers=CSRF)
    assert resp.status_code == 200, resp.text
    return list(resp.json())


# --- the operator gate (OB2-D6) ----------------------------------------------


async def test_without_the_operator_flag_the_surface_does_not_exist(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D7 preserved: an install that never opted in should not even advertise
    workspace export, so this is 404 rather than 403."""
    monkeypatch.delenv("TAMTREE_WORKSPACE_EXPORT", raising=False)
    assert (await api.get("/api/observability/connectors", headers=CSRF)).status_code == 404
    assert (await _create(api)).status_code == 404
    assert (await api.get("/api/observability/presets", headers=CSRF)).status_code == 404


async def test_entitlement_denial_is_402(app_engine: AsyncEngine) -> None:
    """A hosted control plane may withhold workspace export per plan. Its own
    registry, not the shared one: a hook registration cannot be undone, so
    swapping the gate on the module fixture would leak into every later test."""

    class DenyGate:
        async def check(self, workspace_id: str, feature: str) -> bool:
            return feature != "workspace_observability_export"

    denying = PluginRegistry()
    denying.discover()
    denying.register_hook("entitlement_gate", DenyGate())
    app = create_app(
        V1Deps(
            db=app_engine,
            registry=denying,
            workspace_id=str(uuid.uuid4()),
            crypto=EnvelopeCrypto(ROOT_KEY),
        ),
        auth=AuthDeps(db=app_engine, jwt_secret="connectors-deny-secret-0123456789"),
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        register = await client.post(
            "/api/auth/register",
            json={
                "name": "Denied Admin",
                "email": f"deny-{uuid.uuid4().hex[:10]}@example.com",
                "password": "correct horse ok",
            },
            headers=CSRF,
        )
        assert register.status_code == 201, register.text
        resp = await client.get("/api/observability/connectors", headers=CSRF)
    assert resp.status_code == 402, resp.text
    assert resp.json()["error"]["code"] == "entitlement_denied"


# --- CRUD round-trip ----------------------------------------------------------


async def test_create_list_update_delete(api: httpx.AsyncClient) -> None:
    created = await _create(api, name="Our collector")
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == "Our collector"
    assert body["enabled"] is True
    assert body["export_content"] is False  # OB2-D7: content is a separate yes

    rows = await _list(api)
    assert [row["id"] for row in rows] == [body["id"]]

    patched = await api.patch(
        f"/api/observability/connectors/{body['id']}",
        json={"enabled": False},
        headers=CSRF,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["enabled"] is False
    # A partial patch leaves everything it did not name alone.
    assert patched.json()["name"] == "Our collector"

    deleted = await api.delete(f"/api/observability/connectors/{body['id']}", headers=CSRF)
    assert deleted.status_code == 204, deleted.text
    assert await _list(api) == []


async def test_response_never_carries_the_url_or_the_credential(api: httpx.AsyncClient) -> None:
    """The endpoint routinely embeds a token in its path or userinfo, and the
    credential is the whole point of the store. Neither may reach a UI."""
    created = await _create(api, endpoint=f"{TEST_HOST}/secret-token-path")
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["endpoint_host"] == "198.51.100.7:4318"
    assert "endpoint" not in body
    assert "secret-token-path" not in created.text
    assert body["credential_id"] is None


async def test_duplicate_names_are_refused(api: httpx.AsyncClient) -> None:
    assert (await _create(api, name="Dupe")).status_code == 201
    clash = await _create(api, name="Dupe")
    assert clash.status_code == 409, clash.text
    assert "already exists" in clash.json()["error"]["message"]


# --- endpoint validation (SEC-C1) ---------------------------------------------


async def test_metadata_service_is_refused(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The reason this validation exists. `block_private` is the dev default
    (off) in tests, so the operator's prod posture is set explicitly here —
    which is exactly the configuration a hosted install runs."""
    monkeypatch.setenv("TAMTREE_EGRESS_BLOCK_PRIVATE", "1")
    resp = await _create(api, endpoint=METADATA)
    assert resp.status_code == 422, resp.text
    assert "egress policy" in resp.json()["error"]["message"]


async def test_private_ranges_are_refused(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAMTREE_EGRESS_BLOCK_PRIVATE", "1")
    for endpoint in ("https://10.0.0.5:4318", "https://127.0.0.1:4318", "https://192.168.1.20"):
        resp = await _create(api, name=f"n-{uuid.uuid4().hex[:6]}", endpoint=endpoint)
        assert resp.status_code == 422, f"{endpoint}: {resp.text}"


async def test_non_https_is_refused_in_prod(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAMTREE_ENV", "prod")
    resp = await _create(api, endpoint="http://198.51.100.7:4318")
    assert resp.status_code == 422, resp.text
    assert "https" in resp.json()["error"]["message"]


async def test_a_non_url_is_refused(api: httpx.AsyncClient) -> None:
    for endpoint in ("not-a-url", "ftp://198.51.100.7", "file:///etc/passwd"):
        resp = await _create(api, name=f"n-{uuid.uuid4().hex[:6]}", endpoint=endpoint)
        assert resp.status_code == 422, f"{endpoint}: {resp.text}"


# --- presets ------------------------------------------------------------------


async def test_unknown_preset_is_refused(api: httpx.AsyncClient) -> None:
    resp = await _create(api, preset="not-a-vendor")
    assert resp.status_code == 422, resp.text
    assert "unknown preset" in resp.json()["error"]["message"]


async def test_a_required_option_is_enforced(api: httpx.AsyncClient) -> None:
    """LangSmith files traces under a project; without one the export would
    succeed and land nowhere the admin is looking."""
    resp = await _create(api, preset="langsmith", name="LS", endpoint=TEST_HOST, options={})
    assert resp.status_code == 422, resp.text
    assert "Project" in resp.json()["error"]["message"]

    ok = await _create(
        api, preset="langsmith", name="LS", endpoint=TEST_HOST, options={"project": "prod"}
    )
    assert ok.status_code == 201, ok.text
    assert ok.json()["options"] == {"project": "prod"}


async def test_unknown_options_are_dropped_not_stored(api: httpx.AsyncClient) -> None:
    """`options` becomes request headers, so it is not a bag for arbitrary
    tenant-supplied content."""
    resp = await _create(
        api,
        preset="langsmith",
        endpoint=TEST_HOST,
        options={"project": "prod", "smuggled": "x"},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["options"] == {"project": "prod"}


async def test_a_newline_in_an_option_is_refused(api: httpx.AsyncClient) -> None:
    """Header injection: the option is rendered into a request header."""
    resp = await _create(
        api,
        preset="langsmith",
        endpoint=TEST_HOST,
        options={"project": "prod\r\nX-Evil: 1"},
    )
    assert resp.status_code == 422, resp.text


async def test_presets_are_listed_for_the_form(api: httpx.AsyncClient) -> None:
    resp = await api.get("/api/observability/presets", headers=CSRF)
    assert resp.status_code == 200, resp.text
    presets = {row["preset"]: row for row in resp.json()}
    assert {"generic-otlp", "langfuse", "langsmith", "datadog", "honeycomb"} <= set(presets)
    # The form is described by the server — the UI ships no vendor knowledge.
    assert presets["langsmith"]["options"][0]["name"] == "project"
    assert presets["langsmith"]["options"][0]["required"] is True
    assert presets["langfuse"]["credential_type"] == "basic_auth"


# --- credential binding -------------------------------------------------------


async def _make_credential(
    admin_engine: AsyncEngine, workspace_id: str, credential_type: str
) -> str:
    """A credentials row of a given type. Written directly rather than through
    `/api/credentials`, because what is under test is the *type check* on the
    binding — the envelope-encrypted payload plays no part in it."""
    credential_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO credentials (id, workspace_id, name, type, data_enc)"
                " VALUES (:id, :ws, :name, :type, :blob)"
            ),
            {
                "id": credential_id,
                "ws": workspace_id,
                "name": f"cred-{uuid.uuid4().hex[:6]}",
                "type": credential_type,
                "blob": b"\x01sealed",
            },
        )
    return credential_id


async def test_a_credential_of_the_wrong_type_is_refused(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    """Langfuse needs a key *pair*; binding a single-token credential would
    fail at export time, which is a bad place to learn about it."""
    credential_id = await _make_credential(admin_engine, await _workspace_id(api), "api_key")
    resp = await _create(api, preset="langfuse", endpoint=TEST_HOST, credential_id=credential_id)
    assert resp.status_code == 422, resp.text
    assert "basic_auth" in resp.json()["error"]["message"]


async def test_a_credential_from_another_workspace_is_refused(api: httpx.AsyncClient) -> None:
    resp = await _create(api, credential_id=str(uuid.uuid4()))
    assert resp.status_code == 422, resp.text
    assert "credential not found" in resp.json()["error"]["message"]


# --- audit --------------------------------------------------------------------


async def test_every_mutation_is_audited(api: httpx.AsyncClient, admin_engine: AsyncEngine) -> None:
    created = await _create(api, name="Audited")
    connector_id = created.json()["id"]
    await api.patch(
        f"/api/observability/connectors/{connector_id}",
        json={"export_content": True},
        headers=CSRF,
    )
    await api.delete(f"/api/observability/connectors/{connector_id}", headers=CSRF)

    async with admin_engine.begin() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT action, metadata FROM audit_log"
                    " WHERE target_id = :id ORDER BY created_at"
                ),
                {"id": connector_id},
            )
        ).fetchall()
    assert [row.action for row in rows] == [
        "observability.connector.created",
        "observability.connector.updated",
        "observability.connector.deleted",
    ]
    # The audit row records the host, never the URL or the credential.
    assert rows[0].metadata["endpoint_host"] == "198.51.100.7:4318"
    assert "credential" not in str(rows[0].metadata)


# --- RLS ----------------------------------------------------------------------


async def test_connectors_are_invisible_across_workspaces(
    app_engine: AsyncEngine, admin_engine: AsyncEngine, api: httpx.AsyncClient
) -> None:
    """The table is workspace-scoped with FORCE RLS; a second workspace's row
    must not appear in this workspace's listing."""
    created = await _create(api, name="Mine")
    assert created.status_code == 201, created.text

    other_workspace = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, 'other', :slug)"),
            {"id": other_workspace, "slug": f"other-{other_workspace[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO observability_connectors"
                " (workspace_id, name, preset, endpoint)"
                " VALUES (:ws, 'Theirs', 'generic-otlp', 'https://elsewhere.example:4318/v1/traces')"
            ),
            {"ws": other_workspace},
        )

    names = {row["name"] for row in await _list(api)}
    assert names == {"Mine"}

    # And the RLS policy itself, read as the app role with the other tenant set.
    async with app_engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": other_workspace}
        )
        visible = (
            (await conn.execute(text("SELECT name FROM observability_connectors"))).scalars().all()
        )
    assert list(visible) == ["Theirs"]


# --- preset data (pure) -------------------------------------------------------


def test_endpoint_resolution_appends_the_signal_path() -> None:
    """Same rule as the operator's exporter: a *base* endpoint gains
    `/v1/traces`, one that already names a path is left verbatim."""
    langfuse = PRESETS["langfuse"]
    assert resolve_endpoint(langfuse, "https://cloud.langfuse.com/api/public/otel") == (
        "https://cloud.langfuse.com/api/public/otel/v1/traces"
    )
    assert resolve_endpoint(langfuse, "") == (
        "https://cloud.langfuse.com/api/public/otel/v1/traces"
    )
    generic = PRESETS["generic-otlp"]
    assert resolve_endpoint(generic, "https://collector:4318/v1/traces") == (
        "https://collector:4318/v1/traces"
    )
    assert resolve_endpoint(generic, "") == ""


def test_langfuse_headers_are_basic_over_the_key_pair() -> None:
    headers = build_headers(PRESETS["langfuse"], {"username": "pk-lf-1", "password": "sk-lf-2"}, {})
    # base64("pk-lf-1:sk-lf-2")
    assert headers == {"Authorization": "Basic cGstbGYtMTpzay1sZi0y"}


def test_langsmith_headers_carry_the_key_and_the_project() -> None:
    headers = build_headers(PRESETS["langsmith"], {"api_key": "ls-key"}, {"project": "prod"})
    assert headers == {"x-api-key": "ls-key", "Langsmith-Project": "prod"}


def test_a_generic_collector_can_name_its_own_header() -> None:
    """The `api_key` credential type already carries a header name, which is
    what lets `generic-otlp` reach a collector no preset has met."""
    headers = build_headers(
        PRESETS["generic-otlp"], {"api_key": "t", "header_name": "X-Api-Key"}, {}
    )
    assert headers == {"X-Api-Key": "t"}


def test_no_credential_means_no_auth_header() -> None:
    """A collector on a trusted network is a real case — and must not send an
    empty `Authorization` header."""
    assert build_headers(PRESETS["generic-otlp"], {}, {}) == {}
    assert build_headers(PRESETS["langfuse"], {}, {}) == {}


def test_trace_url_needs_its_option_before_it_links() -> None:
    """OB2-T14: a Langfuse trace page is project-scoped and the project id is
    not derivable from the keys, so no link until the admin supplies it."""
    langfuse = PRESETS["langfuse"]
    endpoint = "https://cloud.langfuse.com/api/public/otel/v1/traces"
    assert trace_url(langfuse, endpoint=endpoint, options={}, trace_id="abc") == ""
    assert (
        trace_url(langfuse, endpoint=endpoint, options={"project_id": "p1"}, trace_id="abc")
        == "https://cloud.langfuse.com/project/p1/traces/abc"
    )
    # A preset with no template never links.
    assert trace_url(PRESETS["datadog"], endpoint=endpoint, options={}, trace_id="abc") == ""


# --- OB2-T14: deep links ------------------------------------------------------


def test_the_exposed_trace_id_is_the_one_the_span_carries() -> None:
    """The whole deep link rests on this: the id in the API must be the id the
    exporter minted, or the link opens a page that does not exist. One
    implementation, checked against the other."""
    from tamtree_server.telemetry import _run_trace_ids, run_trace_id_hex

    run_id = "01980000-0000-7000-8000-0000000000ab"
    assert run_trace_id_hex(run_id) == f"{_run_trace_ids(run_id)[0]:032x}"
    assert len(run_trace_id_hex(run_id)) == 32


async def test_trace_links_are_empty_without_an_addressable_connector(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    """A generic OTLP collector has no trace page to link to, so no link is
    offered — an empty list, not a broken URL."""
    assert (await _create(api, name="Plain")).status_code == 201
    run_id = await _seed_run(admin_engine, await _workspace_id(api))

    resp = await api.get(f"/api/observability/runs/{run_id}/trace-links", headers=CSRF)
    assert resp.status_code == 200, resp.text
    assert resp.json() == []


async def test_a_langfuse_connector_links_to_the_trace(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    created = await _create(
        api,
        name="LF",
        preset="langfuse",
        endpoint=LANGFUSE_HOST,
        options={"project_id": "proj-9"},
    )
    assert created.status_code == 201, created.text
    workspace_id = await _workspace_id(api)
    run_id = await _seed_run(admin_engine, workspace_id)

    resp = await api.get(f"/api/observability/runs/{run_id}/trace-links", headers=CSRF)
    assert resp.status_code == 200, resp.text
    links = resp.json()
    assert len(links) == 1
    # Its own host, not the vendor's cloud — a self-hosted Langfuse links to
    # itself — and the trace id the exporter will actually send.
    from tamtree_server.telemetry import run_trace_id_hex

    assert links[0]["url"] == (
        f"https://198.51.100.9/project/proj-9/traces/{run_trace_id_hex(run_id)}"
    )


async def test_no_link_until_the_project_is_known(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    """Langfuse trace pages are project-scoped and the id is not derivable from
    the keys. No link beats a 404 at the vendor."""
    assert (
        await _create(api, name="LF", preset="langfuse", endpoint=LANGFUSE_HOST)
    ).status_code == 201
    run_id = await _seed_run(admin_engine, await _workspace_id(api))

    resp = await api.get(f"/api/observability/runs/{run_id}/trace-links", headers=CSRF)
    assert resp.json() == []


async def test_a_disabled_connector_offers_no_link(
    api: httpx.AsyncClient, admin_engine: AsyncEngine
) -> None:
    created = await _create(
        api,
        name="LF",
        preset="langfuse",
        endpoint=LANGFUSE_HOST,
        options={"project_id": "proj-9"},
        enabled=False,
    )
    assert created.status_code == 201, created.text
    run_id = await _seed_run(admin_engine, await _workspace_id(api))

    resp = await api.get(f"/api/observability/runs/{run_id}/trace-links", headers=CSRF)
    assert resp.json() == []


async def test_another_workspaces_run_has_no_links(api: httpx.AsyncClient) -> None:
    """The trace id is a pure function of the run id, so this route must refuse
    a run it cannot see rather than compute an answer for it."""
    resp = await api.get(f"/api/observability/runs/{uuid.uuid4()}/trace-links", headers=CSRF)
    assert resp.status_code == 404, resp.text
