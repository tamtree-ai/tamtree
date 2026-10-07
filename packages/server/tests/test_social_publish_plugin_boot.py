"""Boot-time registration: does a real `PluginRegistry` accept the social-publish plugin?

The plugin's own tests (`plugins/tamtree-social-publish/tests`) exercise the
upload protocol directly, which proves it works and proves nothing about whether
the platform will load it. Whether the kernel accepts a plugin is the kernel's
question, so this lives here — the same split as `test_minio_plugin_boot.py`.
"""

from __future__ import annotations

from collections.abc import Iterable
from importlib.metadata import EntryPoint

import pytest
from tamtree_kernel.registry import PluginRegistry
from tamtree_plugin_sdk.groups import GROUP_CREDENTIAL_TYPES, GROUP_NODES

PLUGIN_NAME = "tamtree-social-publish"

# Exactly the entry points `pyproject.toml` declares.
ENTRY_POINTS = (
    EntryPoint(name="social_publish", value="tamtree_social_publish:NODES", group=GROUP_NODES),
    EntryPoint(
        name="youtube_oauth",
        value="tamtree_social_publish:YOUTUBE_CREDENTIAL_TYPE",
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
    assert set(plugin.manifest.kinds) == {"node", "credential_type"}
    assert plugin.manifest.contracts.sdk == "^2.0"


def test_the_node_registers_under_the_name_flows_reference(registry: PluginRegistry) -> None:
    nodes = registry.nodes()
    assert "youtube.upload_video" in nodes
    for node_type, implementation in nodes.items():
        assert implementation.manifest.name == node_type
        assert registry.node_plugins()[node_type] == PLUGIN_NAME


def test_the_youtube_credential_is_oauth_with_a_secret_client_secret(
    registry: PluginRegistry,
) -> None:
    """`auth_kind="oauth2"` is what gives the credential its Connect button and
    the core's token refresh; the client secret must never read back out."""
    spec = registry.credential_types()["youtube_oauth"]
    fields = {field.name: field for field in spec.fields}
    assert spec.auth_kind == "oauth2"
    assert fields["client_secret"].secret is True
    assert {"client_id", "authorize_url", "token_url", "scopes"} <= set(fields)


def test_the_node_declares_the_credential_the_plugin_contributes(
    registry: PluginRegistry,
) -> None:
    declared = {
        credential.type
        for node in registry.nodes().values()
        for credential in node.manifest.credentials
    }
    assert declared == {"youtube_oauth"}
    assert declared <= set(registry.credential_types())


def test_the_node_lands_in_the_connectors_category(registry: PluginRegistry) -> None:
    for node in registry.nodes().values():
        assert node.manifest.category == "Connectors"
