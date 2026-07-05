import pytest
from tamtree_sdk import PluginManifest, PluginManifestError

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
