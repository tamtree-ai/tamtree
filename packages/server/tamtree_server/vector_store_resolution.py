"""Which adapter a knowledge base's vectors live in (D-K12), without the router.

Split out of `vector_store_connections` (MO7). The router imports FastAPI, auth
and `/v1`, and `v1` brings the MCP server and uvicorn with it, so every worker
that searched or ingested a knowledge base paid ~80 MB for an HTTP surface it
never serves. The worker needs only what is here: read a connection row and bind
its adapter. `vector_store_connections` re-exports both names (D7).
"""

import json
import time
from collections import OrderedDict
from typing import Any, ClassVar

from sqlalchemy import text
from tamtree_plugin_sdk.knowledge_provider import KnowledgeProviderError
from tamtree_plugin_sdk.vectorstore import ConnectionConfigurable, VectorStoreAdapter

from tamtree_server.store_egress import guard_store_params
from tamtree_server.vectorstores import UnknownVectorStoreError, resolve_adapter

__all__ = [
    "CONNECTION_SELECT",
    "ConnectionMisconfiguredError",
    "adapter_for_connection",
    "connection_params",
    "forget_bound_adapters",
    "resolve_kb_adapter",
]


class ConnectionMisconfiguredError(KnowledgeProviderError):
    """3.6: the store refused the connection's own settings when binding it
    (`for_connection` raised): a credential the chosen auth mode needs is
    missing, a value is out of range. A fact about the saved connection, so
    the API answers 422 with the store's sentence, not a 500 or a 502."""

    retryable: ClassVar[bool] = False


#: 3.6: bound adapters, by workspace, connection and the row's `updated_at`,
#: for `_BOUND_TTL_S`. Binding decrypts the connection's credential, which a
#: search used to do every time. A PATCH moves `updated_at`, so an edited
#: connection is bound afresh at once; a rotated *credential* is picked up
#: within the TTL. Bounded, oldest out.
_BOUND: OrderedDict[tuple[str, str, str], tuple[float, VectorStoreAdapter]] = OrderedDict()
_BOUND_TTL_S = 60.0
_BOUND_MAX = 256


def forget_bound_adapters() -> None:
    """Drop every cached binding (tests; a deliberate credential rotation)."""
    _BOUND.clear()


CONNECTION_SELECT = (
    "SELECT id, name, provider, credential_id, params, created_at, updated_at"
    " FROM vector_store_connections"
)


def connection_params(row: Any) -> dict[str, Any]:
    """A connection row's `params`, which a driver may hand back as JSON text."""
    params = row.params
    if isinstance(params, str):
        params = json.loads(params or "{}")
    return dict(params or {})


async def adapter_for_connection(
    deps_registry: Any,
    *,
    provider: str,
    params: dict[str, Any],
    credential: dict[str, str],
) -> VectorStoreAdapter:
    """The adapter instance bound to one connection's configuration.

    Split from `validate_connection` because they run in different places and at
    different times: validation is a write-path concern in the API, this is a
    read/ingest-path concern in the worker, and the worker must not re-refuse a
    connection that was valid when it was saved — a plugin uninstalled since is
    an operational failure, not a validation error.
    """
    adapter = resolve_adapter(deps_registry, provider)
    if not isinstance(adapter, ConnectionConfigurable):
        raise UnknownVectorStoreError(provider, sorted(deps_registry.vector_stores()))
    # 3.1: also at use, so a connection saved before the guard existed, or a
    # host that now resolves somewhere else, is caught. Unlike an uninstalled
    # plugin this is not operational: it is the policy saying no, and it raises
    # `EgressPolicyError`, which a run reports as `workflow.egress_blocked`.
    await guard_store_params(params)
    try:
        return adapter.for_connection(params=params, credential=credential)
    except (ValueError, KnowledgeProviderError) as error:
        raise ConnectionMisconfiguredError(
            f"This connection's settings don't work for {provider}: {error}"
        ) from error


async def resolve_kb_adapter(
    conn: Any,
    registry: Any,
    *,
    workspace_id: str,
    vector_store: str,
    connection_id: str | None,
) -> VectorStoreAdapter:
    """The adapter a knowledge base's vectors live in: its connection's (D-K12).

    knowledge-plugins A6 (ADR D1): every vector-store KB names a connection, which
    the `knowledge_bases_backing_complete` CHECK enforces, so there is no
    fallback to the `vector_store` column or an instance-wide store. A KB with no
    connection here is unbound, and is refused rather than written somewhere
    nobody chose.

    The credential is decrypted through `registry.host`, which is the only place
    that may (BC-D). A host that is absent — an ephemeral registry in a test —
    gives an empty credential rather than failing: an adapter that needs one
    will say so far more clearly than a `NoneType` here would.

    Takes an open connection rather than an engine because both call sites
    already hold one with the tenant GUC set, and opening a second would read
    the row outside the transaction that decided to.
    """
    if not connection_id:
        raise UnknownVectorStoreError(vector_store or "(none)", sorted(registry.vector_stores()))
    row = (
        await conn.execute(text(f"{CONNECTION_SELECT} WHERE id = :id"), {"id": connection_id})
    ).first()
    if row is None:
        # The FK makes this unreachable through the API; it is reachable through
        # a hand-edited row, and a clear error beats an AttributeError.
        raise UnknownVectorStoreError(vector_store, sorted(registry.vector_stores()))
    key = (workspace_id, str(connection_id), str(row.updated_at))
    cached = _BOUND.get(key)
    if cached is not None and time.monotonic() - cached[0] < _BOUND_TTL_S:
        # The egress policy is asked every time all the same (3.1): where a
        # host resolves can change between two searches.
        await guard_store_params(connection_params(row))
        _BOUND.move_to_end(key)
        return cached[1]
    credential: dict[str, str] = {}
    if row.credential_id is not None and getattr(registry, "host", None) is not None:
        credential = await registry.host.credential(workspace_id, str(row.credential_id))
    bound = await adapter_for_connection(
        registry,
        provider=str(row.provider),
        params=connection_params(row),
        credential=credential,
    )
    _BOUND[key] = (time.monotonic(), bound)
    while len(_BOUND) > _BOUND_MAX:
        _BOUND.popitem(last=False)
    return bound
