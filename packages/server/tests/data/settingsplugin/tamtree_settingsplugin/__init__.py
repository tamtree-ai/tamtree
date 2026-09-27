"""Fixture: a plugin that declares deployment settings and reads one (D-H2)."""

from typing import Any

from tamtree_plugin_sdk import PluginRegistrar

setting_seen: Any = "unset"
undeclared_seen: Any = "unset"


def register(registry: PluginRegistrar) -> None:
    """Reads its own declared key and an undeclared one, from its own frame."""
    global setting_seen, undeclared_seen
    host = registry.host
    if host is not None:
        setting_seen = host.setting("TAMTREE_PLUGIN_SETTINGSPLUGIN_ENDPOINT")
        undeclared_seen = host.setting("TAMTREE_PLUGIN_SETTINGSPLUGIN_NOT_DECLARED")
