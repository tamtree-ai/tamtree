"""The server's side of the application extension (`tamtree_kernel.application`).

One place answers "is an extension installed, and which": `application_extension()`
loads it once per process against this server's facade version and remembers
the answer. The API app, the worker and the CLI all ask here, so they cannot
disagree. Everything is a no-op when none is installed.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from tamtree_kernel.application import (
    ApplicationExtension,
    load_application_extension,
    validate_application_extension,
)
from tamtree_kernel.hooks import AuditEntry, AuditSink
from tamtree_kernel.registry import PluginRegistry

from tamtree_server.auth import WorkspaceDep
from tamtree_server.ext import EXT_VERSION

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncEngine
    from tamtree_engine.runtime import RuntimeContext

__all__ = [
    "EXTENSION_ROUTE_PREFIX",
    "EditionOut",
    "application_extension",
    "attach_to_worker",
    "boot_api_extension",
    "edition",
    "edition_router",
    "ensure_extension_schedules",
    "extension_routers",
    "override_application_extension",
]

logger = logging.getLogger(__name__)

#: Every extension route lives under here, outside the studio role matrix.
EXTENSION_ROUTE_PREFIX = "/api/x"
COMMUNITY_EDITION = "community"

_UNSET: Any = object()
_cached: Any = _UNSET


def application_extension() -> ApplicationExtension | None:
    """The installed extension, loaded once per process. Raises
    `ApplicationExtensionError` if one is installed and cannot be used."""
    global _cached
    if _cached is _UNSET:
        _cached = load_application_extension(host_version=EXT_VERSION)
    extension: ApplicationExtension | None = _cached
    return extension


def override_application_extension(extension: object | None) -> Callable[[], None]:
    """Install `extension` as this process's answer without an entry point, or
    `None` for "none installed". Returns the function that restores what was
    there. For tests; `tamtree_testkit` wraps it in a fixture."""
    global _cached
    previous = _cached
    _cached = (
        None
        if extension is None
        else validate_application_extension(extension, host_version=EXT_VERSION)
    )

    def restore() -> None:
        global _cached
        _cached = previous

    return restore


# -- the edition endpoint -----------------------------------------------------


class EditionOut(BaseModel):
    edition: str
    features: list[str]
    ext_version: str


def edition() -> EditionOut:
    """Which edition this instance runs and which features it turned on. With
    no extension: the community edition and no features."""
    extension = application_extension()
    if extension is None:
        return EditionOut(edition=COMMUNITY_EDITION, features=[], ext_version=EXT_VERSION)
    return EditionOut(
        edition=extension.edition,
        features=sorted(set(extension.features())),
        ext_version=EXT_VERSION,
    )


edition_router = APIRouter(prefix="/api")


@edition_router.get("/edition")
async def get_edition(_ctx: WorkspaceDep) -> dict[str, Any]:
    """Any signed-in member may ask; the editor uses it to show only what is
    installed. Outside the role matrix for the reason `/api/auth/me` is.

    Answers a plain object rather than declaring `EditionOut` as the response
    model: the `/v1` OpenAPI document shares its component list with this app,
    and a studio-only shape has no business in the published API contract."""
    return edition().model_dump()


# -- API boot -------------------------------------------------------------------


def extension_routers(
    gate: Callable[..., Awaitable[object]],
) -> list[tuple[APIRouter, str, list[Any]]]:
    """`(router, prefix, dependencies)` for each router the extension
    contributes, mounted under `/api/x/{name}` behind `gate`."""
    extension = application_extension()
    if extension is None:
        return []
    prefix = f"{EXTENSION_ROUTE_PREFIX}/{extension.name}"
    return [(router, prefix, [Depends(gate)]) for router in extension.routers()]


async def boot_api_extension(
    registry: PluginRegistry, engine: "AsyncEngine", settings: object, audit_sink: AuditSink
) -> None:
    """Hand the extension the registry after the server registered its own
    hooks, and record that it loaded where the plugin inventory is recorded."""
    extension = application_extension()
    if extension is None:
        return
    await extension.on_api_boot(registry, engine, settings)
    await _record_boot(audit_sink, extension, component="api")


async def ensure_extension_schedules(client: object) -> None:
    extension = application_extension()
    if extension is None:
        return
    try:
        await extension.ensure_schedules(client)
    except Exception as exc:  # a schedule is retried at the next boot, like the core's
        logger.warning("application extension %s: schedules not ensured: %s", extension.name, exc)


# -- worker boot ----------------------------------------------------------------


async def attach_to_worker(
    context: "RuntimeContext", engine: "AsyncEngine", settings: object
) -> "RuntimeContext":
    """Boot the extension in a worker process and return the context carrying
    its workflows and activities. The engine imports nothing from here: it only
    sees two more tuples on the context it already takes."""
    extension = application_extension()
    if extension is None:
        return context
    await extension.on_worker_boot(context.registry, engine, settings)
    namespace = context.settings.namespace
    await _record_boot(context.registry.audit_sink(), extension, component="worker")
    return replace(
        context,
        extra_workflows=tuple(extension.workflows(namespace)),
        extra_activities=tuple(extension.activities(namespace)),
    )


async def _record_boot(sink: AuditSink, extension: ApplicationExtension, *, component: str) -> None:
    logger.info(
        "application extension %s loaded (edition=%s, component=%s)",
        extension.name,
        extension.edition,
        component,
    )
    try:
        await sink.record(
            AuditEntry(
                action="application_extension.loaded",
                resource_type="application_extension",
                resource_id=extension.name,
                detail={
                    "component": component,
                    "edition": extension.edition,
                    "features": sorted(set(extension.features())),
                    "supports_ext_version": extension.ext_version,
                    "ext_version": EXT_VERSION,
                },
            )
        )
    except Exception as exc:  # the record is evidence, not a precondition of serving
        logger.warning("application extension %s: boot record failed: %s", extension.name, exc)
