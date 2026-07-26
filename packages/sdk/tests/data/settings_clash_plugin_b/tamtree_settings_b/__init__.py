"""Test plugin: declares a setting. Its twin's name normalizes to the same slug."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tamtree_sdk import PluginRegistry


def register(registry: "PluginRegistry") -> None:
    return None
