"""§17.8 `PluginRegistrar` — what a `tamtree.plugins` callable receives.

A plugin's `register(registrar)` entry point sees exactly two things: the host
resources it may reach (`host`, `None` on the ephemeral registries — `tamtree
seed`, template validation, local `tamtree run`) and `register`, which adds one
implementation to one extension family. Before contracts 2.0 it received the
whole `PluginRegistry`, which let a plugin read every other family, register
application hooks and name itself as any plugin it liked (D17, S7).

`register` takes no `plugin=`: the registrar is bound to the plugin whose
manifest it was made for, so every registration is attributed to the plugin that
made it. Application hooks (auth, workspace resolution, entitlement, audit) are
the application's to register and are not reachable from here.
"""

from typing import Protocol, runtime_checkable

from tamtree_plugin_sdk.host import HostServices

__all__ = ["PluginRegistrar"]


@runtime_checkable
class PluginRegistrar(Protocol):
    @property
    def host(self) -> HostServices | None: ...

    def register(self, group: str, name: str, implementation: object) -> None:
        """Add `implementation` to the family `group` (a `GROUP_*` constant)
        under `name`. Refused at boot if it does not satisfy that family's
        Protocol — the same check an entry point in the group itself gets."""
        ...
