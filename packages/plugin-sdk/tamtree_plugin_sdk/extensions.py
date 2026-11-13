"""§17.8 Extension-family protocols — every swappable capability is a Protocol here.

`GuardrailContext` and `IngestContext` are referenced by the spec but defined
here (spec-silent shapes; recorded in ROADMAP session notes).
"""

from collections.abc import AsyncIterator, Mapping
from typing import Any, ClassVar, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from tamtree_plugin_sdk.http_client import SafeHttpClient


class GuardrailContext(BaseModel):
    """Context handed to detectors for one check pass.

    `judge` is the LLM-as-judge seam (P7.1): an async callable
    `(system_prompt, user_prompt) -> completion_text` the runtime builds from
    the workspace's `guardrail_model_profile`. Judge detectors that find no
    judge wired must fail open (allow + warning detail), never crash — the
    runner records the miss as a detector error. Excluded from serialization:
    it never crosses an activity boundary."""

    workspace_id: str
    direction: Literal["in", "out"]
    run_id: str | None = None
    step_id: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    judge: Any | None = Field(default=None, exclude=True)


class DetectorVerdict(BaseModel):
    action: Literal["allow", "redact", "block", "regenerate", "escalate_to_human"]
    detail: str | None = None
    redacted_text: str | None = None  # when action == "redact"
    confidence: float = 1.0


@runtime_checkable
class GuardrailDetector(Protocol):
    name: ClassVar[str]  # "pii", "injection", "policy_compliance", ...
    passes: ClassVar[frozenset[Literal["in", "out"]]]

    async def check(self, text: str, ctx: GuardrailContext) -> DetectorVerdict: ...


class JudgeScore(BaseModel):
    score: float  # 1-5
    rationale: str


@runtime_checkable
class EvalJudge(Protocol):
    name: ClassVar[str]

    async def score(
        self, rubric: str, input: str, output: str, context: dict[str, Any]
    ) -> JudgeScore: ...


@runtime_checkable
class TelemetryExporter(Protocol):
    """OB-D3: where a run's OpenTelemetry spans go.

    `build` returns an OpenTelemetry `SpanExporter`. The return type is `Any`
    on purpose — the SDK stays dependency-light and never imports
    `opentelemetry`, while any plugin shipping an exporter necessarily depends
    on it already. `settings` is the operator's environment as a plain mapping,
    so an exporter reads its own configuration (endpoint, headers, auth) the
    same way the built-in OTLP exporter reads the standard `OTEL_*` variables.

    Selected by name through `OTEL_TRACES_EXPORTER`, and built only when the
    operator names one: with nothing configured no span leaves the box (D7).
    `build` should not raise for a recoverable reason — a misconfigured
    exporter disables tracing, it never stops a process from booting.
    """

    name: ClassVar[str]

    def build(self, settings: Mapping[str, Any]) -> Any: ...


class MemoryRecord(BaseModel):
    id: str
    scope: Literal["user", "entity", "agent"]
    scope_key: str
    text: str
    embedding: list[float] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class MemoryStore(Protocol):
    async def write(self, workspace_id: str, record: MemoryRecord) -> None: ...

    async def recall(
        self,
        workspace_id: str,
        scope: str,
        scope_key: str,
        query_embedding: list[float],
        k: int,
    ) -> list[MemoryRecord]: ...

    async def erase(self, workspace_id: str, *, scope_key: str | None = None) -> None: ...


