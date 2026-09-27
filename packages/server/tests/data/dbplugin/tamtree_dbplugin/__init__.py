"""Fixture: a plugin that declares `database` and reaches for the engine."""

from typing import Any

from tamtree_plugin_sdk import PluginRegistrar

engine_seen: Any = None


def register(registry: PluginRegistrar) -> None:
    """Called during discover(); grabs the gated handle from its own frame so
    the caller-attribution walk is exercised end to end."""
    global engine_seen
    host = registry.host
    if host is not None:
        engine_seen = host.db()
