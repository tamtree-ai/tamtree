"""§17.13 `FunctionProvider` — calling a function in the *user's own* cloud.

The Cloud Function node (`tamtree.cloud_function`) calls code the user runs in
their own account: an AWS Lambda, a Cloud Run service, an Azure Function, or any
HTTPS endpoint. The provider owns the isolation boundary and the user owns the
bill, so none of the App Runtime's machinery applies. What a provider does own
is the part that differs per cloud: authenticating, listing functions, invoking
one, and reading a long job's status.

**Tier: code only.** The declarative answer for "call my endpoint" is not an
extension at all — it is an `https_function` *connection* on the built-in
`https` provider, which reaches Modal, Vercel, Workers or a customer API gateway
with no plugin. What is left for this family (SigV4, an STS token exchange,
Entra) is an auth protocol plus a control-plane client, and neither is
expressible as an `HttpOperationSpec`.

**What a provider is handed, and what it is not.** A `FunctionConnection`: the
decrypted connection fields, an egress-checked HTTP client, and — for keyless
clouds — a way to *ask* for a short-lived identity token by audience. A provider
never reads the credential store, never builds its own HTTP client, and never
sees a signing key. `FunctionProviderContract` checks the second of those.

**A function that ran and failed is a reply, not an exception.** The call was
billed and its logs are the only explanation the user gets, so
`FunctionReply(status="function_error")` carries them. The exceptions below are
for everything else — the call never ran, or ran into a platform limit — and
the node maps each to one kernel error code, which decides whether a retry is
offered.

The planning spec is the `2026-09-28-cloud-functions` subproject's `02-spec.md`
§2 and §3 until §17.13 is made normative.
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Any, ClassVar, Final, Literal, Protocol, runtime_checkable

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = [
    "SYNC_CEILING_S",
    "Accepted",
    "AwsCredentials",
    "EnvelopeBinary",
    "EnvelopeCallback",
    "EnvelopeDescribeRequest",
    "EnvelopeDescription",
    "EnvelopeError",
    "EnvelopeItem",
    "EnvelopeRequest",
    "EnvelopeResponse",
    "EnvelopeRun",
    "FunctionConnection",
    "FunctionError",
    "FunctionMisconfigured",
    "FunctionNotFound",
    "FunctionPage",
    "FunctionProvider",
    "FunctionRef",
    "FunctionReply",
    "FunctionReplyTooLarge",
    "FunctionRequestTooLarge",
    "FunctionSummary",
    "FunctionThrottled",
    "FunctionTimedOut",
    "FunctionTrustError",
    "FunctionUnreachable",
    "IdentityUnavailable",
    "Invocation",
    "PollHandle",
    "PollStatus",
    "ProviderLimits",
    "WaitMode",
]

#: No sync call waits longer than this, on any provider. AWS NAT gateways, VPC
#: endpoints and NLBs drop a TCP connection idle for 350 s, and a sync call is
#: idle for as long as the function runs, so anything longer is lost in silence
#: on a common network path. Longer jobs use callback or polling, which also
#: hold no worker slot. A provider's `sync_max_s` may lower this, never raise it.
SYNC_CEILING_S: Final = 300

WaitMode = Literal["result", "callback", "polling", "nothing"]


# -- what a provider lists and describes ---------------------------------------


class FunctionRef(BaseModel):
    """Which function. `name` is whatever the provider addresses it by — a
    Lambda name or ARN, a Cloud Run service, an Azure function, a URL path.
    Empty means the connection's own function, for a provider whose connection
    *is* one function (an HTTPS endpoint)."""

    model_config = ConfigDict(extra="forbid")

    name: str = ""
    region: str | None = None
    qualifier: str | None = None  # a Lambda version/alias, a revision tag


class FunctionSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: FunctionRef
    label: str
    description: str = ""
    runtime: str | None = None
    # The function's *own* configured timeout, when the provider reports one.
    # Save never depends on it (the customer's cloud may be unreachable); Test
    # and first run use it to warn that sync mode waits less than it may run.
    timeout_s: int | None = None
    memory_mb: int | None = None


class FunctionPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    functions: list[FunctionSummary]
    next_cursor: str | None = None


class ProviderLimits(BaseModel):
    """The ceilings save-time validation checks a step against."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    sync_max_s: int = Field(gt=0, le=SYNC_CEILING_S)
    request_max_bytes: int = Field(gt=0)  # inline request body
    reply_max_bytes: int = Field(gt=0)  # inline or streamed reply
    async_request_max_bytes: int | None = Field(default=None, gt=0)  # Lambda Event: 1 MB
    wait_modes: frozenset[WaitMode] = Field(min_length=1)
    # The regions a function may be addressed in, or `None` for a region-less
    # provider. A user-typed region is checked against this list and never
    # becomes part of a hostname on its own — that is what closes endpoint
    # injection without routing a cloud SDK through the egress client.
    regions: tuple[str, ...] | None = None

    @model_validator(mode="after")
    def _result_is_always_possible(self) -> "ProviderLimits":
        if "result" not in self.wait_modes:
            raise ValueError("every provider supports wait mode 'result'")
        return self


