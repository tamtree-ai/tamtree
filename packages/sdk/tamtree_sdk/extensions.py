"""§17.8 Extension-family protocols — every swappable capability is a Protocol here.

`GuardrailContext` and `IngestContext` are referenced by the spec but defined
here (spec-silent shapes; recorded in ROADMAP session notes).
"""

from collections.abc import AsyncIterator
from typing import Any, ClassVar, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from tamtree_sdk.http_client import SafeHttpClient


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


class SourceDocument(BaseModel):
    uri: str
    mime_type: str
    content_ref: str  # object-store key
    metadata: dict[str, Any] = Field(default_factory=dict)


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
        the server's tables. Keying, dedupe, status rows and pruning are the
        platform's; the source just yields. Idempotent on `doc.uri` within the
        parent, so a re-fetch updates rather than duplicates."""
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


@runtime_checkable
class IdempotencyStore(Protocol):
    # v1 default: Postgres (idempotency_keys table, §10.2 — RLS'd; TD2/A2).
    # Redis is permitted only as a read-through cache in front of it.
    async def get(self, key: str) -> dict[str, Any] | None: ...

    async def put(self, key: str, result: dict[str, Any], ttl_s: int) -> None: ...
