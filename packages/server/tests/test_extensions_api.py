"""G9 — `GET /api/extensions` + the generic probe (§17.8).

One listing, two tiers, tier-labelled. The point of the endpoint is that nothing
here is vendor-specific: the same assertions would hold for a store nobody has
written yet, because what the API returns is the manifest.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from typing import Any, ClassVar

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import (
    AdapterCapabilities,
    CredentialRequirement,
    ExtensionManifest,
    ParamField,
    PluginRefusedError,
    PluginRegistry,
)
from tamtree_sdk.groups import (
    GROUP_CREDENTIAL_PROVIDERS,
    GROUP_EMBEDDING_PROVIDERS,
    GROUP_KNOWLEDGE_SOURCES,
    GROUP_VECTOR_STORES,
)
from tamtree_sdk.ids import uuid7
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.credentials import EnvelopeEncryptionProvider
from tamtree_server.credentials import configure as configure_credentials
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.host_services import ServerHostServices
from tamtree_server.pgvector_adapter import configure as configure_pgvector
from tamtree_server.settings import Settings
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}
ROOT_KEY = b"\x07" * 32
PUBLIC_URL = "http://test.local"

SOURCE_SPEC: dict[str, Any] = {
    "kind": "acme-tickets",
    "display_name": "Acme Tickets",
    "description": "Tickets from the Acme API.",
    "params": [{"name": "project", "label": "Project", "type": "string", "required": True}],
    "credentials": [{"type": "api_key"}],
    "operation": {
        "url": "https://api.acme.example/tickets",
        "auth": {"kind": "bearer", "credential_field": "api_key"},
        "response": {"record_path": "data.items"},
    },
    "records": {"id_key": "id", "embed_keys": ["subject"]},
}


# -- fixture extensions --------------------------------------------------------


class _ProbeableStore:
    """A bring-your-own store with a full manifest and a working probe."""

    name: ClassVar[str] = "acmevector"
    capabilities = AdapterCapabilities(native_hybrid=True, native_keyword=False)
    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="acmevector",
        display_name="AcmeVector",
        description="Acme's hosted vector store.",
        group_label="Bring your own",
        badges=["remote hybrid"],
        params=[ParamField(name="endpoint", label="Endpoint", type="string", required=True)],
        credentials=[CredentialRequirement(type="api_key")],
        supports_probe=True,
    )

    probes: ClassVar[list[dict[str, Any]]] = []

    async def probe(
        self, config: dict[str, Any], *, credential: dict[str, str] | None
    ) -> dict[str, Any]:
        _ProbeableStore.probes.append({"config": config, "credential": credential})
        return {"ok": True, "detail": "connected", "capabilities": {"native_hybrid": True}}

    async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None: ...
    async def upsert(self, workspace_id: str, kb_id: str, chunks: list[Any]) -> None: ...
    async def delete(self, workspace_id: str, kb_id: str, **kwargs: Any) -> None: ...
    async def dense_search(self, *args: Any, **kwargs: Any) -> list[Any]:
        return []

    async def keyword_search(self, *args: Any, **kwargs: Any) -> list[Any]:
        return []

    async def hybrid_search(self, *args: Any, **kwargs: Any) -> list[Any]:
        return []


class _UndeclaredStore(_ProbeableStore):
    """No `ExtensionManifest` — an extension written before G2 existed."""

    name: ClassVar[str] = "legacyvector"
    manifest = None  # type: ignore[assignment]
    capabilities = AdapterCapabilities(native_hybrid=False, native_keyword=False)


class _LocalEmbedder:
    name: ClassVar[str] = "localonnx"
    dim: ClassVar[int] = 384

    async def embed(self, texts: Any) -> list[list[float]]:
        return [[0.0] * self.dim for _ in texts]


@pytest.fixture
def crypto() -> EnvelopeCrypto:
    return EnvelopeCrypto(ROOT_KEY)


@pytest.fixture
def registry(app_engine: AsyncEngine, crypto: EnvelopeCrypto) -> PluginRegistry:
    configure_pgvector(engine=app_engine)
    host = ServerHostServices(settings=Settings(), engine=app_engine)
    reg = PluginRegistry(host=host)
    host.bind(reg)
    reg.discover()
    reg.register(
        GROUP_CREDENTIAL_PROVIDERS,
        "envelope",
        EnvelopeEncryptionProvider(app_engine, crypto),
        plugin="tamtree-server",
    )
    reg.register(GROUP_VECTOR_STORES, "acmevector", _ProbeableStore(), plugin="tamtree-acme")
    reg.register(GROUP_VECTOR_STORES, "legacyvector", _UndeclaredStore(), plugin="tamtree-legacy")
    reg.register(GROUP_EMBEDDING_PROVIDERS, "localonnx", _LocalEmbedder(), plugin="tamtree-acme")
    return reg


async def _disable_plugin(engine: AsyncEngine, workspace_id: str, plugin: str) -> None:
    """The `workspace_plugins` row `PATCH /api/plugins/{name}` writes. Written
    directly because these fixtures register implementations without a discovered
    `tamtree-plugin.toml`, which that route requires."""
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        await conn.execute(
            text(
                "INSERT INTO workspace_plugins (workspace_id, plugin_name, enabled, updated_at)"
                " VALUES (:ws, :plugin, false, now())"
                " ON CONFLICT (workspace_id, plugin_name)"
                " DO UPDATE SET enabled = false, updated_at = now()"
            ),
            {"ws": workspace_id, "plugin": plugin},
        )


@pytest.fixture
def ext_app(
    crypto: EnvelopeCrypto,
    app_engine: AsyncEngine,
    registry: PluginRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> FastAPI:
    monkeypatch.setenv("TAMTREE_PUBLIC_URL", PUBLIC_URL)
    configure_credentials(engine=app_engine, crypto=crypto)
    return create_app(
        V1Deps(db=app_engine, registry=registry, workspace_id=str(uuid.uuid4()), crypto=crypto),
        auth=AuthDeps(db=app_engine, jwt_secret="ext-test-secret-0123456789abcd"),
        cors_origin=PUBLIC_URL,
    )


async def _register(app: FastAPI, http: httpx.AsyncClient, label: str) -> str:
    reg = await http.post(
        "/api/auth/register",
        json={
            "name": f"Ext {label}",
            "email": f"ext-{label}-{uuid.uuid4().hex[:10]}@example.com",
            "password": "long-enough-password",
        },
        headers=CSRF,
    )
    reg.raise_for_status()
    workspace_id = str(reg.json()["workspace_id"])
    app.state.v1.workspace_id = workspace_id
    return workspace_id


@pytest.fixture
async def api(ext_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=ext_app)
    async with httpx.AsyncClient(transport=transport, base_url=PUBLIC_URL) as http:
        await _register(ext_app, http, "owner")
        yield http


async def _install_declarative(
    engine: AsyncEngine, workspace_id: str, spec: dict[str, Any] | None = None
) -> None:
    payload = spec or SOURCE_SPEC
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        await conn.execute(
            text(
                "INSERT INTO declarative_extensions (id, workspace_id, family, name, spec)"
                " VALUES (:id, :ws, :family, :name, CAST(:spec AS jsonb))"
            ),
            {
                "id": str(uuid7()),
                "ws": workspace_id,
                "family": GROUP_KNOWLEDGE_SOURCES,
                "name": payload["kind"],
                "spec": json.dumps(payload),
            },
        )


def _by_name(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["name"]: item for item in payload["items"]}


# -- listing --------------------------------------------------------------------


async def test_lists_code_extensions_with_their_manifest(api: httpx.AsyncClient) -> None:
    items = _by_name((await api.get("/api/extensions?family=vector_stores")).json())
    acme = items["acmevector"]
    assert acme["tier"] == "code"
    assert acme["declared"] is True
    assert acme["plugin"] == "tamtree-acme"
    assert acme["manifest"]["display_name"] == "AcmeVector"
    assert acme["manifest"]["params"][0]["name"] == "endpoint"
    assert acme["manifest"]["credentials"][0]["type"] == "api_key"
    # `capabilities` is the family-specific extra the manifest does not carry.
    assert acme["capabilities"] == {"native_hybrid": True, "native_keyword": False}


async def test_an_undeclared_implementation_gets_a_synthesized_manifest(
    api: httpx.AsyncClient,
) -> None:
    """An extension predating `ExtensionManifest` is still installed and still
    usable; hiding it would make the inventory lie about what the instance has.
    `declared` is what lets an author tell the two apart."""
    items = _by_name((await api.get("/api/extensions?family=vector_stores")).json())
    legacy = items["legacyvector"]
    assert legacy["declared"] is False
    assert legacy["manifest"] == {
        "name": "legacyvector",
        "display_name": "legacyvector",
        "description": "",
        "icon": None,
        "version": 1,
        "tier": "code",
        "group_label": None,
        "badges": [],
        "params": [],
        "credentials": [],
        "supports_probe": False,
        "docs_url": None,
    }


async def test_embedding_providers_report_their_width(api: httpx.AsyncClient) -> None:
    items = _by_name((await api.get("/api/extensions?family=embedding_providers")).json())
    assert items["localonnx"]["capabilities"] == {"dim": 384}


async def test_lists_declarative_extensions_alongside_code_ones(
    api: httpx.AsyncClient, ext_app: FastAPI, app_engine: AsyncEngine
) -> None:
    """The whole point: one list, distinguished only by `tier`."""
    await _install_declarative(app_engine, ext_app.state.v1.workspace_id)
    items = _by_name((await api.get("/api/extensions?family=knowledge_sources")).json())
    assert items["upload"]["tier"] == "code"
    declarative = items["acme-tickets"]
    assert declarative["tier"] == "declarative"
    assert declarative["plugin"] is None
    assert declarative["manifest"]["display_name"] == "Acme Tickets"
    assert declarative["manifest"]["params"][0]["name"] == "project"


async def test_another_workspaces_declarative_extensions_are_not_listed(
    ext_app: FastAPI, app_engine: AsyncEngine
) -> None:
    """Tenant leakage: the declarative half is workspace-scoped rows, so an
    extension installed next door must not be listable — or nameable — here."""
    transport = httpx.ASGITransport(app=ext_app)
    async with httpx.AsyncClient(transport=transport, base_url=PUBLIC_URL) as neighbour:
        other_ws = await _register(ext_app, neighbour, "neighbour")
        await _install_declarative(app_engine, other_ws)

    async with httpx.AsyncClient(transport=transport, base_url=PUBLIC_URL) as mine:
        await _register(ext_app, mine, "mine")
        items = _by_name((await mine.get("/api/extensions?family=knowledge_sources")).json())
    assert "acme-tickets" not in items


async def test_a_disabled_plugins_extensions_do_not_appear(
    api: httpx.AsyncClient, ext_app: FastAPI, app_engine: AsyncEngine
) -> None:
    """Same treatment `GET /v1/node-types` gives a disabled plugin's nodes:
    offering one in a picker that then refuses to save is worse than not
    offering it."""
    before = _by_name((await api.get("/api/extensions?family=vector_stores")).json())
    assert "acmevector" in before

    await _disable_plugin(app_engine, ext_app.state.v1.workspace_id, "tamtree-acme")

    after = _by_name((await api.get("/api/extensions?family=vector_stores")).json())
    assert "acmevector" not in after
    assert "localonnx" not in _by_name(
        (await api.get("/api/extensions?family=embedding_providers")).json()
    )
    # A different plugin's extensions are untouched.
    assert "legacyvector" in after


async def test_an_unknown_family_is_a_404(api: httpx.AsyncClient) -> None:
    response = await api.get("/api/extensions?family=teapots")
    assert response.status_code == 404


async def test_the_reserved_group_is_not_a_family(api: httpx.AsyncClient) -> None:
    """D9: `tamtree.model_providers` is reserved, so it is not addressable here
    either — the inventory must not imply an authoring path that does not exist."""
    assert (await api.get("/api/extensions?family=model_providers")).status_code == 404


async def test_requires_a_workspace(ext_app: FastAPI) -> None:
    transport = httpx.ASGITransport(app=ext_app)
    async with httpx.AsyncClient(transport=transport, base_url=PUBLIC_URL) as anon:
        assert (await anon.get("/api/extensions?family=vector_stores")).status_code == 401


# -- probe ----------------------------------------------------------------------


async def test_probe_runs_the_extensions_own_check(api: httpx.AsyncClient) -> None:
    _ProbeableStore.probes.clear()
    response = await api.post(
        "/api/extensions/vector_stores/acmevector/probe",
        json={"config": {"endpoint": "https://acme.example"}},
        headers=CSRF,
    )
    assert response.status_code == 200, response.text
    assert response.json() == {
        "ok": True,
        "detail": "connected",
        "capabilities": {"native_hybrid": True},
    }
    assert _ProbeableStore.probes == [
        {"config": {"endpoint": "https://acme.example"}, "credential": None}
    ]


async def test_probe_is_404_when_the_extension_does_not_declare_one(
    api: httpx.AsyncClient,
) -> None:
    """A green tick from a connection that was never tested is worse than no
    tick at all, so this is a 404 rather than a silent success."""
    response = await api.post(
        "/api/extensions/vector_stores/pgvector/probe", json={"config": {}}, headers=CSRF
    )
    assert response.status_code == 404


async def test_probe_of_an_unknown_extension_is_404(api: httpx.AsyncClient) -> None:
    response = await api.post(
        "/api/extensions/vector_stores/nosuchstore/probe", json={"config": {}}, headers=CSRF
    )
    assert response.status_code == 404


async def test_probe_with_an_unknown_credential_is_422(api: httpx.AsyncClient) -> None:
    response = await api.post(
        "/api/extensions/vector_stores/acmevector/probe",
        json={"config": {}, "credential_id": str(uuid7())},
        headers=CSRF,
    )
    assert response.status_code == 422


# -- boot-time guard ------------------------------------------------------------


def test_supports_probe_without_a_probe_is_refused_at_boot() -> None:
    """The 404 rule is only enforceable if `supports_probe` cannot lie: a
    manifest advertising a Test-connection button nothing can answer is refused
    where its author can see it."""

    class _Liar(_UndeclaredStore):
        manifest = ExtensionManifest(  # type: ignore[assignment]
            name="liar", display_name="Liar", supports_probe=True
        )
        probe = None  # type: ignore[assignment]

    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="supports_probe"):
        registry.register(GROUP_VECTOR_STORES, "liar", _Liar(), plugin="p")
