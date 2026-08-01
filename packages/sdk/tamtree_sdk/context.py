"""§17.3 Execution context — what a programmatic node sees — and the Node protocol.

`ctx.http()` returns the SafeHttpClient (SEC-C1/C2): every node reaches the
network through this seam, so the SSRF policy carries everywhere. Raw `httpx`
for user-supplied URLs is prohibited anywhere in the tree (§19.4).
"""

import logging
from typing import TYPE_CHECKING, Any, ClassVar, Protocol, runtime_checkable

import httpx

from tamtree_sdk.assets import AssetStore
from tamtree_sdk.items import BinaryRef, Item
from tamtree_sdk.manifest import NodeManifest
from tamtree_sdk.retrieval import Retriever

if TYPE_CHECKING:
    from tamtree_sdk.events import RunEvent


@runtime_checkable
class ExecutionContext(Protocol):
    run_id: str
    node_id: str
    workspace_id: str
    logger: logging.Logger

    def input_items(self, port: str = "main") -> list[Item]: ...

    def param(self, name: str, item: Item | None = None) -> Any: ...  # expression-resolved

    async def credential(self, type_: str) -> dict[str, str]: ...  # decrypted; redacted in logs

    def http(self) -> httpx.AsyncClient: ...  # SafeHttpClient in production (SEC-C1/C2)

    async def validate_egress(self, host: str, port: int = 0) -> None: ...

    # SEC-C1/C2 egress check for non-HTTP connectors (S3, Postgres): resolves
    # `host` and rejects private/loopback/metadata ranges under the same policy
    # `http()` applies to URLs. Raises EgressPolicyError when disallowed.

    async def put_binary(
        self, data: bytes, mime_type: str, file_name: str | None = None
    ) -> BinaryRef: ...

    async def get_binary(self, ref: BinaryRef) -> bytes: ...

    @property
    def assets(self) -> AssetStore: ...

    # P14 Phase 1: the workspace Asset Library (§17.3). `Save Asset` graduates
    # a run's bytes into a durable, listable object; `Load`/`List Asset` read
    # them back. Tenant-scoped by the engine — a node can never reach another
    # workspace's library.

    def knowledge(self) -> Retriever: ...

    # P2.1 (D-K10): the knowledge-retrieval seam the `knowledge_search` node
    # asks its question through. A method rather than a property, matching
    # `http()`, because a runtime without retrieval configured must fail loudly
    # at the call rather than at attribute access — a pipeline that quietly
    # retrieved nothing would look like an empty knowledge base. Tenant-scoped
    # by the implementation, so a node cannot reach another workspace's KB.

    async def emit_event(self, event: "RunEvent") -> None: ...

    def report_usage(
        self, *, tokens_in: int, tokens_out: int, provider: str = "", model: str = ""
    ) -> None: ...

    # P4.9 cost capture: nodes that call an LLM report token counts (and the
    # provider/model that priced them) so the engine writes the step's
    # `usage_ledger` row — usage must reach the ledger even when the event
    # stream is disabled, so it never rides `emit_event`.

    async def model_profile(self, name: str | None = None) -> dict[str, Any]: ...

    # One `model_profiles` row as a plain dict (id/name/provider/model/params/
    # api_key/is_default), decrypted key included; None = workspace default.
    # A dict (not a typed model) so the sdk stays free of the AI layer.

    async def model_route(
        self, *, tier: str | None = None, name: str | None = None
    ) -> list[dict[str, Any]]: ...

    # P6.6: the ordered model-profile candidates for one model call (cascade).
    # An explicit `name` pins one profile; a `tier` resolves its workspace
    # routing rule's ordered list; neither ⇒ the workspace default. Same dict
    # shape as `model_profile`. Raises if the resolver yields no candidate.


@runtime_checkable
class Node(Protocol):
    manifest: ClassVar[NodeManifest]

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]: ...  # port -> items
