"""The egress guard for vector-store connections (knowledge indexing 3.1).

A connection names a URL a store client will dial: Qdrant's `url`,
OpenSearch's endpoint, whatever an adapter's manifest declares. Before this, a
workspace member could save one pointing anywhere — a cloud metadata address,
another tenant's internal service — and Tamtree would connect to it on their
behalf, at save (the probe), at every search and at every ingest.

So the same SEC-C1 policy `SafeHttpClient` applies to a fetched URL applies
here, through `check_egress_host`: where private ranges are blocked (prod, by
default), a host that resolves into one is refused. A self-hosted store on a
private network is the ordinary case, though, so an **operator** allowlist —
`TAMTREE_VECTOR_STORE_PRIVATE_HOSTS` — lets named hosts through. Compose
defaults it to its own bundled services (`qdrant`, `opensearch`). Where private
ranges are allowed (dev), there is nothing to check.

Applied where a connection is saved or edited, where a candidate one is
probed, and where one is bound for use, so a connection saved before this, or
a name that now resolves somewhere else, is caught too. Refusals are
`EgressPolicyError`, which the run-error taxonomy already reads as
`workflow.egress_blocked`.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from urllib.parse import urlsplit

from tamtree_plugin_sdk.http_client import EgressPolicyError, check_egress_host

from tamtree_server.settings import Settings

__all__ = ["EgressPolicyError", "guard_store_params", "store_hosts"]

#: What an operator is told to do when a private store host is refused.
_HINT = (
    "It is a private address, which this deployment does not reach by default."
    " Ask your operator to add the host to TAMTREE_VECTOR_STORE_PRIVATE_HOSTS."
)


def store_hosts(params: dict[str, Any]) -> Iterator[tuple[str, int]]:
    """Every `(host, port)` a connection's params point at: any value, or list
    item, that is an http(s) URL. Read by shape rather than by key, so an
    adapter whose manifest calls it `endpoint` or `hosts` is covered too."""
    for value in params.values():
        for item in value if isinstance(value, list) else [value]:
            if not isinstance(item, str):
                continue
            parts = urlsplit(item.strip())
            if parts.scheme not in ("http", "https") or not parts.hostname:
                continue
            yield parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)


def _allowed(host: str, allowlist: list[str]) -> bool:
    host = host.lower().rstrip(".")
    return any(host == entry or host.endswith(f".{entry}") for entry in allowlist)


async def guard_store_params(params: dict[str, Any], *, settings: Settings | None = None) -> None:
    """Raise `EgressPolicyError` if any host these params name is one this
    deployment must not reach."""
    settings = settings if settings is not None else Settings()
    if not settings.egress_block_private_effective():
        return
    allowlist = settings.vector_store_private_hosts_effective()
    for host, port in store_hosts(params):
        if _allowed(host, allowlist):
            continue
        try:
            await check_egress_host(host, port, block_private=True)
        except EgressPolicyError as error:
            raise EgressPolicyError(f"{error}. {_HINT}") from error