@runtime_checkable
class TextRecallable(Protocol):
    """Optional: a `MemoryStore` that owns extraction and embedding (2.14.0).

    A memory service (Mem0, Zep) decides for itself what is worth remembering
    and how to find it again. Such a store is handed the *text* — a finished
    conversation's transcript to learn from, this turn's question to recall
    against — instead of facts Tamtree extracted and vectors Tamtree embedded.
    The harness asks for it with `isinstance` and prefers it when present; a
    store without it (the pgvector default) is used exactly as before.

    Optional for the reason `NeighborSearchable` is: `MemoryStore` is
    `runtime_checkable`, so a new member there would refuse every installed
    store at boot.
    """

    async def recall_text(
        self, workspace_id: str, scope: str, scope_key: str, query: str, k: int
    ) -> list[MemoryRecord]:
        """Up to `k` memories for `scope`/`scope_key` relevant to `query`."""
        ...

    async def write_text(
        self,
        workspace_id: str,
        *,
        scope: str,
        scope_key: str,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Learn from `text` — a conversation transcript — for `scope_key`."""
        ...


class SourceDocument(BaseModel):
    """One document a knowledge source produces — fetched, or merely discovered.

    Two shapes, distinguished by `content_ref`:

    - **Fetched** (`content_ref` set) — the bytes are in the object store. This is
      what `fetch()` must yield, because the ingest pipeline parses and chunks
      them immediately.
    - **Discovered** (`content_ref` `None`) — the source knows the document
      *exists* but has not read it. Only `emit_child` accepts this: the child row
      lands `pending` and a later per-child ingest does the fetching.

    The discovered shape is what makes enumeration-without-download expressible
    (I1). A crawl lists URLs from a sitemap, a glob walk lists paths, a bucket
    listing yields keys — in each case the point is to *not* fetch yet, and
    requiring content here forced a choice between downloading everything to
    enumerate it and writing `kb_documents` directly.
    """

    uri: str
    mime_type: str
    # `None` means "discovered, not yet fetched" — never "fetched and the bytes
    # went missing". The two must stay distinguishable: the server records the
    # key's *absence* rather than a null, so a discovery row cannot be misread as
    # a broken fetch by the progress UI or by retry logic.
    content_ref: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    # Which registered `KnowledgeSource` ingests this child later. `None` leaves
    # the platform's internal marker in place, which is right for a child whose
    # bytes are already stored and wrong for a discovered one — dispatch keys on
    # this, so a discovered child with no kind would be unroutable.
    source_kind: str | None = None
    # What that later ingest will need: DOM selectors for a crawled page, an
    # object key and ETag for a bucket entry, a file id for a Drive export. The
    # platform merges its own keys over this rather than replacing it.
    source_config: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class IngestContext(Protocol):
    """What the platform hands a knowledge source during ingestion (v2, D-G8).

    v1 was `{workspace_id, kb_id, put_object}` — object-store access and nothing
    else. That is why every credential-bearing or discovery-shaped source had to
    be written *inside* `packages/server`, reaching past this contract to the
    server's internals: an S3 source needs a credential, a Drive source needs a
    credential and OAuth refresh, a crawl needs to create child documents, and a
    long fetch needs to say where it has got to. None of it was reachable.

    The four additions below close that. They are additive for the *source* side
    (BC-A): a source written against v1 calls none of them and is unaffected, and
    `upload` / `url` produce byte-identical output. They are **not** optional on
    the *context* side — a context that provides only `put_object` no longer
    satisfies this Protocol, which is the honest reading: the contract is what a
    source may rely on, and a source may now rely on all five.
    """

    workspace_id: str
    kb_id: str

    async def put_object(self, data: bytes, mime_type: str) -> str: ...  # returns content_ref

    async def credential(self, credential_id: str) -> dict[str, str]:
        """Decrypt one of this workspace's credentials.

        **No `workspace_id` argument, deliberately.** The context is already
        workspace-scoped, and taking one would invite a source to pass someone
        else's; enforcement stays with `HostServices.credential` (BC-D). Raises
        `KeyError` when there is no such credential here — a cross-workspace id
        is indistinguishable from a missing one."""
        ...

    def http(self) -> SafeHttpClient:
        """The egress-policed client (SEC-C1/C2).

        A source that prefers a vendor SDK (boto3, google-api-python-client) may
        use one and rely on credential gating as the control — but an SDK client
        **bypasses egress policy**, so that choice belongs in the plugin's
        declared `egress_allowlist`, not in a comment."""
        ...

    async def report_stage(self, stage: str) -> None:
        """Record how far a long fetch has got, for live progress.

        Best-effort **by contract**: a failure here never fails an ingest. A
        source that has already downloaded 40 GB must not lose it because a
        progress write lost a race."""
        ...

    async def emit_child(self, doc: SourceDocument) -> str:
        """Emit a child document under the one being ingested; returns its id.

        The discovery pattern — one parent document, one child per remote object
        — as a contract rather than something each source reimplements against
        the server's tables. Keying, dedupe and status rows are the platform's;
        the source just yields. Idempotent on `doc.uri` within the parent, so
        re-discovery updates rather than duplicates. Pruning is **not** here: only
        the source knows what "disappeared" means for its vendor.

        `doc` may be **discovered rather than fetched** — `content_ref` `None`
        (I1). Then `source_kind` says which registered source ingests it later and
        `source_config` carries what that ingest needs; a discovered child with no
        `source_kind` is refused, because dispatch keys on it and the row would be
        unroutable.

        **Not best-effort**, unlike `report_stage`: a dropped progress write costs
        nothing, a dropped child is lost data. This returns an id and may raise."""
        ...

    def warn(self, message: str) -> None:
        """Record an advisory note about *this* ingest, for the user to read.

        For the case a source can neither serve nor honestly fail: it did the
        work, but not entirely the way it was asked to. A glob walk that skipped
        four files resolving outside the allowed roots, a bucket listing that
        passed over an archived object, a page whose content selector matched
        nothing — in each the document ends `ready` and searchable, and saying
        nothing would leave the user believing they indexed something they did
        not.

        Distinct from raising, which means "there is no usable content here",
        and from `report_stage`, which is transient. Messages land on the
        document's `warning` field, rewritten every ingest, so a cause that has
        since been fixed stops being reported instead of accumulating.

        Synchronous and non-raising by contract: a source may call it anywhere in
        its walk without an await point or a try block, which is what keeps it
        usable in the middle of a loop already doing the real work."""
        ...


@runtime_checkable
class KnowledgeSource(Protocol):
    kind: ClassVar[str]  # "upload" | "url" | plugin-defined

    async def fetch(
        self, config: dict[str, Any], ctx: IngestContext
    ) -> AsyncIterator[SourceDocument]: ...


class SkillDocument(BaseModel):
    name: str
    content_md: str
    source_ref: str | None = None
    # The upstream revision this document was read at (a git commit SHA for the
    # `git` source). Optional and best-effort: a source that cannot name one
    # leaves it None and the importer records "imported before update tracking"
    # rather than failing the fetch (CONTRACTS_VERSION 1.24.0).
    source_commit: str | None = None


@runtime_checkable
class SkillSource(Protocol):
    kind: ClassVar[str]  # "inline" | "git" | plugin-defined

    # All fetched skills enter scan_status=pending quarantine (WS3) — the
    # source cannot bypass it.
    async def fetch(self, config: dict[str, Any]) -> list[SkillDocument]: ...


@runtime_checkable
class CredentialProvider(Protocol):
    # v1 default: EnvelopeEncryptionProvider (§7). Vault / External Secrets
    # register via entry point. Missing credential ⇒ KeyError (contract-tested).
    # `run_id` keys the SEC-H1 decrypt-access audit trail when the fetch
    # happens on behalf of a run; providers must accept (and may ignore) it.
    async def get(
        self, workspace_id: str, credential_id: str, *, run_id: str | None = None
    ) -> dict[str, str]: ...

    async def put(self, workspace_id: str, credential_id: str, data: dict[str, str]) -> None: ...

    async def delete(self, workspace_id: str, credential_id: str) -> None: ...

    # Optional, not part of the protocol (2.5.0): `async def refresh(
    # workspace_id, credential_id, *, rejected, run_id=None) -> dict | None`
    # backs `ExecutionContext.refresh_credential`. A provider without it — one
    # that cannot write tokens back — makes every refusal a reconnect.
