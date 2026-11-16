"""`KnowledgeProvider` — a knowledge base whose storage and retrieval live outside Tamtree (2.14.0).

ADR D1 (knowledge-plugins): custom knowledge lives only in a store the customer
brings. A knowledge base names its *backing*, and there are two:

- `vector_store` — Tamtree ingests into a vector-DB connection the workspace
  configured, and searches it through `VectorStoreAdapter`. Core wraps that
  connection as a `KnowledgeProvider` too, so the retrieval engine sees one
  interface whichever backing a KB has.
- `provider` — a `KnowledgeProvider` owns storage and retrieval outright: a
  managed RAG service (Bedrock Knowledge Bases, Vertex RAG, Vectara), a graph
  service, the customer's own HTTP endpoint. Registered under
  `tamtree.knowledge_providers`.

The required surface is one call, `search`. Everything else a provider might do
— take documents from Studio, sync its own sources, delete, report health — is a
separate optional Protocol asked for with `isinstance`, for the reason
`NeighborSearchable` records in `vectorstore.py`: the registry refuses anything
failing a family's `runtime_checkable` Protocol, so every member added there
later would reject every installed provider at boot. `capabilities` is the
*declared* half of the same information, for Studio to read without probing.

Tenant scoping is by construction, as for vector stores: every call names
`workspace_id` and `kb_id`, and a provider that ignores them fails the
contract kit's isolation test.
"""

from __future__ import annotations

from typing import Any, ClassVar, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from tamtree_plugin_sdk.retrieval import RetrievalPayload

__all__ = [
    "Deletable",
    "HealthCheckable",
    "IngestDocument",
    "IngestOutcome",
    "Ingestable",
    "KnowledgeProvider",
    "KnowledgeProviderError",
    "ProviderCapabilities",
    "ProviderConfigurable",
    "ProviderHealth",
    "RetrievalRequest",
    "StoreUnavailableError",
    "SyncStatus",
    "Syncable",
]


class RetrievalRequest(BaseModel):
    """One search, after the KB's defaults were merged with the caller's.

    `variants` are extra phrasings of `query` from a query transform (multi-query,
    HyDE); a provider that cannot use them searches `query` alone. `principal` is
    the end user the run acts for, passed only to a provider that declares `acl`,
    so it can return what that user may see.

    `provider_options` is opaque to core and belongs to the provider: a vector
    store's mode and alpha, a managed service's own knobs. It is the KB's
    `provider_config` search defaults with the caller's per-call options over
    them, and a provider validates it rather than trusting it.
    """

    model_config = ConfigDict(frozen=True)

    workspace_id: str
    kb_id: str
    query: str
    variants: list[str] = Field(default_factory=list)
    k: int = 5
    filters: dict[str, Any] = Field(default_factory=dict)
    threshold: float | None = None
    principal: str | None = None
    provider_options: dict[str, Any] = Field(default_factory=dict)


class ProviderCapabilities(BaseModel):
    """What a provider declares it can do. Read by Studio and the engine; never
    inferred from the provider's name, so it holds for providers that do not
    exist yet.

    A declared capability should match an implemented optional Protocol where
    one exists (`ingest` ↔ `Ingestable`, `sync` ↔ `Syncable`); the contract kit
    checks that it does.
    """

    #: Fuses lexical and semantic scoring itself.
    hybrid: bool = False
    #: Re-ranks its own results, so the engine's re-ranker is not stacked on top.
    rerank: bool = False
    #: Honours `RetrievalRequest.filters`.
    filters: bool = False
    #: Honours `RetrievalRequest.principal` (permission-aware retrieval).
    acl: bool = False
    #: Takes documents from Tamtree (`Ingestable`); Studio then offers its upload
    #: and URL screens for the KB (O5).
    ingest: bool = False
    #: Pulls from its own sources on demand (`Syncable`).
    sync: bool = False
    #: Returns figures and page images, carried on `Citation.image_ref`.
    multimodal: bool = False
    #: Can write an answer from what it retrieved. Declared now so Studio can
    #: show it; no core path asks for one yet.
    answer_synthesis: bool = False


class KnowledgeProviderError(Exception):
    """Base for the errors a provider raises on purpose. Anything else a
    provider raises is a bug in the provider, and is reported as one."""


