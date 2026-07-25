import pytest
from tamtree_sdk import ManifestWarning, PluginManifest, PluginManifestError

VALID = """
[plugin]
name = "tamtree-guardrail-presidio"
version = "0.3.1"
kinds = ["guardrail"]

[contracts]
sdk = "^1.0"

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
        sdk = "^1.0"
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
            sdk = "^1.0"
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
            sdk = "^1.0"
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
            sdk = "^1.0"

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
            sdk = "^1.0"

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
        sdk = "^1.0"

        [capabilities]
        permissions = ["database"]
        """
    )
    assert manifest.capabilities.permissions == ["database"]
