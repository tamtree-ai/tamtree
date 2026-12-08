"""The application extension: one trusted, first-party package the application
loads at boot.

A plugin extends a *family* (nodes, tools, vector stores) through the plugin
SDK and is confined by its manifest. An application extension is a different
thing: it is installed by the operator beside the server, runs with the
server's own trust, and may do what the server itself does at boot — register
the application hooks, mount API routes, add worker workflows and
activities, keep scheduled jobs. It is how an edition of the product adds what
the core does not ship, without the core importing or naming it.

There is at most one. It is found through the entry-point group
`tamtree.application`, which is **not** a plugin family: no manifest, no
allow-list, no registrar. A plugin cannot reach `register_hook`; an application
extension is handed the full registry.

With none installed nothing changes: `load_application_extension` returns
`None` and every caller does what it did before this module existed.
"""

from __future__ import annotations

import importlib.metadata
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, Protocol, runtime_checkable

from tamtree_kernel.semver import satisfies

if TYPE_CHECKING:
    from fastapi import APIRouter
    from sqlalchemy.ext.asyncio import AsyncEngine

    from tamtree_kernel.registry import PluginRegistry

__all__ = [
    "APPLICATION_ENTRY_POINT_GROUP",
    "APPLICATION_EXTENSION_ENV",
    "ApplicationExtension",
    "ApplicationExtensionBase",
    "ApplicationExtensionError",
    "ExtensionAuthorization",
    "ExtensionMcpTool",
    "ExtensionMigrations",
    "ExtensionPermission",
    "ExtensionRoute",
    "load_application_extension",
    "validate_application_extension",
]

APPLICATION_ENTRY_POINT_GROUP = "tamtree.application"
#: Set to `off` to boot without the installed extension (diagnosis, rollback).
APPLICATION_EXTENSION_ENV = "TAMTREE_APPLICATION_EXTENSION"

_NAME = re.compile(r"^[a-z][a-z0-9-]{0,31}$")


class ApplicationExtensionError(RuntimeError):
    """The installed extension cannot be loaded. Boot refuses rather than
    running without something the operator installed on purpose."""


@dataclass(frozen=True)
class ExtensionMigrations:
    """Where an extension keeps its own database migrations.

    They are a separate Alembic environment with a separate version table, run
    after the core's, so the core's single migration chain is untouched.
    `requires_core` is the core revision the extension's tables build on.
    """

    script_location: Path
    version_table: str
    requires_core: str


@dataclass(frozen=True)
class ExtensionPermission:
    """A permission the extension adds to the core's catalogue.

    `kind` is `workspace` or `project`, as for the core's own: a grant on a
    project confers only `project`-kind permissions. With `min_role`, that
    fixed role and every role above it hold the permission; without it, only
    the extension's own policy can grant it. With `v1_scope`, it is also an
    API-key scope, which the extension's API routes (`api_routers()`) may
    declare and a key may be minted with."""

    name: str
    kind: Literal["workspace", "project"]
    area: str
    description: str
    min_role: str | None = None
    v1_scope: bool = False


@dataclass(frozen=True)
class ExtensionMcpTool:
    """One MCP tool the extension adds to `/v1/mcp` (facade 1.6): data
    describing one of its own API routes, never code. The core serves it as it
    serves its own tools, as one request through the full `/v1` stack with the
    caller's key, so the tool can do nothing its route cannot.

    `method` and `path` name a route from `api_routers()`, `path` relative to
    `/v1/x/{name}` as that route spells it (`/connectors/{connector_id}`), and
    `scope` is the scope that route declares. `name` starts with the
    extension's name and `_` (`ee_connectors_list`), so it never collides with
    a core tool. `input` is a pydantic model whose field names are the route's
    parameters: path parameters by name, then the query string for `GET` and
    `DELETE`, else the JSON body. `output`, when given, validates the route's
    JSON answer. The app refuses to start when a descriptor does not match a
    route, or names another scope."""

    name: str
    description: str
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
    path: str
    scope: str
    input: type
    output: type | None = None
    read_only: bool = False
    destructive: bool = False
    idempotent: bool = False
    #: Reaches beyond Tamtree (an outside service, a run).
    open_world: bool = False


