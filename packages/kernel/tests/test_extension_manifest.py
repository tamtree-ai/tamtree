"""§17.8 `ExtensionManifest` — the shape both authoring tiers declare."""

from typing import ClassVar

import pytest
from pydantic import ValidationError
from tamtree_kernel.registry import PluginRefusedError, PluginRegistry
from tamtree_plugin_sdk.extension_manifest import ExtensionManifest, extension_manifest_of
from tamtree_plugin_sdk.groups import GROUP_KNOWLEDGE_SOURCES, GROUP_VECTOR_STORES
from tamtree_plugin_sdk.manifest import CredentialRequirement, NodeManifest, ParamField, ParamOption


def test_round_trips_through_json() -> None:
    manifest = ExtensionManifest(
        name="myvendor",
        display_name="MyVendor",
        description="a bring-your-own store",
        tier="code",
        group_label="Bring your own",
        badges=["remote hybrid"],
        params=[
            ParamField(name="endpoint", label="Endpoint", type="string", required=True),
            ParamField(
                name="mode",
                label="Mode",
                type="options",
                options=[ParamOption(value="fast", label="Fast")],
            ),
        ],
        credentials=[CredentialRequirement(type="myvendor_api")],
        supports_probe=True,
        docs_url="https://example.invalid/docs",
    )
    assert ExtensionManifest.model_validate(manifest.model_dump()) == manifest


def test_defaults_are_minimal() -> None:
    manifest = ExtensionManifest(name="x", display_name="X")
    assert manifest.tier == "code"
    assert manifest.params == []
    assert manifest.credentials == []
    assert manifest.supports_probe is False


def test_unknown_field_is_refused() -> None:
    with pytest.raises(ValidationError):
        ExtensionManifest.model_validate(
            {"name": "x", "display_name": "X", "capabilities": {"native_hybrid": True}}
        )


def test_unknown_tier_is_refused() -> None:
    with pytest.raises(ValidationError):
        ExtensionManifest.model_validate({"name": "x", "display_name": "X", "tier": "hybrid"})


def test_param_validators_are_inherited_from_the_node_manifest() -> None:
    """Reusing `ParamField` means reusing its rules, not just its field names."""
    with pytest.raises(ValidationError):
        ExtensionManifest(
            name="x",
            display_name="X",
            params=[ParamField(name="mode", label="Mode", type="options")],
        )


# -- extension_manifest_of -----------------------------------------------------


def test_manifest_of_reads_a_declared_manifest() -> None:
    declared = ExtensionManifest(name="x", display_name="X")

    class Impl:
        manifest: ClassVar[ExtensionManifest] = declared

    assert extension_manifest_of(Impl()) is declared


def test_manifest_of_is_none_when_undeclared() -> None:
    class Impl:
        pass

    assert extension_manifest_of(Impl()) is None


def test_manifest_of_ignores_a_node_manifest_under_the_same_attribute() -> None:
    """`tamtree.nodes` already uses `manifest` for a `NodeManifest` — not this."""

    class NodeImpl:
        manifest = NodeManifest(
            name="tamtree-nodes.demo",
            display_name="Demo",
            description="",
            category="demo",
            kind="action",
            inputs=[],
            outputs=[],
            params=[],
        )

    assert extension_manifest_of(NodeImpl()) is None


# -- registry validation -------------------------------------------------------


class _Store:
    """Minimal `VectorStoreAdapter`-shaped object; only registration is exercised."""

    capabilities = None

    def __init__(self, manifest: ExtensionManifest | None = None) -> None:
        if manifest is not None:
            self.manifest = manifest

    async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None: ...
    async def upsert(self, workspace_id: str, kb_id: str, chunks: list) -> None: ...  # type: ignore[type-arg]
    async def delete(self, workspace_id: str, kb_id: str, **kwargs: object) -> None: ...
    async def dense_search(self, *args: object, **kwargs: object) -> list:  # type: ignore[type-arg]
        return []

    async def keyword_search(self, *args: object, **kwargs: object) -> list:  # type: ignore[type-arg]
        return []

    async def hybrid_search(self, *args: object, **kwargs: object) -> list:  # type: ignore[type-arg]
        return []


def test_register_accepts_a_matching_manifest() -> None:
    store = _Store(ExtensionManifest(name="myvendor", display_name="MyVendor"))
    registry = PluginRegistry()
    registry.register(GROUP_VECTOR_STORES, "myvendor", store, plugin="p")
    assert "myvendor" in registry.vector_stores()


def test_register_refuses_a_name_mismatch() -> None:
    store = _Store(ExtensionManifest(name="typo", display_name="MyVendor"))
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="ExtensionManifest declares name 'typo'"):
        registry.register(GROUP_VECTOR_STORES, "myvendor", store, plugin="p")


def test_register_refuses_a_tier_the_family_does_not_support() -> None:
    """The capability matrix is enforced, not decorative: vector stores are code-only."""
    store = _Store(ExtensionManifest(name="myvendor", display_name="MyVendor", tier="declarative"))
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="does not support"):
        registry.register(GROUP_VECTOR_STORES, "myvendor", store, plugin="p")


def test_register_still_accepts_an_implementation_with_no_manifest() -> None:
    """BC-A: an extension written before the manifest existed keeps working."""
    registry = PluginRegistry()
    registry.register(GROUP_VECTOR_STORES, "legacy", _Store(), plugin="p")
    assert "legacy" in registry.vector_stores()


def test_declaring_a_manifest_does_not_make_it_a_protocol_member() -> None:
    """A `ClassVar` on the Protocol would enter `__protocol_attrs__` and refuse
    every implementation predating it — which is why the registry reads it
    reflectively instead."""

    class Source:
        kind: ClassVar[str] = "legacy"

        async def fetch(self, config: dict, ctx: object):  # type: ignore[no-untyped-def, type-arg]
            ...

    registry = PluginRegistry()
    registry.register(GROUP_KNOWLEDGE_SOURCES, "legacy", Source(), plugin="p")
    assert "legacy" in registry.knowledge_sources()
