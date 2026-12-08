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
    EntryPoint(
        name="meta_system_user",
        value="tamtree_social_publish:META_CREDENTIAL_TYPE",
        group=GROUP_CREDENTIAL_TYPES,
    ),
    EntryPoint(
        name="tiktok_oauth",
        value="tamtree_social_publish:TIKTOK_CREDENTIAL_TYPE",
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
    assert plugin.manifest.contracts.sdk == "^2.5"  # calls `ctx.refresh_credential`


def test_the_nodes_register_under_the_names_flows_reference(registry: PluginRegistry) -> None:
    nodes = registry.nodes()
    assert {
        "youtube.upload_video",
        "facebook.upload_reel",
        "instagram.upload_reel",
        "instagram.publish_reel",
        "tiktok.upload_to_inbox",
    } <= set(nodes)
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


def test_the_meta_credential_is_a_bearer_token_the_test_button_can_send(
    registry: PluginRegistry,
) -> None:
    """`bearer` with the token under `token` is the shape `credential_auth_headers`
    sends, so the credential's Test button works with no Meta-specific code."""
    spec = registry.credential_types()["meta_system_user"]
    fields = {field.name: field for field in spec.fields}
    assert spec.auth_kind == "bearer"
    assert fields["token"].secret is True
    assert spec.test_url_field == "test_url"


def test_the_tiktok_credential_sends_client_key(registry: PluginRegistry) -> None:
    """The one vendor quirk the core now carries as data (SDK 2.4.0), not code."""
    spec = registry.credential_types()["tiktok_oauth"]
    assert spec.auth_kind == "oauth2"
    assert spec.client_id_param == "client_key"


def test_the_nodes_declare_the_credentials_the_plugin_contributes(
    registry: PluginRegistry,
) -> None:
    declared = {
        credential.type
        for node in registry.nodes().values()
        for credential in node.manifest.credentials
    }
    assert declared == {"youtube_oauth", "meta_system_user", "tiktok_oauth"}
    assert declared <= set(registry.credential_types())


@pytest.mark.parametrize(
    ("node_type", "icon"),
    [
        ("youtube.upload_video", "youtube"),
        ("facebook.upload_reel", "facebook"),
        ("instagram.upload_reel", "instagram"),
        ("instagram.publish_reel", "instagram"),
        ("tiktok.upload_to_inbox", "tiktok"),
    ],
)
def test_every_node_ships_its_brand_icon(
    registry: PluginRegistry, node_type: str, icon: str
) -> None:
    """Declared, bundled and accepted by the icon validator at load — a bad
    file would have refused the boot, so a served asset is the proof."""
    assert registry.nodes()[node_type].manifest.icon == f"icons/{icon}.svg"
    asset = registry.icon(GROUP_NODES, node_type)
    assert asset is not None
    assert asset.svg.startswith(b"<svg")


def test_the_nodes_land_in_the_connectors_category(registry: PluginRegistry) -> None:
    for node in registry.nodes().values():
        assert node.manifest.category == "Connectors"