@dataclass(frozen=True)
class ExtensionRoute:
    """The rule for one route the extension mounts. `path` is relative to the
    mount point (`/things/{thing_id}`); the server prefixes `/api/x/{name}`.
    `permission` is a catalogue name (the core's or the extension's own) or
    `"*member"` for any member. `wide` and `partial` mean what they mean on a
    core route row. `audited_by_handler` says the handler writes its own, richer
    audit row in the same transaction as the change; the core's audit sweep
    then skips that route's successes rather than writing a second row."""

    method: str
    path: str
    permission: str
    wide: bool = False
    partial: Literal["deny", "shared", "handler"] = "deny"
    audited_by_handler: bool = False


@dataclass(frozen=True)
class ExtensionAuthorization:
    """Everything the core's authorization needs to know about the extension,
    read once at app creation, before the catalogue closes.

    Every route the extension mounts needs a row: one without is refused, as
    an unlisted core route is. `path_params` classifies each path parameter of
    those routes as one of the core's resource types (`"flow"`, `"run"`, ...)
    or `None` (not a resource the core knows)."""

    permissions: tuple[ExtensionPermission, ...] = ()
    routes: tuple[ExtensionRoute, ...] = ()
    path_params: Mapping[str, str | None] = field(default_factory=dict)


@runtime_checkable
class ApplicationExtension(Protocol):
    """What the application calls on its extension. `ApplicationExtensionBase`
    supplies an empty default for every method."""

    #: URL-safe; the extension's routes mount under `/api/x/{name}`.
    name: str
    #: What the instance reports as its edition.
    edition: str
    #: The range of the server's extension facade version this build supports,
    #: as a caret requirement (`"^1.0"`).
    ext_version: str

    def features(self) -> list[str]:
        """The feature names this extension turns on, for the editor."""
        ...

    def routers(self) -> list[APIRouter]:
        """API routers, mounted under `/api/x/{name}` behind the extension
        authorisation gate (a signed-in session). Read once, when the app is
        created. Routes for API keys come from the optional `api_routers()`
        (see `ApplicationExtensionBase`)."""
        ...

    async def on_api_boot(
        self, registry: PluginRegistry, engine: AsyncEngine, settings: object
    ) -> None:
        """Called in the API process after the server registered its own
        hooks, so a hook registered here wins."""
        ...

    async def on_worker_boot(
        self, registry: PluginRegistry, engine: AsyncEngine, settings: object
    ) -> None:
        """Called in each worker process before it starts polling."""
        ...

    def workflows(self, namespace: str | None) -> list[type]:
        """Temporal workflows a worker on `namespace` also registers."""
        ...

    def activities(self, namespace: str | None) -> list[Callable[..., Any]]:
        """Temporal activities a worker on `namespace` also serves."""
        ...

    async def ensure_schedules(self, client: object) -> None:
        """Create or update this extension's schedules in the system
        namespace. Called at API boot with that namespace's client."""
        ...

    def authorization(self) -> ExtensionAuthorization:
        """The permissions it adds, the rule for each route it mounts and how
        their path parameters are classified. Read once in `create_app`, before
        the permission catalogue closes; a policy that grants the permissions
        is registered as the `authorization_policy` hook in `on_api_boot`."""
        ...

    def migrations(self) -> ExtensionMigrations | None:
        """Its own migrations, or `None` when it owns no tables."""
        ...

    async def nudge(self, kind: str, workspace_id: str) -> None:
        """A best-effort hint that something of `kind` changed in a workspace,
        so scheduled work can run now instead of at its next tick."""
        ...


