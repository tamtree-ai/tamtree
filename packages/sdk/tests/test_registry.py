"""P0.6 acceptance: entry-point override, semver/capability refusals, allowlist."""

import importlib
from collections.abc import Iterable, Mapping
from importlib.metadata import EntryPoint
from pathlib import Path
from typing import Any, ClassVar

import pytest
from tamtree_plugin_sdk import GROUP_TELEMETRY_EXPORTERS, PluginRegistrar
from tamtree_sdk import PluginRefusedError, PluginRegistry
from tamtree_sdk.defaults import (
    AllowAllEntitlementGate,
    LoggingAuditSink,
    NullAuthProvider,
)

DATA = Path(__file__).parent / "data"

SDK_DEFAULTS_EP = EntryPoint(
    name="oss-defaults", value="tamtree_sdk.defaults:register", group="tamtree.plugins"
)
DENYALL_EP = EntryPoint(name="denyall", value="tamtree_denyall:register", group="tamtree.plugins")
BADSEMVER_EP = EntryPoint(
    name="badsemver", value="tamtree_badsemver:register", group="tamtree.plugins"
)
SNEAKY_EP = EntryPoint(
    name="sneaky", value="tamtree_sneaky:SneakyProvider", group="tamtree.credential_providers"
)


def test_real_entry_point_discovery_registers_oss_defaults() -> None:
    registry = PluginRegistry()
    registry.discover()
    assert isinstance(registry.entitlement_gate(), AllowAllEntitlementGate)
    assert isinstance(registry.audit_sink(), LoggingAuditSink)
    assert isinstance(registry.auth_provider(), NullAuthProvider)
    assert "tamtree-sdk" in registry.plugins()


def test_a_plugin_cannot_register_an_application_hook(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S7 (contracts 2.0): auth, workspace resolution, entitlement and audit are
    the application's. A plugin's registrar refuses the hook by name, so a 1.x
    plugin that still tries learns why at boot rather than overriding the gate."""
    monkeypatch.syspath_prepend(str(DATA / "denyall_plugin"))

    def provider() -> Iterable[EntryPoint]:
        return [DENYALL_EP, SDK_DEFAULTS_EP]

    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="application hook"):
        registry.discover(provider)


def test_a_plugin_callable_receives_a_registrar_not_the_registry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What a `tamtree.plugins` callable is handed is the narrow contract, and
    what it registers is attributed to the plugin the registrar was made for."""
    monkeypatch.syspath_prepend(str(DATA / "denyall_plugin"))
    denyall = importlib.import_module("tamtree_denyall")

    seen: list[object] = []
    monkeypatch.setattr(denyall, "register", seen.append)
    registry = PluginRegistry()
    registry.discover(lambda: [DENYALL_EP])

    [registrar] = seen
    assert isinstance(registrar, PluginRegistrar)
    assert not isinstance(registrar, PluginRegistry)
    registrar.register(GROUP_TELEMETRY_EXPORTERS, "noop", _NoopExporter())
    assert registry.provider_plugin(GROUP_TELEMETRY_EXPORTERS, "noop") == "tamtree-denyall"


class _NoopExporter:
    name: ClassVar[str] = "noop"

    def build(self, settings: Mapping[str, Any]) -> Any:
        return None


def test_semver_mismatch_refused_at_boot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(DATA / "badsemver_plugin"))
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match=r"\^99\.0"):
        registry.discover(lambda: [BADSEMVER_EP])


def test_undeclared_secrets_capability_refused_at_boot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(DATA / "sneaky_plugin"))
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="secrets"):
        registry.discover(lambda: [SNEAKY_EP])


def test_allowlist_refuses_unlisted_plugin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(DATA / "denyall_plugin"))
    registry = PluginRegistry(allowed_plugins=frozenset({"tamtree-sdk"}))
    with pytest.raises(PluginRefusedError, match="TAMTREE_PLUGINS_ALLOWED"):
        registry.discover(lambda: [DENYALL_EP])


def test_register_hook_rejects_non_conforming_implementation() -> None:
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="EntitlementGate"):
        registry.register_hook("entitlement_gate", object())


def test_register_rejects_unknown_group() -> None:
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="unknown entry-point group"):
        registry.register("tamtree.mystery", "x", object(), plugin="p")


def test_reserved_group_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(DATA / "denyall_plugin"))
    reserved_ep = EntryPoint(
        name="model", value="tamtree_denyall:register", group="tamtree.model_providers"
    )
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="reserved"):
        registry.discover(lambda: [reserved_ep])


# -- declared plugin settings (D-H2 / H3) --------------------------------------

SETTINGS_A_EP = EntryPoint(
    name="settings-a", value="tamtree_settings_a:register", group="tamtree.plugins"
)
SETTINGS_B_EP = EntryPoint(
    name="settings-b", value="tamtree_settings_b:register", group="tamtree.plugins"
)


def test_declared_settings_are_recorded_at_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(DATA / "settings_clash_plugin_a"))
    registry = PluginRegistry()
    registry.discover(lambda: [SETTINGS_A_EP])
    assert registry.plugin_settings() == {"TAMTREE_PLUGIN_ACME_SOURCE_ENDPOINT": "acme-source"}


def test_two_plugins_claiming_one_setting_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """The manifest's prefix rule makes this reachable only when two plugin
    *names* normalize to the same slug — `acme-source` and `acme.source`. No
    ordering exists between them, so it is an error naming both rather than a
    precedence that would hand one plugin the other's configuration."""
    monkeypatch.syspath_prepend(str(DATA / "settings_clash_plugin_a"))
    monkeypatch.syspath_prepend(str(DATA / "settings_clash_plugin_b"))
    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError) as excinfo:
        registry.discover(lambda: [SETTINGS_A_EP, SETTINGS_B_EP])
    assert "acme-source" in str(excinfo.value)
    assert "acme.source" in str(excinfo.value)
