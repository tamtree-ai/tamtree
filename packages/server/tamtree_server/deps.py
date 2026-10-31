"""The dependencies every HTTP surface reads off `app.state.v1` (MO7).

Split out of `v1` so the webhook can take its engine, Temporal client, event
stream and object store without importing the `/v1` surface (and, through it,
the MCP server and uvicorn). `v1` and `studio` re-export what used to live in
them (D7): `V1Deps`, and `studio._tx` as `workspace_tx`.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_engine import ObjectStore
from tamtree_kernel import PluginRegistry
from temporalio.client import Client as TemporalClient

from tamtree_server.api_errors import ApiError
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.events import RunEventStream

__all__ = ["IngressDepsDep", "V1Deps", "base_deps", "workspace_tx"]


@dataclass
class V1Deps:
    """Composed at boot (lifespan) or injected by tests. `db` must connect
    as a role holding the §10.1 grants these routes need (flows/runs)."""

    db: AsyncEngine
    registry: PluginRegistry
    workspace_id: str
    temporal: TemporalClient | None = None
    # The §6.10 shape, not the Redis class: OB-T1's `PersistentRunEventSink`
    # wraps the transport to also persist, and drops in here unchanged.
    events: RunEventStream | None = None
    object_store: ObjectStore | None = None  # draft-run snapshots + output reads (P2.6)
    crypto: EnvelopeCrypto | None = None  # credential envelope crypto (P4.1, §7)
    temporal_system: TemporalClient | None = None  # tamtree-system ns (KB ingest, P6.1)
    # D-E8 (T3.2b): the owner connection, and *only* when the deployment set
    # `TAMTREE_SHOW_ERROR_DETAILS` — the one path by which a request can reach
    # an `error_reports` traceback. `db` never can (no runtime role holds SELECT
    # on that table), so with the flag off this stays `None` and "the API
    # cannot serve a traceback" is a property of the wiring rather than of
    # every route remembering not to.
    error_details_db: AsyncEngine | None = None


def base_deps(request: Request) -> V1Deps:
    deps = getattr(request.app.state, "v1", None)
    if not isinstance(deps, V1Deps):
        raise ApiError(500, "internal", "v1 API dependencies are not initialized")
    return deps


#: The deps of an unauthenticated ingress route (a webhook, a resume URL), with
#: no `/v1` key gate: its credential is a signature or a token in the URL. On
#: such a route `v1.DepsDep` resolves to exactly this (its key gate yields
#: nothing off `/v1`), so the webhook app can serve these routes without `v1`.
IngressDepsDep = Annotated[V1Deps, Depends(base_deps)]


@asynccontextmanager
async def workspace_tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    """One transaction carrying the session workspace's RLS context."""
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn
