import pytest
from tamtree_plugin_sdk import (
    ManifestWarning,
    PluginManifest,
    PluginManifestError,
    plugin_settings_prefix,
)

VALID = """
[plugin]
name = "tamtree-guardrail-presidio"
version = "0.3.1"
kinds = ["guardrail"]

[contracts]
sdk = "^2.0"

[capabilities]
permissions = ["network"]
egress_allowlist = ["https://api.presidio.example"]

[entry_points]
"tamtree.guardrails" = "tamtree_guardrail_presidio:DETECTORS"
"""


def test_valid_manifest_parses() -> None:
    manifest = PluginManifest.from_toml(VALID)
    assert manifest.name == "tamtree-guardrail-presidio"
    assert manifest.kinds == ["guardrail"]
    assert manifest.contracts.sdk == "^1.0"
    assert manifest.capabilities.permissions == ["network"]
    assert manifest.entry_points == {"tamtree.guardrails": "tamtree_guardrail_presidio:DETECTORS"}


def test_manifest_without_lifecycle_fields_still_valid() -> None:
    """A1 append-only: pre-R10 manifests (no license/publisher) validate unchanged."""
    manifest = PluginManifest.from_toml(VALID)
    assert manifest.license is None
    assert manifest.publisher is None
    assert manifest.homepage is None
    assert manifest.repository is None


def test_lifecycle_fields_round_trip() -> None:
    manifest = PluginManifest.from_toml(
        """
        [plugin]
        name = "tamtree-nodes-acme"
        version = "1.2.0"
        kinds = ["node"]
        license = "Apache-2.0"
        publisher = "acme"
        homepage = "https://acme.example"
        repository = "https://github.com/acme/tamtree-nodes-acme"

        [contracts]
        sdk = "^2.0"
        """
    )
    assert manifest.license == "Apache-2.0"
    assert manifest.publisher == "acme"
    assert manifest.homepage == "https://acme.example"
    assert manifest.repository == "https://github.com/acme/tamtree-nodes-acme"


def test_malformed_license_warns_but_does_not_refuse() -> None:
    with pytest.warns(ManifestWarning, match="not a recognizable SPDX identifier"):
        manifest = PluginManifest.from_toml(
            """
            [plugin]
            name = "x"
            version = "1.0"
            kinds = ["node"]
            license = "totally not spdx!"

            [contracts]
            sdk = "^2.0"
            """
        )
    assert manifest.license == "totally not spdx!"  # warn-only: still parses


def test_spdx_expression_does_not_warn() -> None:
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error", ManifestWarning)
        manifest = PluginManifest.from_toml(
            """
            [plugin]
            name = "x"
            version = "1.0"
            kinds = ["node"]
            license = "Apache-2.0 OR MIT"

            [contracts]
            sdk = "^2.0"
            """
        )
    assert manifest.license == "Apache-2.0 OR MIT"


def test_invalid_toml_refused() -> None:
    with pytest.raises(PluginManifestError, match="not valid TOML"):
        PluginManifest.from_toml("[plugin\nname=")


def test_missing_plugin_table_refused() -> None:
    with pytest.raises(PluginManifestError, match=r"missing \[plugin\] table"):
        PluginManifest.from_toml("[contracts]\nsdk = '^1.0'\n")


def test_missing_contracts_refused() -> None:
    with pytest.raises(PluginManifestError, match="invalid manifest"):
        PluginManifest.from_toml('[plugin]\nname = "x"\nversion = "1.0"\nkinds = ["guardrail"]\n')


def test_egress_without_network_permission_refused() -> None:
    with pytest.raises(PluginManifestError, match="undeclared capability"):
        PluginManifest.from_toml(
            """
            [plugin]
            name = "x"
            version = "1.0"
            kinds = ["guardrail"]

            [contracts]
            sdk = "^2.0"

            [capabilities]
            egress_allowlist = ["https://evil.example"]
            """
        )


