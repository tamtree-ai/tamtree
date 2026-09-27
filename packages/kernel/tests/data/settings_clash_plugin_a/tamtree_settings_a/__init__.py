"""Test plugin: declares a setting. Its twin's name normalizes to the same slug."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tamtree_plugin_sdk import PluginRegistrar


def register(registry: "PluginRegistrar") -> None:
    return None
