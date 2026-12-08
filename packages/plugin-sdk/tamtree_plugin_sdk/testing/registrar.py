"""`RecordingRegistrar` — test a plugin's `register(registrar)` without a registry.

A `tamtree.plugins` callable receives a `PluginRegistrar` at boot. Hand it one
of these instead and assert on what it registered:

    registrar = RecordingRegistrar()
    register(registrar)
    assert isinstance(registrar.get(GROUP_VECTOR_STORES, "qdrant"), QdrantAdapter)

`host` is whatever you pass (`None` by default, as on the ephemeral
registries), so the "no host, register nothing" path is the default case.
"""

from dataclasses import dataclass

from tamtree_plugin_sdk.groups import ENTRY_POINT_GROUPS
from tamtree_plugin_sdk.host import HostServices

__all__ = ["RecordingRegistrar", "Registration"]


@dataclass(frozen=True)
class Registration:
    group: str
    name: str
    implementation: object


class RecordingRegistrar:
    """A `PluginRegistrar` that records `register` calls in order.

    An unknown group is refused as the registry refuses it at boot. The
    family's Protocol is *not* checked here: that is the contract base's job
    (`tamtree_plugin_sdk.testing`), and the registry repeats it at boot."""

    def __init__(self, host: HostServices | None = None) -> None:
        self._host = host
        self.registered: list[Registration] = []

    @property
    def host(self) -> HostServices | None:
        return self._host

    def register(self, group: str, name: str, implementation: object) -> None:
        if group not in ENTRY_POINT_GROUPS:
            raise ValueError(f"unknown entry-point group {group!r}")
        self.registered.append(Registration(group, name, implementation))

    def get(self, group: str, name: str) -> object | None:
        """The last implementation registered under `name` in `group` (the last
        registration wins at boot too), or `None`."""
        for registration in reversed(self.registered):
            if (registration.group, registration.name) == (group, name):
                return registration.implementation
        return None

    def names(self, group: str) -> list[str]:
        return [r.name for r in self.registered if r.group == group]
