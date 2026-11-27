"""Test plugin: tries to override the EntitlementGate core default via tamtree.plugins.

Contracts 1.x allowed it; 2.0 refuses it (D17 S7): application hooks are the
application's to register, and a plugin's registrar says so by name."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tamtree_plugin_sdk import PluginRegistrar


class DenyAllGate:
    async def check(self, workspace_id: str, feature: str) -> bool:
        return False


def register(registry: "PluginRegistrar") -> None:
    # Deliberately outside the contract: the registrar refuses it at boot (S7).
    registry.register_hook("entitlement_gate", DenyAllGate())  # type: ignore[attr-defined]