class ApplicationExtensionBase:
    """Empty defaults. Subclass, set `name`, `edition` and `ext_version`, and
    override what the extension actually contributes."""

    name: str = ""
    edition: str = ""
    ext_version: str = ""

    def features(self) -> list[str]:
        return []

    def routers(self) -> list[APIRouter]:
        return []

    def api_routers(self) -> list[APIRouter]:
        """API routers, mounted under `/v1/x/{name}` behind the `/v1` API-key
        gate. Every route declares exactly one scope with
        `tamtree_server.ext.api.scope`, naming a core scope or one this
        extension registers with `v1_scope=True`; the app refuses to start
        otherwise. Read once, when the app is created. Facade 1.5; optional,
        so it is not on `ApplicationExtension`."""
        return []

    def mcp_tools(self) -> list[ExtensionMcpTool]:
        """MCP tools over the routes from `api_routers()`, served on `/v1/mcp`
        beside the core's (`ExtensionMcpTool`). Read when the app is created,
        and checked against those routes. Facade 1.6; optional, so it is not
        on `ApplicationExtension`."""
        return []

    async def on_api_boot(
        self, registry: PluginRegistry, engine: AsyncEngine, settings: object
    ) -> None:
        return None

    async def on_worker_boot(
        self, registry: PluginRegistry, engine: AsyncEngine, settings: object
    ) -> None:
        return None

    def workflows(self, namespace: str | None) -> list[type]:
        return []

    def activities(self, namespace: str | None) -> list[Callable[..., Any]]:
        return []

    async def ensure_schedules(self, client: object) -> None:
        return None

    def authorization(self) -> ExtensionAuthorization:
        return ExtensionAuthorization()

    def migrations(self) -> ExtensionMigrations | None:
        return None

    async def nudge(self, kind: str, workspace_id: str) -> None:
        return None


def _installed() -> Iterable[importlib.metadata.EntryPoint]:
    return importlib.metadata.entry_points().select(group=APPLICATION_ENTRY_POINT_GROUP)


def validate_application_extension(
    extension: object, *, host_version: str, source: str = "extension"
) -> ApplicationExtension:
    """Check a candidate against the protocol, the name rule and the facade
    version. Raises `ApplicationExtensionError` naming what is wrong."""
    if not isinstance(extension, ApplicationExtension):
        raise ApplicationExtensionError(
            f"{source} does not implement ApplicationExtension "
            "(subclass tamtree_kernel.application.ApplicationExtensionBase)"
        )
    if not _NAME.fullmatch(extension.name):
        raise ApplicationExtensionError(
            f"{source} has name {extension.name!r}; a name is lowercase letters, "
            "digits and hyphens, starts with a letter, and is at most 32 characters"
        )
    if not extension.edition:
        raise ApplicationExtensionError(f"{source} {extension.name!r} declares no edition")
    try:
        supported = satisfies(host_version, extension.ext_version)
    except ValueError as exc:
        raise ApplicationExtensionError(
            f"{source} {extension.name!r} declares ext_version {extension.ext_version!r}, "
            "which is not a version requirement"
        ) from exc
    if not supported:
        raise ApplicationExtensionError(
            f"{source} {extension.name!r} supports extension facade {extension.ext_version}; "
            f"this server provides {host_version}. Install the build of the extension "
            "made for this server version."
        )
    return extension


def load_application_extension(
    *,
    host_version: str,
    provider: Callable[[], Iterable[importlib.metadata.EntryPoint]] | None = None,
    environ: Mapping[str, str] | None = None,
) -> ApplicationExtension | None:
    """The installed application extension, or `None`.

    `host_version` is the server's extension facade version; an extension whose
    `ext_version` excludes it refuses to load, with both versions named. More
    than one installed extension refuses to load: the application is extended
    by one package, and silently picking one would hide the other.

    An entry point names either an instance or a zero-argument callable (a
    class) that returns one.
    """
    env = os.environ if environ is None else environ
    if env.get(APPLICATION_EXTENSION_ENV, "").strip().lower() == "off":
        return None
    entry_points = sorted((provider or _installed)(), key=lambda ep: (ep.name, ep.value))
    if not entry_points:
        return None
    if len(entry_points) > 1:
        listed = ", ".join(f"{ep.name} ({ep.value})" for ep in entry_points)
        raise ApplicationExtensionError(
            f"{len(entry_points)} application extensions are installed: {listed}. "
            f"Install one, or set {APPLICATION_EXTENSION_ENV}=off."
        )
    entry_point = entry_points[0]
    source = f"application extension {entry_point.name!r} ({entry_point.value})"
    try:
        loaded = entry_point.load()
    except Exception as exc:
        raise ApplicationExtensionError(f"{source} failed to import: {exc}") from exc
    candidate = loaded() if isinstance(loaded, type) else loaded
    return validate_application_extension(candidate, host_version=host_version, source=source)
