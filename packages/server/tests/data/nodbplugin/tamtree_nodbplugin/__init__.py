"""Fixture: a plugin that declares no permissions but calls `host.db()` anyway."""

from tamtree_plugin_sdk import PluginRegistrar

refusal: Exception | None = None


def register(registry: PluginRegistrar) -> None:
    global refusal
    host = registry.host
    if host is None:
        return
    try:
        host.db()
    except Exception as exc:  # recorded so the test can assert the message
        refusal = exc
