"""Test plugin: overrides the EntitlementGate OSS default via tamtree.plugins."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tamtree_sdk import PluginRegistry


class DenyAllGate:
    async def check(self, workspace_id: str, feature: str) -> bool:
        return False


def register(registry: "PluginRegistry") -> None:
    registry.register_hook("entitlement_gate", DenyAllGate())
