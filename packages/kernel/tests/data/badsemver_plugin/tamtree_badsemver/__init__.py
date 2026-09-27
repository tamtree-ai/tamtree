"""Test plugin built against a future SDK contract major — must be refused."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tamtree_plugin_sdk import PluginRegistrar


def register(registry: "PluginRegistrar") -> None:  # pragma: no cover — never reached
    raise AssertionError("a semver-mismatched plugin must never load")
