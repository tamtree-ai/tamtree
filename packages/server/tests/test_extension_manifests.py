"""G2 backfill: the first-party extensions declare an `ExtensionManifest` (§17.8).

No database needed — these assert the declaration, not the adapter's behaviour.
knowledge-plugins A6: the built-in pgvector knowledge store is gone (ADR D1), so
the first-party vector store asserted here is Qdrant, now connection-only.
"""

from tamtree_kernel.registry import PluginRegistry
from tamtree_plugin_sdk.extension_manifest import ExtensionManifest, extension_manifest_of
from tamtree_plugin_sdk.groups import GROUP_VECTOR_STORES
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS
from tamtree_vectorstore_qdrant import QdrantAdapter


def _qdrant_manifest() -> ExtensionManifest:
    manifest = extension_manifest_of(QdrantAdapter("", None))
    assert manifest is not None, "qdrant declares no ExtensionManifest"
    return manifest


def test_qdrant_manifest_matches_its_registered_name() -> None:
    assert _qdrant_manifest().name == QdrantAdapter.name


def test_qdrant_declares_a_tier_the_family_supports() -> None:
    assert _qdrant_manifest().tier in SUPPORTED_TIERS[GROUP_VECTOR_STORES]


def test_qdrant_is_configured_per_connection() -> None:
    """A URL on the connection, and an optional API key: Qdrant Cloud needs one,
    a local container on a trusted network does not."""
    manifest = _qdrant_manifest()
    assert [(field.name, field.required) for field in manifest.params] == [("url", True)]
    assert [(c.type, c.required) for c in manifest.credentials] == [("api_key", False)]


def test_registering_qdrant_passes_the_manifest_checks() -> None:
    """A name or tier mismatch would refuse the boot — assert it does not."""
    registry = PluginRegistry()
    registry.register(
        GROUP_VECTOR_STORES,
        QdrantAdapter.name,
        QdrantAdapter("", None),
        plugin="tamtree-vectorstore-qdrant",
    )
    assert QdrantAdapter.name in registry.vector_stores()


def test_catalogue_fields_are_optional_and_validated() -> None:
    """C4: what Studio's catalogue reads to recommend an extension. Optional,
    so every manifest written before them still validates."""
    import pytest
    from pydantic import ValidationError
    from tamtree_plugin_sdk.extension_manifest import RequiredService

    bare = ExtensionManifest(name="x", display_name="X")
    assert (bare.use_cases, bare.requires_service, bare.cost_hint) == ([], None, None)

    full = ExtensionManifest(
        name="docling",
        display_name="Docling",
        use_cases=["contracts", "manuals"],
        requires_service=RequiredService(docker_profile="docling", cloud_docs_url=None),
        cost_hint="free",
    )
    assert full.requires_service is not None and full.requires_service.docker_profile == "docling"
    with pytest.raises(ValidationError):
        ExtensionManifest(name="x", display_name="X", cost_hint="expensive")  # type: ignore[arg-type]
