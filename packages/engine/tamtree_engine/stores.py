"""Activity-side seams for refs-not-payloads (§6.2): the object store where
node outputs live, the flow source `load_execution_plan` reads, and the
`emit_output` destination. Constructed at worker boot and carried on
`RuntimeContext` (§6.5).

The in-memory store backs tests and single-process dev; the S3/MinIO-backed
store and the Postgres-backed flow provider land with WS8/P1.8.
"""

from typing import Any, Protocol, runtime_checkable

from tamtree_sdk import FlowDefinition

__all__ = [
    "FlowProvider",
    "InMemoryObjectStore",
    "ObjectStore",
    "OutputDeliverer",
    "step_output_key",
]


def step_output_key(workspace_id: str, run_id: str, node_id: str) -> str:
    """Deterministic per-(run, node) key: at-least-once activity retries
    overwrite the same doc (idempotent writes keyed by run/step, §6.5)."""
    return f"ws/{workspace_id}/runs/{run_id}/steps/{node_id}/output.json"


@runtime_checkable
class ObjectStore(Protocol):
    async def put_json(self, key: str, value: Any) -> None: ...

    async def get_json(self, key: str) -> Any | None: ...  # None when absent

    async def put_bytes(self, key: str, data: bytes) -> None: ...

    async def get_bytes(self, key: str) -> bytes | None: ...


@runtime_checkable
class FlowProvider(Protocol):
    """Where `load_execution_plan` gets the flow snapshot (§6.5)."""

    async def load(self, flow_id: str, flow_version: int) -> FlowDefinition: ...


@runtime_checkable
class OutputDeliverer(Protocol):
    """`emit_output` destination (§6.5); honors the idempotency key so
    at-least-once delivery attempts collapse to one send."""

    async def deliver(self, run_id: str, idempotency_key: str, payload: Any) -> None: ...


class InMemoryObjectStore:
    def __init__(self) -> None:
        self._json: dict[str, Any] = {}
        self._bytes: dict[str, bytes] = {}

    async def put_json(self, key: str, value: Any) -> None:
        self._json[key] = value

    async def get_json(self, key: str) -> Any | None:
        return self._json.get(key)

    async def put_bytes(self, key: str, data: bytes) -> None:
        self._bytes[key] = data

    async def get_bytes(self, key: str) -> bytes | None:
        return self._bytes.get(key)
