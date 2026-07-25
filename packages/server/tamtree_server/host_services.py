"""§17.8 `ServerHostServices` — the real `HostServices` behind `registry.host`.

Built once in `plugin_boot.build_registry` and handed to `PluginRegistry(host=…)`,
so the API and the worker both get it from the one secure boot path that already
exists (D-G1). Everything here composes pieces the server already owns; nothing
new is invented except the settings allowlist and the `database` gate.
"""

import logging
import sys
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import PluginRefusedError, PluginRegistry
from tamtree_sdk.host import ObjectStoreHandle, UsageEntry
from tamtree_sdk.http_client import SafeHttpClient

from tamtree_server.settings import Settings

logger = logging.getLogger(__name__)

__all__ = ["SETTING_ALLOWLIST", "ServerHostServices"]

# The only settings a plugin may read (§17.8). Deliberately a short list rather
# than a filter, because `Settings` also holds the root key, the JWT secret and
# every database URL: an open reader would be a secret reader. The two Qdrant
# keys are here because the Qdrant adapter already reads exactly them, and they
# are what lets that adapter live outside `packages/server`. Anything not listed
# returns `None` — never an error, so a plugin can probe for optional config.
SETTING_ALLOWLIST: frozenset[str] = frozenset(
    {
        "TAMTREE_QDRANT_URL",
        "TAMTREE_QDRANT_API_KEY",
    }
)

# Modules whose frames are transparent when resolving "who called `db()`" — this
# module is the only one between the plugin and the gate.
_TRANSPARENT_MODULES = frozenset({__name__})


class ServerHostServices:
    """`HostServices` over the server's existing credential provider, HTTP
    client, object store, usage ledger, settings and engine."""

    def __init__(
        self,
        *,
        settings: Settings,
        engine: AsyncEngine,
        object_store: ObjectStoreHandle | None = None,
    ) -> None:
        self._settings = settings
        self._engine = engine
        self._object_store = object_store
        self._registry: PluginRegistry | None = None
        self._setting_fields = {
            str(field.validation_alias): name
            for name, field in Settings.model_fields.items()
            if isinstance(field.validation_alias, str)
        }

    def bind(self, registry: PluginRegistry) -> None:
        """Attach the registry the host belongs to.

        Deferred rather than passed to `__init__` because the two are mutually
        referential: the registry holds the host, and the host resolves the
        credential provider and the caller's manifest *through* the registry.
        Called by `build_registry` before `discover()`, so a plugin can use the
        host from its `register()`."""
        self._registry = registry

    # -- credentials -------------------------------------------------------

    async def credential(self, workspace_id: str, credential_id: str) -> dict[str, str]:
        provider = self._credential_provider()
        data: dict[str, str] = await provider.get(workspace_id, credential_id)
        return data

    def _credential_provider(self) -> Any:
        if self._registry is None:
            raise RuntimeError("host is not bound to a registry — no credential provider")
        providers = self._registry.credential_providers()
        if not providers:
            raise RuntimeError("no credential provider is registered")
        # Last registration wins (§17.7) — the same ordering every other
        # family resolution uses, so a Vault provider replacing the envelope
        # default is picked up here too.
        return list(providers.values())[-1]

    # -- http / object store -----------------------------------------------

    def http(self) -> SafeHttpClient:
        return SafeHttpClient()

    def object_store(self) -> ObjectStoreHandle:
        if self._object_store is None:
            raise RuntimeError("this host has no object store configured")
        return self._object_store

    # -- usage ledger ------------------------------------------------------

    async def ledger(self, entry: UsageEntry) -> None:
        """Append one `usage_ledger` row, scoped so FORCE RLS applies.

        Best-effort by contract: a failed ledger write is logged, never raised,
        because losing a cost row must not fail the step that incurred it. The
        `NOT EXISTS` guard mirrors `runstore`'s so an at-least-once activity
        retry cannot double-count.
        """
        try:
            async with self._engine.begin() as conn:
                await conn.execute(
                    text("SELECT set_config('app.workspace_id', :ws, true)"),
                    {"ws": entry.workspace_id},
                )
                await conn.execute(
                    text(
                        "INSERT INTO usage_ledger (workspace_id, run_id, node_id,"
                        " provider, model, tokens_in, tokens_out, cost_usd)"
                        " SELECT :workspace_id, :run_id, :node_id, :provider,"
                        " :model, :tokens_in, :tokens_out, :cost_usd"
                        " WHERE NOT EXISTS (SELECT 1 FROM usage_ledger"
                        " WHERE run_id = :run_id AND node_id = :node_id)"
                    ),
                    entry.model_dump(),
                )
        except Exception as exc:  # never fail a caller over a ledger row
            logger.warning("host.ledger() write failed for run %s: %s", entry.run_id, exc)

    # -- settings ----------------------------------------------------------

    def setting(self, key: str) -> str | None:
        if key not in SETTING_ALLOWLIST:
            return None
        field = self._setting_fields.get(key)
        if field is None:
            return None
        value = getattr(self._settings, field, None)
        return str(value) if value not in (None, "") else None

    # -- gated database handle (D-G3) --------------------------------------

    def db(self) -> Any:
        """The `AsyncEngine`, if the calling plugin declared `database`."""
        self.check_database_permission(_caller_module())
        return self._engine

    def check_database_permission(self, module: str) -> None:
        """Refuse `db()` unless `module`'s plugin declared the permission.

        Fail-closed on an unattributable caller: `db()` is the one handle that
        can bypass FORCE RLS, so "we cannot tell who is asking" is not a reason
        to hand it over. Core server code is refused too — it is registered as
        the `tamtree-server` plugin and does not declare `database`, and it has
        no need for this path because it holds the engine directly.

        As honest as SEC-G1: this is a declaration check, not a sandbox. An
        in-process plugin that wanted an engine could construct one. What the
        permission buys is that the boot inventory and the marketplace listing
        name every plugin that asked.
        """
        plugin = self._registry.plugin_for_module(module) if self._registry else None
        if plugin is None:
            raise PluginRefusedError(
                f"host.db() called from {module!r}, which is not a discovered plugin — "
                "the raw database handle is only handed to a plugin whose manifest "
                "declares the 'database' permission (§17.8, D-G3)"
            )
        if "database" not in plugin.manifest.capabilities.permissions:
            raise PluginRefusedError(
                f"plugin {plugin.manifest.name!r} called host.db() without declaring the "
                "'database' permission in its tamtree-plugin.toml — undeclared capability, "
                "refused. `database` is a self-host / verified-image mechanism (§17.8, D-G3)"
            )


def _caller_module(depth: int = 2) -> str:
    """The `__name__` of the first frame outside this module.

    `depth` starts past `_caller_module` and its caller (`db`); the loop then
    skips any further frames belonging to this module, so an internal
    refactor cannot silently start attributing the call to the wrong package.
    """
    frame = sys._getframe(depth)
    while frame is not None and frame.f_globals.get("__name__") in _TRANSPARENT_MODULES:
        frame = frame.f_back  # type: ignore[assignment]
    return str(frame.f_globals.get("__name__", "")) if frame is not None else ""
