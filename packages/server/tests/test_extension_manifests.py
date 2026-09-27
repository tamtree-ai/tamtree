"""G2 backfill: the first-party extensions declare an `ExtensionManifest` (§17.8).

No database needed — these assert the declaration, not the adapter's behaviour.
"""

from tamtree_kernel.registry import PluginRegistry
from tamtree_plugin_sdk.extension_manifest import ExtensionManifest, extension_manifest_of
from tamtree_plugin_sdk.groups import GROUP_VECTOR_STORES
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS
from tamtree_server.pgvector_adapter import PgVectorAdapter


def _pgvector_manifest() -> ExtensionManifest:
    manifest = extension_manifest_of(PgVectorAdapter.__new__(PgVectorAdapter))
    assert manifest is not None, "pgvector declares no ExtensionManifest"
    return manifest


def test_pgvector_manifest_matches_its_registered_name() -> None:
    assert _pgvector_manifest().name == PgVectorAdapter.name


def test_pgvector_declares_a_tier_the_family_supports() -> None:
    assert _pgvector_manifest().tier in SUPPORTED_TIERS[GROUP_VECTOR_STORES]


def test_pgvector_is_zero_config() -> None:
    """`params=[]` is the point: the default store needs no connection details."""
    manifest = _pgvector_manifest()
    assert manifest.params == []
    assert manifest.credentials == []
    assert manifest.supports_probe is False


def test_pgvector_manifest_carries_the_picker_copy() -> None:
    manifest = _pgvector_manifest()
    assert manifest.group_label == "Built-in"
    assert manifest.display_name
    assert manifest.description
    assert "local hybrid" in manifest.badges


def test_registering_pgvector_passes_the_manifest_checks() -> None:
    """A name or tier mismatch would refuse the boot — assert it does not."""
    registry = PluginRegistry()
    registry.register(
        GROUP_VECTOR_STORES,
        PgVectorAdapter.name,
        PgVectorAdapter.__new__(PgVectorAdapter),
        plugin="tamtree-server",
    )
    assert PgVectorAdapter.name in registry.vector_stores()
