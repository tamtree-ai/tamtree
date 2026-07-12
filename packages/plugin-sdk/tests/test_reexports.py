"""The `tamtree-plugin-sdk` facade must be faithful: every re-exported name
is the *same object* as in `tamtree_sdk`, so implementations authored against
the facade satisfy the registry's isinstance contract checks (P9.8, §20.5)."""

import tamtree_plugin_sdk
import tamtree_plugin_sdk.testing
import tamtree_sdk
import tamtree_sdk.testing
from tamtree_plugin_sdk import PluginManifest
from tamtree_plugin_sdk.testing import GuardrailDetectorContract, NodeContract


def test_protocols_are_identical_objects() -> None:
    assert tamtree_plugin_sdk.GuardrailDetector is tamtree_sdk.GuardrailDetector
    assert tamtree_plugin_sdk.DetectorVerdict is tamtree_sdk.DetectorVerdict
    assert tamtree_plugin_sdk.CONTRACTS_VERSION == tamtree_sdk.CONTRACTS_VERSION


def test_manifest_schema_reexported() -> None:
    assert PluginManifest is tamtree_sdk.PluginManifest


def test_contract_bases_reexported() -> None:
    assert GuardrailDetectorContract is tamtree_sdk.testing.GuardrailDetectorContract
    assert NodeContract is tamtree_sdk.testing.NodeContract


def test_all_names_resolve() -> None:
    for name in tamtree_plugin_sdk.__all__:
        assert hasattr(tamtree_plugin_sdk, name), name
        assert getattr(tamtree_plugin_sdk, name) is getattr(tamtree_sdk, name), name


def test_testing_all_mirrors_sdk_testing() -> None:
    assert sorted(tamtree_plugin_sdk.testing.__all__) == sorted(tamtree_sdk.testing.__all__)
    for name in tamtree_plugin_sdk.testing.__all__:
        assert getattr(tamtree_plugin_sdk.testing, name) is getattr(tamtree_sdk.testing, name), name
