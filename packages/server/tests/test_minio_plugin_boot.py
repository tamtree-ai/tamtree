"""Boot-time registration: does a real `PluginRegistry` accept the MinIO plugin?

The plugin's own tests (`plugins/tamtree-connector-minio/tests`) exercise the
implementations directly, which proves they work and proves nothing about
whether the platform will load them. Whether the kernel accepts a plugin is the
kernel's question, so this lives here rather than beside the plugin, which
imports only `tamtree_plugin_sdk` (D17 P3, T3.5). Everything that
goes wrong at boot goes wrong here instead: a manifest in the wrong directory,
a `kinds` list missing an entry, a class whose `name` disagrees with its
manifest, a credential type registered under the wrong key.

`PluginRegistry.discover()` takes an entry-point provider, so the real loader
runs against synthesised entry points without this distribution having to be
pip-installed first.
"""

from __future__ import annotations

from collections.abc import Iterable
from importlib.metadata import EntryPoint

import pytest
from tamtree_kernel.registry import PluginRegistry
from tamtree_plugin_sdk.extension_manifest import extension_manifest_of
from tamtree_plugin_sdk.groups import GROUP_CREDENTIAL_TYPES, GROUP_KNOWLEDGE_SOURCES, GROUP_NODES

PLUGIN_NAME = "tamtree-connector-minio"

# Exactly the entry points `pyproject.toml` declares.
ENTRY_POINTS = (
    EntryPoint(name="minio", value="tamtree_connector_minio:NODES", group=GROUP_NODES),
    EntryPoint(
        name="minio",
        value="tamtree_connector_minio:MinioKnowledgeSource",
        group=GROUP_KNOWLEDGE_SOURCES,
    ),
    EntryPoint(
        name="minio",
        value="tamtree_connector_minio:MINIO_CREDENTIAL_TYPE",
        group=GROUP_CREDENTIAL_TYPES,
    ),
)


def _provider() -> Iterable[EntryPoint]:
    return ENTRY_POINTS


@pytest.fixture
def registry() -> PluginRegistry:
    registry = PluginRegistry()
    registry.discover(_provider)
    return registry


def test_the_plugin_loads_without_being_refused(registry: PluginRegistry) -> None:
    """Any manifest problem aborts `discover()` — reaching here is the assertion."""
    plugin = registry.plugins()[PLUGIN_NAME]
    assert set(plugin.manifest.kinds) == {"node", "knowledge_source", "credential_type"}
    assert plugin.manifest.contracts.sdk == "^2.0"


def test_both_nodes_register_under_the_names_flows_reference(registry: PluginRegistry) -> None:
    """Registration keys on the class `name`; resolution keys on `manifest.name`.

    When they disagree the node registers under the *entry-point* name instead
    and every flow lookup silently misses — the failure this asserts against.
    """
    nodes = registry.nodes()
    assert {"minio.list_objects", "minio.read_object"} <= set(nodes)
    for node_type, implementation in nodes.items():
        assert implementation.manifest.name == node_type
        assert registry.node_plugins()[node_type] == PLUGIN_NAME


def test_the_knowledge_source_registers_under_its_kind(registry: PluginRegistry) -> None:
    sources = registry.knowledge_sources()
    assert "minio" in sources
    assert sources["minio"].kind == "minio"
    assert registry.provider_plugin(GROUP_KNOWLEDGE_SOURCES, "minio") == PLUGIN_NAME


def test_the_credential_type_registers_and_declares_an_endpoint(
    registry: PluginRegistry,
) -> None:
    """The field that makes MinIO configurable at all.

    `aws_s3` is read for an `endpoint_url` it never declares, so the built-in S3
    nodes cannot be pointed at a non-AWS store through the UI. This is the fix,
    and the assertion is on the *declaration* because that is what the form
    renders from.
    """
    spec = registry.credential_types()["minio"]
    fields = {field.name: field for field in spec.fields}

    assert "endpoint_url" in fields
    assert fields["endpoint_url"].secret is False
    assert fields["endpoint_url"].required is True
    # The one field that must never be readable back out of the API.
    assert fields["secret_access_key"].secret is True


def test_the_nodes_declare_the_credential_the_plugin_contributes(
    registry: PluginRegistry,
) -> None:
    """An extension declaring a credential *requirement* must also contribute the
    *type* — two separate entry-point groups with nothing joining them up. Without
    both, the user cannot create what the manifest asks for."""
    declared = {
        credential.type
        for node in registry.nodes().values()
        for credential in node.manifest.credentials
    }
    # Read reflectively: no family Protocol declares `manifest` (it would
    # become mandatory under `runtime_checkable`).
    source_manifest = extension_manifest_of(registry.knowledge_sources()["minio"])
    assert source_manifest is not None
    declared |= {credential.type for credential in source_manifest.credentials}

    assert declared == {"minio"}
    assert declared <= set(registry.credential_types())


def test_every_node_lands_in_a_category_the_palette_knows(registry: PluginRegistry) -> None:
    """Not cosmetic: a category outside this set falls through to a text glyph
    and sorts after everything else in the palette."""
    known = {
        "Triggers",
        "AI",
        "Knowledge",
        "Logic",
        "Data",
        "Human",
        "Connectors",
        "Files & media",
        "Flow",
    }
    for node in registry.nodes().values():
        assert node.manifest.category in known
