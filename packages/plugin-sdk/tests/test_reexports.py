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


def test_node_configuration_error_is_reachable_from_the_facade() -> None:
    """The one error a node author must be able to raise, from the surface they
    are told to import from.

    `test_all_names_resolve` proves every *listed* name is faithful; it cannot
    prove a name is listed, so dropping this one would pass it silently. And
    dropping it matters: `NodeConfigurationError` is how a node says "this
    failure is my configuration, not bad luck", which the engine reads as
    `non_retryable=True`. Without it on the facade an author either imports from
    `tamtree_sdk` — against the SDK's own guidance — or raises `ValueError` and
    watches a misconfiguration retry three times and surface as
    `RETRY_STATE_MAXIMUM_ATTEMPTS_REACHED` with the real message buried.
    """
    assert tamtree_plugin_sdk.NodeConfigurationError is tamtree_sdk.NodeConfigurationError
    assert "NodeConfigurationError" in tamtree_plugin_sdk.__all__
    assert issubclass(tamtree_plugin_sdk.NodeConfigurationError, ValueError)