# -- one call ------------------------------------------------------------------


class Invocation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: bytes
    content_type: str = "application/json"
    # Stable across every retry of the same logical call (a lost reply, a
    # reported failure): the attempt number travels in the envelope instead.
    idempotency_key: str = Field(min_length=1)
    wait: WaitMode
    timeout_s: float = Field(gt=0, le=SYNC_CEILING_S)  # the sync read deadline
    test: bool = False


class FunctionReply(BaseModel):
    """The function ran. `status` says whether it succeeded on its own terms."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "function_error"]
    body: bytes  # already capped at `reply_max_bytes`
    content_type: str | None = None
    logs: list[str] = Field(default_factory=list)
    billed_ms: int | None = None
    function_error: str | None = None  # Lambda `FunctionError`, or a 5xx excerpt


class Accepted(BaseModel):
    """Invoked asynchronously. The reply arrives by callback, or never."""

    model_config = ConfigDict(extra="forbid")

    request_id: str | None = None
    # Advice for the person who owns the step, not an error: the call went.
    # A node shows these on the step (cloud-functions F2: Lambda's async
    # retries, §3.4). Additive in 2.1.0.
    warnings: list[str] = Field(default_factory=list)


class PollHandle(BaseModel):
    """Accepted with somewhere to ask: a 202 carrying a status URL."""

    model_config = ConfigDict(extra="forbid")

    status_url: str
    state: dict[str, Any] = Field(default_factory=dict)
    retry_after_s: float | None = None


class PollStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    done: bool
    reply: FunctionReply | None = None
    retry_after_s: float | None = None  # the provider's hint, honoured as a floor

    @model_validator(mode="after")
    def _done_carries_a_reply(self) -> "PollStatus":
        if self.done and self.reply is None:
            raise ValueError("a finished poll carries the reply")
        return self


# -- what a provider is handed -------------------------------------------------


class AwsCredentials(BaseModel):
    """Short-lived keys for one region, already exchanged by the host (an
    AssumeRole with the connection's ExternalId, or a web-identity exchange).
    A provider signs with these and never sees how they were obtained."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    access_key_id: str
    secret_access_key: str = Field(repr=False)
    session_token: str | None = Field(default=None, repr=False)
    expires_at: datetime | None = None


class IdentityUnavailable(Exception):
    """This connection has no keyless identity: the issuer is not built yet,
    not reachable from the clouds (a self-host behind a firewall), or the
    connection is not a federated one."""


class FunctionConnection(Protocol):
    """One connection, resolved for one call. Implemented by the host."""

    connection_id: str
    workspace_id: str
    credential_type: str

    @property
    def fields(self) -> Mapping[str, str]: ...  # decrypted; redacted in logs

    # SafeHttpClient in production (SEC-C1/C2). Host-owned and shared across
    # calls, exactly like `ExecutionContext.http()`: use it, never close it.
    def http(self) -> httpx.AsyncClient: ...

    async def validate_egress(self, host: str, port: int = 443) -> None: ...

    async def identity_token(self, audience: str) -> str: ...  # raises IdentityUnavailable

    async def aws_credentials(self, region: str) -> AwsCredentials: ...


# -- errors a provider raises --------------------------------------------------


class FunctionError(Exception):
    """Base for the call-never-ran and ran-into-a-limit cases. The message is
    the sentence the user reads — name the function, and what to change."""


class FunctionMisconfigured(FunctionError):
    """The step is set up in a way that cannot work — no region chosen, a URL
    that redirects, a result expected from an endpoint that only accepts.
    Never retried: the author must change the step or the connection."""


class FunctionThrottled(FunctionError):
    def __init__(self, message: str, *, retry_after_s: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_s = retry_after_s


class FunctionUnreachable(FunctionError):
    """DNS, connect, TLS, or an idle connection dropped mid-call."""


class FunctionTrustError(FunctionError):
    """Authentication or trust failed. `missing` names the permission or trust
    condition to add — the one thing that turns this from a dead end into a fix."""

    def __init__(self, message: str, *, missing: str) -> None:
        if not missing:
            raise ValueError("a trust error names what is missing")
        super().__init__(message)
        self.missing = missing


class FunctionNotFound(FunctionError):
    pass


class FunctionRequestTooLarge(FunctionError):
    """Raised **before** any network call: the size is known up front."""

    def __init__(self, message: str, *, limit: int) -> None:
        super().__init__(message)
        self.limit = limit


class FunctionReplyTooLarge(FunctionError):
    """Raised while reading, at the cap — an oversize reply is never buffered."""

    def __init__(self, message: str, *, limit: int) -> None:
        super().__init__(message)
        self.limit = limit


class FunctionTimedOut(FunctionError):
    """The sync deadline passed before the reply finished."""


# -- the Protocol --------------------------------------------------------------


@runtime_checkable
class FunctionProvider(Protocol):
    """Calls functions on one cloud. Registered under `tamtree.function_providers`.

    Contract (enforced by `FunctionProviderContract`):

    - `limits()` is honest and internally consistent — save-time validation
      trusts it, and a limit a provider cannot actually meet becomes a runtime
      failure on the user's bill.
    - `invoke` refuses an oversize body with `FunctionRequestTooLarge` before
      touching the network.
    - A function error is a `FunctionReply(status="function_error")`, never an
      exception.
    - `invoke(wait="callback")` returns `Accepted` or `PollHandle`, never a
      reply; `invoke(wait="polling")` returns a `PollHandle`.
    - All HTTP goes through `conn.http()`, so the SSRF/egress policy applies.

    An `ExtensionManifest` is declared as a plain class attribute and read
    reflectively (`extension_manifest_of`), not as a member of this Protocol.
    Deploying (Level 2) is a separate Protocol, so a provider that cannot deploy
    implements nothing it does not use.
    """

    name: ClassVar[str]  # "aws_lambda", "https", "gcp_cloud_run", …
    credential_types: ClassVar[tuple[str, ...]]  # connection types it accepts

    def limits(self) -> ProviderLimits: ...

    async def list_functions(
        self, conn: FunctionConnection, *, region: str | None, cursor: str | None
    ) -> FunctionPage: ...

    async def describe(self, conn: FunctionConnection, ref: FunctionRef) -> FunctionSummary: ...

    async def invoke(
        self, conn: FunctionConnection, ref: FunctionRef, call: Invocation
    ) -> FunctionReply | Accepted | PollHandle: ...

    async def poll(self, conn: FunctionConnection, handle: PollHandle) -> PollStatus: ...


# -- envelope v1 (the wire format of the node's `envelope` mode) ----------------
#
# The same shape a Code step and an App receive (`tamtree_exec.app_calling`):
# `items`, `inputs`, `variables`. Append-only under `v: 1` — a new field is
# optional; removing or renaming one is `v: 2`. The `tamtree-function` SDK reads
# these models, which is what keeps it from drifting from the node.


class EnvelopeS3Location(BaseModel):
    """Where an attachment lives in S3, beside its `url`: a lasting location,
    where a signed link expires. A function in the same account can read it
    with its own role; Tamtree reads it through the step's Files connection."""

    model_config = ConfigDict(extra="forbid")

    bucket: str
    key: str
    region: str | None = None
    version_id: str | None = None


class EnvelopeBinary(BaseModel):
    """An attachment, by URL — never inline, and never an internal storage key."""

    model_config = ConfigDict(extra="forbid")

    url: str
    file_name: str | None = None
    mime_type: str | None = None
    size_bytes: int | None = None
    expires_at: datetime | None = None
    s3: EnvelopeS3Location | None = None


class EnvelopeItem(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    json_: dict[str, Any] = Field(default_factory=dict, alias="json")
    binary: dict[str, EnvelopeBinary] | None = None


class EnvelopeRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    step_id: str
    attempt: int = Field(ge=1)
    mode: Literal["live", "test"]
    workspace_id: str  # for routing a shared function; never an authorisation input


class EnvelopeCallback(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str  # a single-use bearer capability — log it and you have leaked it
    expires_at: datetime


class EnvelopeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    v: Literal[1] = 1
    items: list[EnvelopeItem]
    inputs: dict[str, Any] = Field(default_factory=dict)
    variables: dict[str, Any] = Field(default_factory=dict)
    run: EnvelopeRun
    idempotency_key: str
    callback: EnvelopeCallback | None = None
    data_urls: dict[str, EnvelopeBinary] | None = None
    # 2.8.0 (C2): validate the items and answer with `findings` and
    # `"checked": true`, without doing the expensive work. Absent on a normal
    # call, so an older function never sees the key unless a step asks for it.
    check_only: bool | None = None


class EnvelopeDescribeRequest(BaseModel):
    """2.8.0 (C3): "what do you take and what do you return?" — no items, no
    run. A function that knows the convention answers with an
    `EnvelopeDescription` and does no work."""

    model_config = ConfigDict(extra="forbid")

    v: Literal[1] = 1
    describe: Literal[True] = True


class EnvelopeDescription(BaseModel):
    """A function's answer to `describe`, in the contract dialect
    (`type`/`properties`/`items`/`required`, no `$ref`). `input_schema`
    describes the request's `inputs`, `output_schema` one returned item's
    `json`. Descriptive only: Tamtree shows them and reports drift, and never
    enforces them."""

    model_config = ConfigDict(extra="ignore")

    input_schema: dict[str, Any] | None = None
    output_schema: dict[str, Any] | None = None


class EnvelopeError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str
    code: str | None = None
    retryable: bool = False


class EnvelopeFinding(BaseModel):
    """One thing a function found about its input, as data (2.8.0).

    `error` stays the one-line summary. Findings are the detail behind it, and
    they sit beside `error` rather than inside it, so a **successful** reply
    can carry warnings too. `check` is the function's own rule id
    (`"faces-safe"`). `path` points into the request in the data picker's
    JSONPath subset (`items[0].json.skit.beats[10]`). `at` holds domain
    locators the run view shows as chips (`{"frame": 940, "time_s": 31.33}`).
    """

    model_config = ConfigDict(extra="forbid")

    level: Literal["error", "warning", "info"]
    message: str
    check: str | None = None
    path: str | None = None
    at: dict[str, Any] | None = None


class EnvelopeResponse(BaseModel):
    """What a function answers. Unknown top-level keys are ignored so a
    function may return extra diagnostics; items and errors are strict.

    `findings` is a list of raw objects here, not `EnvelopeFinding`s, so that
    one malformed warning can't fail an otherwise good reply. The reader
    validates each one with `EnvelopeFinding` and reports any it drops."""

    model_config = ConfigDict(extra="ignore")

    items: list[EnvelopeItem] = Field(default_factory=list)
    logs: list[str] = Field(default_factory=list)
    error: EnvelopeError | None = None
    findings: list[Any] = Field(default_factory=list)
    # 2.8.0 (C2): the function's confirmation that it honoured `check_only`.
    # Tamtree refuses a check reply without it: a function that ignored the
    # flag has just done the full work, and the step should say so.
    checked: bool = False
