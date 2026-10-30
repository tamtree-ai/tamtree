"""G11 — the extracted Qdrant adapter is discovered like any other plugin.

These are the two halves of the extraction that the shared conformance suite
cannot see, because it constructs the adapter directly:

1. **A default install has pgvector and nothing else.** That is BC-B, and it is
   what keeps the D10 microkernel claim literally true rather than aspirational
   — so it is asserted against the real discovery path, not reasoned about.
2. **An extra-installed plugin is discovered and reaches the inventory with its
   declared manifest.** Nothing in `packages/server` imports it (Rule 7 forbids
   that); it arrives entirely through the entry point.

`tamtree-vectorstore-qdrant` is a dev dependency of the monorepo root, so it *is*
installed in this venv — which is what makes case 2 testable here. Case 1 holds
anyway, because the adapter registers only when `TAMTREE_QDRANT_URL` is set.
"""

from __future__ import annotations

import importlib.metadata
from typing import Any

import pytest
from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk.extension_manifest import extension_manifest_of
from tamtree_plugin_sdk.groups import GROUP_VECTOR_STORES
from tamtree_server.host_services import ServerHostServices
from tamtree_server.pgvector_adapter import configure as configure_pgvector
from tamtree_server.settings import Settings
from tamtree_server.vectorstores import UnknownVectorStoreError, resolve_adapter


def _settings(qdrant_url: str) -> Settings:
    """`Settings` reads its fields by validation alias, which mypy cannot see."""
    return Settings(TAMTREE_QDRANT_URL=qdrant_url)  # type: ignore[call-arg]


def _discovered(settings: Settings) -> PluginRegistry:
    """A registry built the way boot builds one, over the real entry points.

    A stand-in engine is enough: nothing here executes SQL, and both adapters
    only need *something* non-None to decide they are configured.
    """
    engine: Any = object()
    configure_pgvector(engine=engine)
    host = ServerHostServices(settings=settings, engine=engine)
    registry = PluginRegistry(host=host)
    registry.discover()
    return registry


#: Installed in this venv as a dev dependency, and registered unconditionally by
#: design — a template configured per connection, not per process (D-K12) — so
#: it is present here whatever the settings say. A default install has none.
_PER_CONNECTION = {"opensearch"}


def test_a_default_install_registers_pgvector_and_nothing_else() -> None:
    """No `TAMTREE_QDRANT_URL` ⇒ no Qdrant, even though the package is present."""
    registry = _discovered(_settings(""))
    assert set(registry.vector_stores()) - _PER_CONNECTION == {"pgvector"}


def test_the_extra_is_discovered_when_configured() -> None:
    """Through the entry point only — `packages/server` never imports it."""
    registry = _discovered(_settings("http://qdrant.internal:6333"))
    assert set(registry.vector_stores()) - _PER_CONNECTION == {"pgvector", "qdrant"}


def test_the_discovered_adapter_carries_its_declared_manifest() -> None:
    """What `GET /api/extensions?family=vector_stores` renders. Read reflectively,
    as G2 established — the Protocol deliberately does not declare `manifest`."""
    registry = _discovered(_settings("http://qdrant.internal:6333"))
    manifest = extension_manifest_of(registry.vector_stores()["qdrant"])
    assert manifest is not None
    assert manifest.name == "qdrant"
    assert manifest.display_name == "Qdrant"
    assert manifest.tier == "code"


def test_the_plugin_is_attributed_to_its_own_distribution() -> None:
    """Not to `tamtree-server`, which is what it claimed before the extraction —
    the clash and permission messages name this, so it has to be right."""
    registry = _discovered(_settings("http://qdrant.internal:6333"))
    assert registry.provider_plugin(GROUP_VECTOR_STORES, "qdrant") == "tamtree-vectorstore-qdrant"


def test_the_plugin_declares_network_and_secrets() -> None:
    """Its manifest is validated at boot like any third party's; assert the
    declaration matches what it actually does rather than trusting the file."""
    registry = _discovered(_settings("http://qdrant.internal:6333"))
    plugin = registry.plugins()["tamtree-vectorstore-qdrant"]
    assert set(plugin.manifest.capabilities.permissions) == {"network", "secrets"}
    # Two kinds: what it is, and what its conditional `tamtree.plugins`
    # registration requires. Boot refuses either omission.
    assert set(plugin.manifest.kinds) == {"vector_store", "plugin"}


def test_the_server_does_not_ship_the_qdrant_entry_point_any_more() -> None:
    """The extraction is only complete if the old registration is gone; two
    registrations of `qdrant` would be a silent shadow, not an error."""
    server_eps = importlib.metadata.distribution("tamtree-server").entry_points
    assert not [ep for ep in server_eps if "qdrant" in ep.name]


def test_an_absent_adapter_names_the_extra_rather_than_only_the_miss() -> None:
    """The one operator-visible consequence of G11: someone running Qdrant on a
    plain install finds it gone after upgrade. A bare "unknown vector store" would
    send them reading release notes; this turns it into a one-line fix."""
    registry = PluginRegistry()
    with pytest.raises(UnknownVectorStoreError) as excinfo:
        resolve_adapter(registry, "qdrant")
    message = str(excinfo.value)
    assert "tamtree-server[qdrant]" in message
    assert "restart" in message


def test_an_unrelated_unknown_store_gets_no_invented_hint() -> None:
    registry = PluginRegistry()
    with pytest.raises(UnknownVectorStoreError) as excinfo:
        resolve_adapter(registry, "pinecone")
    assert "pip install" not in str(excinfo.value)
