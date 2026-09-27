"""§17.8's one application-only extension Protocol.

Only the application implements `IdempotencyStore` (v1: Postgres) and it has no
entry-point group, so it is kernel rather than plugin contract (D17). The
plugin families are in `tamtree_plugin_sdk.extensions`.
"""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class IdempotencyStore(Protocol):
    # v1 default: Postgres (idempotency_keys table, §10.2 — RLS'd; TD2/A2).
    # Redis is permitted only as a read-through cache in front of it.
    async def get(self, key: str) -> dict[str, Any] | None: ...

    async def put(self, key: str, result: dict[str, Any], ttl_s: int) -> None: ...