class StoreUnavailableError(KnowledgeProviderError):
    """The store could not be reached, and the caller may try again.

    ADR D1, decision 7: there is no local copy to fall back to, so an
    unreachable store is this error and never an empty result — an agent told
    "nothing matched" would answer from nothing, where one told "the knowledge
    store is unreachable" can say so. `target` names the connection or provider
    so the message points at what to fix.
    """

    retryable: ClassVar[bool] = True

    def __init__(self, target: str, detail: str = "") -> None:
        self.target = target
        self.detail = detail
        message = f"knowledge store {target!r} is unreachable"
        super().__init__(f"{message}: {detail}" if detail else message)


@runtime_checkable
class KnowledgeProvider(Protocol):
    """Search a knowledge base that a provider owns. Registered under
    `tamtree.knowledge_providers`.

    Contract (enforced by `KnowledgeProviderContract`):

    - `search` returns at most `request.k` hits, best first, and scopes every
      read by `(workspace_id, kb_id)`.
    - A KB with nothing in it, or a query that matches nothing, is an empty
      `RetrievalPayload`. An unreachable store is `StoreUnavailableError`.
    - `chunk_ids` is the ids of `chunks`, in order: the groundedness judge and
      the run record both read it.
    - All HTTP goes through `host.http()`, so the egress policy applies.
    """

    name: ClassVar[str]
    capabilities: ProviderCapabilities

    async def search(self, request: RetrievalRequest) -> RetrievalPayload: ...


@runtime_checkable
class ProviderConfigurable(Protocol):
    """Optional: build an instance bound to one knowledge base's configuration.

    The provider registered at boot is one object; a KB names its endpoint,
    index and credential in `provider_config`. This hands back an instance
    bound to them — a *new* instance, never a mutated one, because one process
    serves every workspace. Mirrors `ConnectionConfigurable` for vector stores.

    `credential` is the decrypted §7 secret the KB binds, or `{}`.
    """

    def for_config(
        self, *, config: dict[str, Any], credential: dict[str, str]
    ) -> KnowledgeProvider: ...


class IngestDocument(BaseModel):
    """One document Tamtree hands a provider to index.

    The raw bytes, not Tamtree's parse of them: a provider that ingests owns its
    own parsing and chunking, and handing it text would throw away the layout it
    exists to read. `document_id` is Tamtree's `kb_documents.id`; a provider
    that assigns its own id returns it on `IngestOutcome`.
    """

    model_config = ConfigDict(frozen=True)

    document_id: str
    title: str = ""
    uri: str = ""
    mime_type: str = "application/octet-stream"
    content: bytes
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestOutcome(BaseModel):
    """What happened to one `IngestDocument`. `error` set means it failed and
    the others may still have succeeded — one bad file never fails a batch."""

    document_id: str
    provider_doc_id: str = ""
    chunk_count: int | None = None
    error: str | None = None


@runtime_checkable
class Ingestable(Protocol):
    """Optional: take documents from Tamtree (`capabilities.ingest`)."""

    async def ingest(
        self, workspace_id: str, kb_id: str, docs: list[IngestDocument]
    ) -> list[IngestOutcome]: ...


class SyncStatus(BaseModel):
    state: Literal["idle", "running", "succeeded", "failed"] = "idle"
    last_synced_at: str | None = None  # ISO 8601
    document_count: int | None = None
    error: str | None = None


@runtime_checkable
class Syncable(Protocol):
    """Optional: pull from the provider's own sources (`capabilities.sync`).

    `sync` starts a sync and returns at once; `sync_status` is polled. A managed
    service's ingestion job is minutes long, and a call that waited for it would
    hold a request open for all of them.
    """

    async def sync(self, workspace_id: str, kb_id: str) -> SyncStatus: ...

    async def sync_status(self, workspace_id: str, kb_id: str) -> SyncStatus: ...


@runtime_checkable
class Deletable(Protocol):
    """Optional: delete documents from the provider's store.

    Privacy erase goes through this. A provider without it cannot be erased
    from by Tamtree, and erase reports that rather than claiming success.
    """

    async def delete(self, workspace_id: str, kb_id: str, doc_ids: list[str]) -> None: ...


class ProviderHealth(BaseModel):
    ok: bool
    detail: str = ""
    latency_ms: float | None = None


@runtime_checkable
class HealthCheckable(Protocol):
    """Optional: a cheap probe that the store is reachable and the credential
    works. Must not search: a health check that costs a query is one nobody
    can afford to run often."""

    async def health(self) -> ProviderHealth: ...
