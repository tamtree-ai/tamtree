"""G11 — `register()` is quiet in every case where it should be.

The behaviour that matters for the extraction is not what the adapter does with
Qdrant (the shared conformance suite owns that, against a real container) but
what it does when Qdrant is *not* configured. A plugin that raises on an
ephemeral registry breaks `tamtree seed` and template validation; one that
registers with no URL puts a broken adapter in the inventory.
"""

from typing import Any

from tamtree_plugin_sdk import GROUP_VECTOR_STORES, ExtensionManifest
from tamtree_plugin_sdk.testing import RecordingRegistrar
from tamtree_vectorstore_qdrant import QdrantAdapter, register


class _Host:
    """Only the one host call this plugin makes."""

    def __init__(self, **settings: str) -> None:
        self._settings = settings

    def setting(self, key: str) -> str | None:
        return self._settings.get(key)


def _registry(host: Any) -> RecordingRegistrar:
    return RecordingRegistrar(host=host)


def test_no_host_registers_nothing() -> None:
    """`seed`, template validation and local `run` build a registry with no
    service behind it. Failing here would break commands that never touch a
    vector store."""
    registry = _registry(None)
    register(registry)
    assert registry.names(GROUP_VECTOR_STORES) == []


def test_an_unset_url_registers_nothing() -> None:
    """The default. Not an error — the operator simply has no Qdrant."""
    registry = _registry(_Host())
    register(registry)
    assert registry.names(GROUP_VECTOR_STORES) == []


def test_a_blank_url_registers_nothing() -> None:
    """An empty env var reads back as `""`, which must behave as unset rather
    than as a URL of zero length."""
    registry = _registry(_Host(TAMTREE_QDRANT_URL=""))
    register(registry)
    assert registry.names(GROUP_VECTOR_STORES) == []


def test_a_configured_url_registers_the_adapter_under_qdrant() -> None:
    registry = _registry(_Host(TAMTREE_QDRANT_URL="http://qdrant.internal:6333"))
    register(registry)
    assert registry.names(GROUP_VECTOR_STORES) == ["qdrant"]
    # Attribution to PLUGIN_NAME is the registry's, bound from the manifest at
    # boot; `packages/server/tests/test_qdrant_plugin_boot.py` covers that path.


def test_the_api_key_is_optional_and_blank_means_absent() -> None:
    """A blank key must reach the client as `None`, not as an empty string the
    vendor would send as an empty auth header."""
    registry = _registry(
        _Host(TAMTREE_QDRANT_URL="http://qdrant.internal:6333", TAMTREE_QDRANT_API_KEY="")
    )
    register(registry)
    adapter = registry.get(GROUP_VECTOR_STORES, "qdrant")
    assert isinstance(adapter, QdrantAdapter)
    assert adapter._api_key is None


def test_it_declares_an_extension_manifest_the_inventory_can_render() -> None:
    """Without one the adapter appears in `/api/extensions` as a bare name with
    nowhere for its configuration to live."""
    manifest = QdrantAdapter.manifest
    assert isinstance(manifest, ExtensionManifest)
    assert manifest.name == "qdrant" == QdrantAdapter.name
    assert manifest.tier == "code"
    # The honest badge: this adapter's keyword path is not BM25.
    assert any("keyword" in badge for badge in manifest.badges)


def test_capabilities_say_hybrid_is_not_native() -> None:
    """Which is what makes the base class supply RRF. A wrong answer here would
    silently route hybrid queries to a store that cannot serve them."""
    assert QdrantAdapter.capabilities.native_hybrid is False
    assert QdrantAdapter.capabilities.native_keyword is False