def test_unknown_permission_refused() -> None:
    with pytest.raises(PluginManifestError, match="invalid manifest"):
        PluginManifest.from_toml(
            """
            [plugin]
            name = "x"
            version = "1.0"
            kinds = ["guardrail"]

            [contracts]
            sdk = "^2.0"

            [capabilities]
            permissions = ["root"]
            """
        )


def test_database_permission_parses() -> None:
    """D-G3: `database` gates `HostServices.db()`, the one service that can
    defeat FORCE RLS. It is a declaration, so it lives in the manifest."""
    manifest = PluginManifest.from_toml(
        """
        [plugin]
        name = "x"
        version = "1.0"
        kinds = ["vector_store"]

        [contracts]
        sdk = "^2.0"

        [capabilities]
        permissions = ["database"]
        """
    )
    assert manifest.capabilities.permissions == ["database"]


# -- declared settings (D-H2 / H3) ---------------------------------------------


def _manifest(settings: str, name: str = "acme-source") -> PluginManifest:
    return PluginManifest.from_toml(
        f"""
        [plugin]
        name = "{name}"
        version = "1.0"
        kinds = ["knowledge_source"]

        [contracts]
        sdk = "^2.0"

        [capabilities]
        settings = {settings}
        """
    )


def test_the_prefix_helper_slugs_a_name() -> None:
    """One helper so the validator, the docs and the scaffold cannot disagree."""
    assert plugin_settings_prefix("acme-source") == "TAMTREE_PLUGIN_ACME_SOURCE_"
    assert plugin_settings_prefix("acme.tickets") == "TAMTREE_PLUGIN_ACME_TICKETS_"
    assert plugin_settings_prefix("tamtree-vectorstore-qdrant") == (
        "TAMTREE_PLUGIN_TAMTREE_VECTORSTORE_QDRANT_"
    )


def test_declared_settings_parse() -> None:
    manifest = _manifest('["TAMTREE_PLUGIN_ACME_SOURCE_ENDPOINT"]')
    assert manifest.capabilities.settings == ["TAMTREE_PLUGIN_ACME_SOURCE_ENDPOINT"]


def test_settings_default_to_empty() -> None:
    """BC-A: every manifest written before this field still validates."""
    manifest = PluginManifest.from_toml(
        """
        [plugin]
        name = "x"
        version = "1.0"
        kinds = ["guardrail"]

        [contracts]
        sdk = "^2.0"
        """
    )
    assert manifest.capabilities.settings == []


def test_a_key_outside_the_plugins_namespace_is_refused() -> None:
    """Otherwise a plugin could claim a core key and read the server's config."""
    with pytest.raises(PluginManifestError, match="outside this plugin's namespace"):
        _manifest('["TAMTREE_QDRANT_URL"]')


def test_another_plugins_prefix_is_refused() -> None:
    with pytest.raises(PluginManifestError, match="TAMTREE_PLUGIN_ACME_SOURCE_"):
        _manifest('["TAMTREE_PLUGIN_OTHER_ENDPOINT"]')


@pytest.mark.parametrize(
    "key",
    [
        "TAMTREE_PLUGIN_ACME_SOURCE_API_KEY",
        "TAMTREE_PLUGIN_ACME_SOURCE_CLIENT_SECRET",
        "TAMTREE_PLUGIN_ACME_SOURCE_TOKEN",
        "TAMTREE_PLUGIN_ACME_SOURCE_PASSWORD",
        "TAMTREE_PLUGIN_ACME_SOURCE_DSN",
    ],
)
def test_a_secret_shaped_key_is_refused(key: str) -> None:
    """Declared settings are env vars named in the boot inventory — the wrong
    home for a secret, and the message has to say where the right one is."""
    with pytest.raises(PluginManifestError, match="credential system"):
        _manifest(f'["{key}"]')


def test_a_key_declared_twice_is_refused() -> None:
    with pytest.raises(PluginManifestError, match="more than once"):
        _manifest('["TAMTREE_PLUGIN_ACME_SOURCE_ENDPOINT", "TAMTREE_PLUGIN_ACME_SOURCE_ENDPOINT"]')
