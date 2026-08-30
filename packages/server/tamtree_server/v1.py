"""§11 `/v1` API — P1.8 minimal surface: flows CRUD, `POST /flows/{id}/run`
(sync ≤ `sync_timeout_ms` else 202, `Idempotency-Key` honored), executions
list/detail, plus the committed OpenAPI snapshot endpoint.

§11.1 conventions implemented now: the error envelope, cursor pagination
(`?limit&cursor` → `{"items", "next_cursor"}`), idempotent run replay, and
the §6.10 sync wait (Redis Streams replay from 0 makes subscribe-then-check
race-free by construction).

SEC-A5 (P9.3): every request authenticates with `Authorization: Bearer
ttk_…` resolved through `api_key_context`, and every route declares its
required scope via `scope(...)` in the decorator — a route without a
declaration fails the collection test in `test_api_keys.py` (default-deny).
The one exception is app construction without `AuthDeps` (tests and the
§20.1 kernel smoke inject `V1Deps` directly): with no auth configured, `/v1`
falls back to the injected `V1Deps.workspace_id` exactly as before.
"""

import asyncio
import contextlib
import json
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from starlette.routing import Route
from tamtree_engine import (
    TERMINAL_STATUSES,
    TQ_CREW,
    CrewRunInput,
    CrewWorkflow,
    FlowValidationError,
    HumanDecision,
    HumanMessage,
    ObjectStore,
    PipelineWorkflow,
    RunInput,
    ValidationIssue,
    draft_definition_key,
    partial_run_nodes,
    run_options_key,
    step_output_key,
    trigger_input_key,
    validate_flow,
)
from tamtree_sdk import RESOURCE_API_VERSION, FlowDefinition, Item, PluginRegistry
from tamtree_sdk.errors import unresolvable_agent
from tamtree_sdk.events import HumanMessageEvent
from tamtree_sdk.hooks import WorkspaceContext
from tamtree_sdk.ids import uuid7
from tamtree_sdk.manifest import NodeManifest
from temporalio.client import Client as TemporalClient
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError, RPCStatusCode

from tamtree_server.app_runtime import APP_RUNTIME_FEATURE, LiftDecision, evaluate_lift
from tamtree_server.apps import STATUS_FAILED as APP_VERSION_FAILED
from tamtree_server.audit import record_audit
from tamtree_server.concurrency import (
    CONCURRENCY_LIMIT_CODE,
    CONCURRENCY_LIMIT_MESSAGE,
    concurrency_exceeded,
)
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.events import TERMINAL_EVENTS, RunEventStream, run_sse_frames
from tamtree_server.ratelimit import KeyRateLimiter, RateLimited

_McpEndpoint = Callable[..., Awaitable[None]]
_mcp_http_endpoint: _McpEndpoint | None = None
try:
    from tamtree_server.mcp_server import mcp_http_endpoint as _loaded_mcp_http_endpoint

    _mcp_http_endpoint = _loaded_mcp_http_endpoint
except ModuleNotFoundError:  # kernel-only boot (§20.1) — no `mcp` SDK installed
    pass

__all__ = [
    "ApiError",
    "FlowValidationApiError",
    "V1Deps",
    "route_conversation_message",
    "router",
    "validate_definition_for_workspace",
]

router = APIRouter(prefix="/v1")
if _mcp_http_endpoint is not None:
    # `mcp_http_endpoint` is a callable *instance*, so `Route` treats it as a
    # raw ASGI app (`Route` wraps only functions/methods as `func(request)`
    # handlers) and the `mcp` StreamableHTTP manager gets the untouched
    # `(scope, receive, send)`. The full `/v1/mcp` path is spelled out because
    # a manually inserted route bypasses the router's `/v1` prefix.
    router.routes.insert(
        0,
        Route("/v1/mcp", endpoint=_mcp_http_endpoint, methods=["GET", "POST", "DELETE"]),
    )

DEFAULT_PAGE_LIMIT = 50
MAX_PAGE_LIMIT = 200


class ApiError(Exception):
    """§11.1 error envelope: {"error": {code, message, detail}}."""

    def __init__(self, status: int, code: str, message: str, detail: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.detail = detail

    def response(self) -> JSONResponse:
        return JSONResponse(
            {"error": {"code": self.code, "message": self.message, "detail": self.detail}},
            status_code=self.status,
        )


class FlowValidationApiError(ApiError):
    """A refused flow definition, in the §6.14 error language (T4.1).

    The §11.1 envelope is unchanged — `code`/`message`/`detail` are what every
    existing client already reads, and `detail` stays the list of human strings
    the CLI prints and `FlowsPage` joins. What is added is `issues`: one RFC 9457
    Problem Details object per defect, carrying the taxonomy code, the category
    that says whose fault it is, and the node/field coordinates the editor
    highlights (T4.3).

    Adding rather than replacing is the point. A flow that fails publish and a
    flow that fails at 3am now speak one vocabulary, without a client having to
    be updated to keep reading the errors it reads today — which is also why the
    status and envelope code are parameters: the P-AGENTS reference gate has
    answered 409 `conflict` since it was written, and gaining a machine-readable
    issue list is no reason to change the answer clients are coded against.
    """

    def __init__(
        self,
        issues: list[ValidationIssue],
        *,
        status: int = 422,
        code: str = "validation_error",
        message: str = "flow definition is invalid",
    ) -> None:
        super().__init__(status, code, message, detail=[str(issue) for issue in issues])
        self.issues = issues

    def response(self) -> JSONResponse:
        return JSONResponse(
            {
                "error": {
                    "code": self.code,
                    "message": self.message,
                    "detail": self.detail,
                    "issues": [issue.to_error_record().problem_details() for issue in self.issues],
                }
            },
            status_code=self.status,
        )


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


def _base_deps(request: Request) -> V1Deps:
    deps = getattr(request.app.state, "v1", None)
    if not isinstance(deps, V1Deps):
        raise ApiError(500, "internal", "v1 API dependencies are not initialized")
    return deps


# The SEC-A5 scope catalog (§11): `admin` is a superset of every other scope.
#
# `read:apps` / `publish:app` are the App Runtime's pair (D16). They are separate
# scopes rather than a reuse of `write:flows` because the principal is different:
# a CI key exists to publish one App's code on every merge, and `write:flows`
# would let it rewrite the workflows that pin that App. `publish:app` deliberately
# does *not* cover creating an App — registering a new deployable unit is the
# governance moment (the `/api` matrix gates it at admin for the same reason), so
# the `/v1` create route asks for `admin` and a publish key cannot widen its own
# blast radius by inventing a second App to publish into.
V1_SCOPES = ("run:flow", "read:runs", "write:flows", "read:apps", "publish:app", "admin")


async def _v1_auth(request: Request) -> AsyncIterator[WorkspaceContext | None]:
    """SEC-A5 Bearer gate on every `/v1` route. Yields `None` (no key
    context) in two cases:

    - the matched route is not on the `/v1` surface — the studio `/api`
      routers reuse `DepsDep` for engine access but authenticate with the
      session gate (`require_workspace` + the P9.3 authz matrix), never keys;
    - the app was constructed without `AuthDeps` (tests / kernel smoke inject
      `V1Deps` directly) — that injected mode keeps the pre-P9.3 fallback to
      `V1Deps.workspace_id` and skips scope checks.

    P9.7: this is also the one chokepoint every keyed request passes, so the
    key's `rate_limit_rpm`/`daily_quota`/`max_concurrency` columns are
    enforced here (429; a concurrency permit is returned after the response
    via the dependency teardown)."""
    route = request.scope.get("route")
    if (
        not isinstance(route, APIRoute)
        or not route.path_format.startswith("/v1")
        # The WS6 widget runtime (`/v1/widgets/*`) authenticates browser
        # visitors with an origin check + a `vt_` visitor token, not an API
        # key — it does its own auth in `widget_runtime.py`, so it must not
        # hit the Bearer gate here (SEC-E4).
        or route.path_format.startswith("/v1/widgets")
    ):
        yield None
        return
    if getattr(request.app.state, "auth", None) is None:
        yield None
        return
    # Call-time import: `auth.py` imports `ApiError` from this module
    # (`attach_checks` precedent for breaking the cycle).
    from tamtree_server.auth import api_key_context

    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError(401, "unauthorized", "missing Authorization: Bearer API key")
    auth = await api_key_context(_base_deps(request).db, token.strip())
    if auth is None:
        raise ApiError(401, "unauthorized", "unknown or revoked API key")
    limiter: KeyRateLimiter | None = getattr(request.app.state, "rate_limiter", None)
    holds_permit = False
    if limiter is not None and auth.limits.enforced():
        try:
            holds_permit = await limiter.acquire(auth.limits)
        except RateLimited as error:
            detail = (
                {"retry_after_s": error.retry_after_s} if error.retry_after_s is not None else None
            )
            raise ApiError(429, error.code, error.message, detail=detail) from error
    try:
        yield auth.context
    finally:
        if holds_permit and limiter is not None:
            await limiter.release(auth.limits)


V1AuthDep = Annotated[WorkspaceContext | None, Depends(_v1_auth)]


def scope(required: str) -> Any:
    """Per-route SEC-A5 scope declaration, e.g.
    `@router.post("/flows", dependencies=[scope("write:flows")])`. The
    collection test in `test_api_keys.py` fails any `/v1` route that does not
    carry exactly one declaration (default-deny, not default-allow)."""
    assert required in V1_SCOPES, f"undeclared scope {required!r}"

    async def check(context: V1AuthDep) -> None:
        if context is None:  # injected mode — no key auth configured
            return
        if required in context.scopes or "admin" in context.scopes:
            return
        raise ApiError(403, "forbidden", f"API key lacks the '{required}' scope")

    check.required_scope = required  # type: ignore[attr-defined]  # collection-test marker
    return Depends(check)


def _deps(request: Request, context: V1AuthDep) -> V1Deps:
    deps = _base_deps(request)
    if context is None:
        return deps
    return replace(deps, workspace_id=context.workspace_id)


def _audit_ctx(deps: V1Deps, context: "WorkspaceContext | None") -> "WorkspaceContext":
    """SEC-H1 attribution for hand-audited `/v1` writes: the api-key context
    when key auth is on (its `api_key:{prefix}` principal lands in the row
    metadata via `record_audit`); injected mode (tests / kernel smoke) has no
    key and attributes to the system."""
    if context is not None:
        return context
    return WorkspaceContext(
        workspace_id=deps.workspace_id, principal="system:v1", role=None, scopes=[]
    )


DepsDep = Annotated[V1Deps, Depends(_deps)]


@asynccontextmanager
async def _tx(deps: V1Deps) -> AsyncIterator[AsyncConnection]:
    """One transaction carrying the RLS tenant context (§10.3)."""
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": deps.workspace_id},
        )
        yield conn


# -- schemas ----------------------------------------------------------------


class FlowCreate(BaseModel):
    name: str
    definition: FlowDefinition


class FlowUpdate(BaseModel):
    name: str | None = None
    definition: FlowDefinition | None = None


class FlowOut(BaseModel):
    id: str
    name: str
    flow_type: str
    version: int
    task_queue: str
    created_at: datetime
    updated_at: datetime


class FlowPublishOut(BaseModel):
    """`POST /flows/{id}/publish` (P9.1): the candidate version staged and
    whether it went live inline (`published`) or is running its promotion
    gate (`pending_gate`)."""

    version: int
    status: Literal["published", "pending_gate"]


class FlowPage(BaseModel):
    items: list[FlowOut]
    next_cursor: str | None


class NodeTypeOut(BaseModel):
    """One installed node type and the manifest `version` currently registered
    on this instance — the pin target `tamtree validate --against` checks against."""

    type: str
    version: int


class NodeTypesOut(BaseModel):
    """This instance's node registry as a compile/validate target (DP-B/B5):
    `api_version` is the resource envelope grammar it speaks, `items` the node
    types with the manifest version each is at. A flow pinned above a listed
    version (or naming a type not listed) will not run here."""

    api_version: str
    items: list[NodeTypeOut]


class RunOut(BaseModel):
    id: str
    flow_id: str
    flow_version: int
    status: str
    error: dict[str, Any] | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class RunPage(BaseModel):
    items: list[RunOut]
    next_cursor: str | None


class StepOut(BaseModel):
    step_index: int
    node_id: str | None
    node_type: str
    status: str
    output_ref: str | None
    duration_ms: int | None
    error: dict[str, Any] | None
    # §6.7: the run's `$vars` at the end of this step, as a snapshot. Additive
    # and defaulted, so an integration written against the pre-P4a shape keeps
    # parsing this unchanged. `None` is *never captured* — a run recorded before
    # this shipped, or a row still in its opening `running` state — and `{}` is
    # a measured "this flow declares no variables"; the two are different facts
    # and this surface does not flatten them.
    variables: dict[str, Any] | None = None
    # D16 (F): what this step's code printed, in order. Additive and defaulted
    # like `variables` above, and with the same three-way reading: `None` is
    # *never captured* — a run recorded before this shipped, a row still in its
    # opening `running` state, or a node that runs no authored code at all — and
    # `[]` is a measured "the code ran and printed nothing". Kept as a tail
    # within the store's cap, so a step that printed more than that begins with
    # a truncation marker rather than silently missing its start.
    logs: list[str] | None = None


class StepPage(BaseModel):
    items: list[StepOut]
    next_cursor: str | None


class RunDetail(BaseModel):
    run: RunOut
    steps: list[StepOut]


# -- helpers ----------------------------------------------------------------


def _validate_definition(
    definition: FlowDefinition,
    registry: PluginRegistry,
    *,
    extra_manifests: dict[str, NodeManifest] | None = None,
) -> None:
    """Validate a flow against the node catalog (§17.10).

    `extra_manifests` carries the workspace's declarative nodes (H6). It is a
    parameter rather than a lookup because this function is called from nine
    places, several of which — the seed, a git-sync import — have no workspace to
    scope a query to; the ones that do resolve it and pass it, through
    `validate_definition_for_workspace` below. `setdefault` keeps D-G5's
    precedence: an installed plugin is never displaced by a row.
    """
    manifests = {name: impl.manifest for name, impl in registry.nodes().items()}
    for name, manifest in (extra_manifests or {}).items():
        manifests.setdefault(name, manifest)
    try:
        validate_flow(definition, manifests)
    except FlowValidationError as error:
        raise FlowValidationApiError(error.issues) from error


async def validate_definition_for_workspace(
    definition: FlowDefinition,
    registry: PluginRegistry,
    *,
    engine: AsyncEngine,
    workspace_id: str,
) -> None:
    """`_validate_definition`, with this workspace's declarative nodes in scope.

    Every write path a *user* reaches goes through here — save, publish, a change
    proposal, a template or git import — because a flow that could be saved but
    not published (or published but not re-imported) would make a declarative node
    feel like a half-feature. The paths that stay on the plain call are the ones
    with no workspace to ask about: the first-party seed.
    """
    from tamtree_server.declarative_extensions import resolve_node_manifests

    _validate_definition(
        definition,
        registry,
        extra_manifests=await resolve_node_manifests(
            registry, workspace_id=workspace_id, engine=engine
        ),
    )


def _pinned_skill_versions(definition: FlowDefinition, registry: PluginRegistry) -> list[str]:
    """`skill_version_id`s pinned on Agent root nodes, attachment order."""
    manifests = {name: impl.manifest for name, impl in registry.nodes().items()}
    pinned: list[str] = []
    for node in definition.nodes:
        manifest = manifests.get(node.type)
        if manifest is None or manifest.kind != "ai_root":
            continue
        raw = node.params.get("skills")
        if isinstance(raw, list):
            pinned.extend(str(value) for value in raw if value)
    return pinned


async def budget_exceeded_conn(conn: AsyncConnection, workspace_id: str) -> bool:
    """P4.9 kill-switch predicate shared by every admission surface: True once
    month-to-date `usage_ledger` spend reaches the workspace's enabled budget.
    Runs in the caller's workspace-scoped transaction (unlike the
    `PostgresRunStore.budget_exceeded` method, which opens its own) so an
    admission can gate inside the same transaction as its `runs` INSERT."""
    row = (
        await conn.execute(
            text(
                "SELECT b.monthly_limit_usd <= ("
                " SELECT COALESCE(SUM(l.cost_usd), 0) FROM usage_ledger l"
                " WHERE l.workspace_id = b.workspace_id"
                " AND l.created_at >= date_trunc('month', now())"
                ") AS exceeded"
                " FROM budgets b WHERE b.workspace_id = :ws AND b.enabled"
            ),
            {"ws": workspace_id},
        )
    ).first()
    return bool(row.exceeded) if row is not None else False


async def check_budget(conn: AsyncConnection, workspace_id: str) -> None:
    """P4.9 budget gate (§11.1): once month-to-date `usage_ledger` spend
    reaches the workspace's enabled budget, new runs are rejected with 402
    `budget_exceeded`. Runs inside the caller's workspace-scoped transaction.
    In-flight runs are cancelled by the workflow-side kill-switch instead."""
    if await budget_exceeded_conn(conn, workspace_id):
        raise ApiError(
            402,
            "budget_exceeded",
            "the workspace's monthly budget is spent — new runs are rejected",
        )


async def check_concurrency(conn: AsyncConnection, workspace_id: str) -> None:
    """P9.7 concurrent-run quota (§11.1): admission counts the workspace's
    live (`queued`/`running`) runs under a per-workspace advisory lock and
    rejects new runs at the cap with 429 `too_many_concurrent_runs`. Must run
    inside the same transaction as the `runs` INSERT (the advisory lock is
    transaction-scoped — that is what makes two admits at cap-1 serialize).
    In-flight runs are untouched; a run reaching a terminal status frees its
    slot (the terminal transition IS the decrement)."""
    if await concurrency_exceeded(conn, workspace_id):
        raise ApiError(429, CONCURRENCY_LIMIT_CODE, CONCURRENCY_LIMIT_MESSAGE)


# CodeNode.manifest.name — the one node that executes on `SubprocessToolRuntime`,
# the compute-isolation surface SEC-D3 gates. Stable per §20.3 (append-only).
_CODE_NODE_TYPE = "tamtree.code"

# AppNode.manifest.name (D16, D-RT8). The Code node's sibling at the surface and
# its twin underneath — but not at admission, which is the one place the two
# genuinely differ: a Code step *can* run in the worker's sandbox and is gated
# on whether it may, while an App step has nowhere else to run at all.
_APP_NODE_TYPE = "tamtree.app"


async def check_compute_entitlements(
    engine: AsyncEngine,
    ctx: WorkspaceContext,
    *,
    registry: PluginRegistry,
    definition: FlowDefinition,
) -> None:
    """SEC-D3 (§7.1.D) trust-boundary gate: the subprocess sandbox is
    defence-in-depth *within* a workspace, not hostile-tenant isolation, so a
    hosted multi-tenant deployment must not run Code nodes — or their network
    egress — on the shared `SubprocessToolRuntime`. Consult the `EntitlementGate`
    before a Code-node-bearing flow is published or test-run; the OSS default
    (`AllowAllEntitlementGate`) allows everything, so single-tenant is
    unaffected. A denial fails **closed** with 403 + an `entitlement.denied`
    audit row so the SaaS control plane sees the attempt. The control plane
    swaps in its own gate via the hook registry (§17.7).

    **The lift (D16, §7.1.D).** The prohibition binds the *driver*, not the
    tier, so a workspace the gate refuses is admitted anyway when its App
    Runtime can take the work — entitlement on, runtime `ready` at a contract
    major this build speaks, isolation floor met (`app_runtime.evaluate_lift`).
    The code then executes in that workspace's own pod and never on this
    worker's subprocess sandbox, which is what the gate was protecting.
    Evaluated here, at admission, and never cached: a workspace whose runtime
    went unhealthy loses `code_node` on its next publish, not on the next
    redeploy."""
    code_nodes = [node for node in definition.nodes if node.type == _CODE_NODE_TYPE]
    app_nodes = [node for node in definition.nodes if node.type == _APP_NODE_TYPE]
    if not code_nodes and not app_nodes:
        return
    gate = registry.entitlement_gate()
    # The App node, and the one way its admission differs from the Code node's
    # (D-RT8). There is no lift to evaluate here, because there is nothing to
    # lift *from*: an App is an image Pipeline B built for this workspace's
    # runtime, so a deployment without that runtime cannot run it in a weaker
    # sandbox — it cannot run it at all. `app_runtime` is therefore the whole
    # question, and a denial is the upgrade prompt the tier is sold on rather
    # than a security refusal. The OSS default gate allows it, so self-host is
    # unaffected, exactly as with `code_node`.
    if app_nodes and not await gate.check(ctx.workspace_id, APP_RUNTIME_FEATURE):
        await _audit_entitlement_denied(engine, ctx, feature=APP_RUNTIME_FEATURE)
        raise ApiError(
            403,
            "entitlement_denied",
            "this workspace's plan does not include the App Runtime, which App steps run in",
        )
    if not code_nodes:
        return
    # Any Code node needs `code_node`; a network-enabled one also needs the
    # stricter `network_egress` (raw sockets escape SafeHttpClient — SEC-C3).
    features = ["code_node"]
    if any(bool(node.params.get("allow_network")) for node in code_nodes):
        features.append("network_egress")
    lift: LiftDecision | None = None
    for feature in features:
        if await gate.check(ctx.workspace_id, feature):
            continue
        # Both features lift on the same runtime and for the same reason: the
        # pod's default-deny NetworkPolicy and its egress sidecar are where raw
        # sockets are actually mediated (SEC-C3), which is the assurance the
        # subprocess sandbox cannot give. Evaluated at most once per admission.
        if lift is None:
            lift = await evaluate_lift(engine, gate, ctx.workspace_id)
        if lift.lifted:
            continue
        await _audit_entitlement_denied(engine, ctx, feature=feature, lift=lift)
        raise ApiError(
            403,
            "entitlement_denied",
            f"this workspace's plan does not permit {feature.replace('_', ' ')}"
            " on the shared runtime (SEC-D3)",
        )


async def _audit_entitlement_denied(
    engine: AsyncEngine,
    ctx: WorkspaceContext,
    *,
    feature: str,
    lift: "LiftDecision | None" = None,
) -> None:
    """Record one `entitlement.denied` row for a refused admission.

    In its own short transaction so the row commits even though the caller's
    publish/run transaction rolls back on the 403 (mirrors
    `policies_api._audit_denied`). Where a lift was evaluated, the runtime's
    state rides along: "their plan is wrong" and "their pod is unhealthy" are
    the same 403 to the caller and completely different tickets to whoever
    answers it. The App node evaluates no lift, so it carries no such columns —
    the absence is the fact, not a gap.
    """
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"),
            {"ws": ctx.workspace_id},
        )
        await record_audit(
            conn,
            ctx,
            action="entitlement.denied",
            target_type="flow",
            outcome="denied",
            metadata={
                "feature": feature,
                "app_runtime_status": lift.status if lift else None,
                "app_runtime_refusal": lift.reason if lift else None,
            },
        )


def _pinned_agent_ids(
    definition: FlowDefinition, registry: PluginRegistry
) -> list[tuple[str, str]]:
    """`(node_id, agent_id)` for every standalone agent this flow references.

    Two kinds, both fatal at run time and therefore both gated here:

    - an `ai_root` node's own `agent_id` — a crew's lead, or a pipeline's Agent
      step (`tamtree.agent_step`). Keyed on the manifest kind and the param,
      never the node type, so a new agent-carrying node is pinned and re-checked
      at publish without touching this;
    - a crew member's `agent_id` (T4.2). Members live in the lead's `members`
      param because crew composition is per-flow (decision 1), so they are
      invisible to a walk over node params alone — which is exactly how a crew
      with a dangling member agent used to save, publish, and then die in
      `_resolve_member_agents` at run time. The member's reference is anchored to
      the lead node: members are an editor-side projection of that node (IC1),
      so the lead is the only real node an editor could chip.
    """
    manifests = {name: impl.manifest for name, impl in registry.nodes().items()}
    ids: list[tuple[str, str]] = []
    for node in definition.nodes:
        manifest = manifests.get(node.type)
        if manifest is None or manifest.kind != "ai_root":
            continue
        raw = node.params.get("agent_id")
        if raw:
            ids.append((node.id, str(raw)))
        members = node.params.get("members")
        if not isinstance(members, list):
            continue
        for member in members:
            if isinstance(member, dict) and member.get("agent_id"):
                ids.append((node.id, str(member["agent_id"])))
    return ids


async def _check_agent_attachment(
    conn: AsyncConnection, definition: FlowDefinition, registry: PluginRegistry
) -> None:
    """A flow's standalone agent references (P-AGENTS) — a crew's lead, its
    members, or a pipeline's Agent step: each must exist in this workspace with
    a published active version. RLS keeps foreign-workspace ids invisible
    (surface as not-found). Re-checked at publish so an agent deleted after
    draft-save can't ship.

    T4.2: the refusal now carries the taxonomy. `resource.agent_unresolvable` is
    the code a *run* dies with on the same reference, node coordinates let the
    editor open on the offending node, and every unresolvable reference is
    collected so one save reports the whole list. The HTTP status and envelope
    code are unchanged (409 `conflict`) — the shape clients already handle — and
    the `active_version_id` predicate stays this transaction's own SQL rather
    than a `resolve_agent` call, because RLS inside the caller's workspace scope
    is what makes a foreign agent invisible here. It matches the resolver's
    `_HEAD_SQL` join condition, which is the invariant that must not drift.
    """
    references = _pinned_agent_ids(definition, registry)
    if not references:
        return
    for _, agent_id in references:
        try:
            uuid.UUID(agent_id)
        except ValueError as error:
            raise ApiError(422, "validation_error", f"invalid agent id {agent_id!r}") from error
    rows = (
        await conn.execute(
            text(
                "SELECT id FROM agents WHERE id = ANY(CAST(:ids AS uuid[]))"
                " AND active_version_id IS NOT NULL"
            ),
            {"ids": [agent_id for _, agent_id in references]},
        )
    ).all()
    found = {str(row.id) for row in rows}
    unresolvable = [
        unresolvable_agent(agent_id, node_id=node_id).error
        for node_id, agent_id in dict.fromkeys(references)
        if agent_id not in found
    ]
    if unresolvable:
        raise FlowValidationApiError(
            [
                ValidationIssue(
                    error.message, node_id=error.node_id, code=error.code, field=error.field
                )
                for error in unresolvable
            ],
            status=409,
            code="conflict",
            message=unresolvable[0].message,
        )


async def _check_skill_attachments(
    conn: AsyncConnection, definition: FlowDefinition, registry: PluginRegistry
) -> None:
    """Validate a flow's Agent-root attachments before it is saved or
    published: pinned skill versions must be `scan_status=clean` — `pending`
    blocks attach, `quarantined` rejects with 409 (WS3/D6) — and a referenced
    standalone `agent_id` must exist (P-AGENTS); and a Code node's egress must
    fit inside the workspace policy (D-CN8). Runs inside the caller's
    workspace-scoped transaction so RLS keeps foreign rows invisible (they
    surface as not-found). Named for its original skill role; it is the single
    gate every flow create/update/publish/test-run already calls, which is why
    the egress check belongs here rather than at four call sites free to drift
    apart."""
    # Function-level import: attach_checks imports ApiError from this module,
    # so importing it at call time (not module load) avoids the cycle.
    from tamtree_server.attach_checks import check_skill_versions

    await check_skill_versions(conn, _pinned_skill_versions(definition, registry))
    await _check_agent_attachment(conn, definition, registry)
    await _check_app_attachment(conn, definition)
    await _check_code_egress(conn, definition)
    await _check_code_packages(conn, definition)


async def _check_app_attachment(conn: AsyncConnection, definition: FlowDefinition) -> None:
    """D-RT8: an App node's `app@version#entrypoint` must resolve here, now.

    The pin is the node's whole point — it is what stops a merge to the App's
    repo from changing a live flow — so it is also the thing most likely to go
    stale: an App deleted, a version that never existed, an entrypoint renamed
    in v4 by an author looking at v4. Every one of those is silent until the
    step runs, and a run is the worst place to learn it. Checked in the caller's
    workspace-scoped transaction, so another tenant's App is not "wrong
    version", it is not found (RLS).

    **`pending` and `building` are allowed through.** Publish an App, wire the
    node, publish the flow is the ordinary order of work, and Pipeline B takes a
    minute; refusing a version that is still building would make the obvious
    sequence the wrong one. `failed` is refused, because that version is never
    going to run and the author is the only one who can fix it.
    """
    app_nodes = [node for node in definition.nodes if node.type == _APP_NODE_TYPE]
    if not app_nodes:
        return  # the common case: don't pay for the query
    pins: list[tuple[str, str, int, str]] = []
    for node in app_nodes:
        app_id = str(node.params.get("app_id") or "").strip()
        raw_version = str(node.params.get("app_version") or "").strip()
        entrypoint = str(node.params.get("entrypoint") or "").strip()
        if not app_id or not raw_version or not entrypoint:
            raise ApiError(
                422,
                "validation_error",
                f"{node.id}: an App step needs an App, a version and an entrypoint",
            )
        try:
            uuid.UUID(app_id)
        except ValueError as error:
            raise ApiError(422, "validation_error", f"{node.id}: invalid App id") from error
        if not raw_version.isdigit() or int(raw_version) < 1:
            raise ApiError(
                422,
                "validation_error",
                f"{node.id}: {raw_version!r} is not an App version — versions are whole "
                "numbers counting from 1",
            )
        pins.append((node.id, app_id, int(raw_version), entrypoint))
    rows = (
        await conn.execute(
            text(
                "SELECT app_id, version, entrypoints, status FROM app_versions"
                " WHERE app_id = ANY(CAST(:ids AS uuid[]))"
            ),
            {"ids": [app_id for _, app_id, _, _ in pins]},
        )
    ).all()
    versions = {(str(row.app_id), int(row.version)): row for row in rows}
    known_apps = {app_id for app_id, _ in versions}
    for node_id, app_id, version, entrypoint in pins:
        row = versions.get((app_id, version))
        if row is None:
            # An App with no versions at all and an App that is not here read
            # the same way from this query, so say which: "you have not
            # published it yet" and "it is gone" are different problems.
            missing = (
                f"version {version} of that App has not been published"
                if app_id in known_apps
                else "that App doesn't exist in this workspace"
            )
            raise ApiError(422, "validation_error", f"{node_id}: {missing}")
        if row.status == APP_VERSION_FAILED:
            raise ApiError(
                422,
                "validation_error",
                f"{node_id}: version {version} of that App failed to build, so it can "
                "never run — publish a new version",
            )
        entrypoints = list(row.entrypoints or [])
        if entrypoint not in entrypoints:
            offered = ", ".join(entrypoints)
            raise ApiError(
                422,
                "validation_error",
                f"{node_id}: version {version} has no entrypoint {entrypoint!r} — "
                f"it offers: {offered}",
            )


async def _check_code_packages(conn: AsyncConnection, definition: FlowDefinition) -> None:
    """CN6: validate each Code node's declared packages (T3.1).

    Validation only — ensuring the `code_package_sets` rows and dispatching
    resolution happens after the definition is written, in `sync_code_packages`,
    so a save that is going to fail validation never creates a set."""
    from tamtree_server.code_packages import node_package_sets

    try:
        node_package_sets(definition)
    except ValueError as error:
        raise ApiError(422, "validation_error", str(error)) from error


async def _check_code_egress(conn: AsyncConnection, definition: FlowDefinition) -> None:
    """D-CN8: a Code node may only ask for egress the workspace policy permits.

    Checked at save time so the person who can fix it hears about it while they
    are looking at the step. The runtime independently enforces whatever level a
    node declares; this bounds what may be declared in the first place."""
    from tamtree_nodes.code import build_hosts, resolve_network_level

    from tamtree_server.code_egress import PolicyViolation, check_egress, load_policy

    code_nodes = [node for node in definition.nodes if node.type == "tamtree.code"]
    if not code_nodes:
        return  # the common case: don't pay for the query
    policy = await load_policy(conn)
    for node in code_nodes:
        try:
            network = resolve_network_level(
                node.params.get("network"), node.params.get("allow_network")
            )
            check_egress(policy, network, build_hosts(node.params.get("network_hosts")))
        except (PolicyViolation, ValueError) as error:
            raise ApiError(422, "validation_error", f"{node.id}: {error}") from error


def _page_query(limit: int, cursor: str | None) -> tuple[int, str | None]:
    limit = max(1, min(limit, MAX_PAGE_LIMIT))
    if cursor is not None:
        try:
            uuid.UUID(cursor)
        except ValueError as error:
            raise ApiError(422, "validation_error", "invalid cursor") from error
    return limit, cursor


def _flow_out(row: Any) -> FlowOut:
    return FlowOut(
        id=str(row.id),
        name=row.name,
        flow_type=row.flow_type,
        version=row.version,
        task_queue=row.task_queue,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _run_out(row: Any) -> RunOut:
    return RunOut(
        id=str(row.id),
        flow_id=str(row.flow_id),
        flow_version=row.flow_version,
        status=row.status,
        error=row.error,
        created_at=row.created_at,
        started_at=row.started_at,
        completed_at=row.completed_at,
    )


_FLOW_SELECT = (
    "SELECT f.id, f.name, f.flow_type, f.task_queue, f.created_at, f.updated_at,"
    " COALESCE(v.version, 0) AS version"
    " FROM flows f LEFT JOIN flow_versions v ON v.id = f.active_version_id"
)

_RUN_SELECT = (
    "SELECT id, flow_id, flow_version, status, error, created_at, started_at, completed_at"
    " FROM runs"
)


async def _fetch_flow(conn: AsyncConnection, flow_id: str) -> Any:
    row = (await conn.execute(text(f"{_FLOW_SELECT} WHERE f.id = :id"), {"id": flow_id})).first()
    if row is None:
        raise ApiError(404, "not_found", f"flow {flow_id} not found")
    return row


async def _fetch_run_detail(deps: V1Deps, run_id: str) -> RunDetail:
    async with _tx(deps) as conn:
        row = (await conn.execute(text(f"{_RUN_SELECT} WHERE id = :id"), {"id": run_id})).first()
        if row is None:
            raise ApiError(404, "not_found", f"run {run_id} not found")
        steps = (
            await conn.execute(
                text(
                    "SELECT step_index, node_id, node_type, status, output_ref,"
                    " duration_ms, error, variables, logs FROM run_steps WHERE run_id = :id"
                    " ORDER BY step_index"
                ),
                {"id": run_id},
            )
        ).all()
    return RunDetail(
        run=_run_out(row),
        steps=[StepOut(**dict(step._mapping)) for step in steps],
    )


# -- flows ------------------------------------------------------------------


@router.post("/flows", status_code=201, dependencies=[scope("write:flows")])
async def create_flow(body: FlowCreate, deps: DepsDep) -> FlowOut:
    """Create a flow and publish version 1 through the promotion gate (P9.1
    §WS1 semantics via the shared `publishing.py` core). Ungated workspaces
    keep the historic behavior — create returns a runnable published flow;
    with gates the first version lands `pending_gate` and activates only when
    the gate passes."""
    from tamtree_server.publishing import dispatch_promotion, stage_publish

    await validate_definition_for_workspace(
        body.definition, deps.registry, engine=deps.db, workspace_id=deps.workspace_id
    )
    flow_id = str(uuid7())
    async with _tx(deps) as conn:
        await conn.execute(
            text(
                "INSERT INTO flows (id, workspace_id, name, flow_type, task_queue,"
                " draft_definition)"
                " VALUES (:id, :workspace_id, :name, :flow_type, :task_queue,"
                " CAST(:definition AS jsonb))"
            ),
            {
                "id": flow_id,
                "workspace_id": deps.workspace_id,
                "name": body.name,
                "flow_type": body.definition.flow_type,
                # §6.11: crews default to tq-crew so long-held segments never
                # queue in front of two-second pipelines.
                "task_queue": TQ_CREW if body.definition.flow_type == "crew" else "tq-default",
                "definition": json.dumps(body.definition.model_dump(mode="json", by_alias=True)),
            },
        )
        # Validates + attach-checks the draft (skill scans, agent refs) too.
        staged = await stage_publish(
            conn,
            ctx=_audit_ctx(deps, None),
            db=deps.db,
            registry=deps.registry,
            temporal=deps.temporal,
            workspace_id=deps.workspace_id,
            flow_id=flow_id,
        )
        row = await _fetch_flow(conn, flow_id)
    await dispatch_promotion(deps.temporal_system, staged)
    return _flow_out(row)


@router.get("/flows", dependencies=[scope("write:flows")])
async def list_flows(
    deps: DepsDep, limit: int = DEFAULT_PAGE_LIMIT, cursor: str | None = None
) -> FlowPage:
    limit, cursor = _page_query(limit, cursor)
    where = " WHERE f.id > :cursor" if cursor else ""
    async with _tx(deps) as conn:
        rows = (
            await conn.execute(
                text(f"{_FLOW_SELECT}{where} ORDER BY f.id LIMIT :limit"),
                {"limit": limit} | ({"cursor": cursor} if cursor else {}),
            )
        ).all()
    return FlowPage(
        items=[_flow_out(row) for row in rows],
        next_cursor=str(rows[-1].id) if len(rows) == limit else None,
    )


@router.get("/node-types", dependencies=[scope("write:flows")])
async def list_node_types(deps: DepsDep) -> NodeTypesOut:
    """The target's node registry for target-pinned validation (DP-B/B5): every
    registered node type and its current manifest `version`, minus any plugin
    this workspace has disabled (a pin on a disabled node would fail at run, so
    validate must see it as absent). `tamtree validate --against <url>` reads
    this to check a compiled flow's `type_version` pins + `apiVersion` before a
    push, without a studio round-trip.

    Workspace-scoped since H6, because half the catalog now is: a declarative
    node is a row in the workspace's own `declarative_extensions`, and a flow
    validated against a target has to see it or every pin on one reads as "not
    installed on the target". Another tenant's nodes are invisible here."""
    from tamtree_server.declarative_extensions import resolve_node_manifests
    from tamtree_server.plugins_api import disabled_plugins

    disabled = await disabled_plugins(deps, deps.workspace_id)
    manifests = await resolve_node_manifests(
        deps.registry, workspace_id=deps.workspace_id, engine=deps.db
    )
    node_plugins = deps.registry.node_plugins()
    items = [
        NodeTypeOut(type=name, version=manifest.version)
        for name, manifest in sorted(manifests.items())
        if node_plugins.get(name) not in disabled
    ]
    return NodeTypesOut(api_version=RESOURCE_API_VERSION, items=items)


@router.get("/flows/{flow_id}", dependencies=[scope("write:flows")])
async def get_flow(flow_id: str, deps: DepsDep) -> FlowOut:
    async with _tx(deps) as conn:
        row = await _fetch_flow(conn, flow_id)
    return _flow_out(row)


@router.put("/flows/{flow_id}", dependencies=[scope("write:flows")])
async def update_flow(flow_id: str, body: FlowUpdate, deps: DepsDep) -> FlowOut:
    """Save the flow's name and/or **draft** definition. P9.1 §WS1 semantics:
    a definition change no longer publishes — runs keep executing the active
    published version until `POST /flows/{id}/publish` promotes the draft
    through the gate."""
    if body.definition is not None:
        await validate_definition_for_workspace(
            body.definition, deps.registry, engine=deps.db, workspace_id=deps.workspace_id
        )
    async with _tx(deps) as conn:
        await _fetch_flow(conn, flow_id)
        if body.definition is not None:
            await _check_skill_attachments(conn, body.definition, deps.registry)
        if body.name is not None:
            await conn.execute(
                text("UPDATE flows SET name = :name, updated_at = now() WHERE id = :id"),
                {"name": body.name, "id": flow_id},
            )
        if body.definition is not None:
            await conn.execute(
                text(
                    "UPDATE flows SET draft_definition = CAST(:definition AS jsonb),"
                    " updated_at = now() WHERE id = :id"
                ),
                {
                    "definition": json.dumps(
                        body.definition.model_dump(mode="json", by_alias=True)
                    ),
                    "id": flow_id,
                },
            )
        row = await _fetch_flow(conn, flow_id)
    return _flow_out(row)


@router.post("/flows/{flow_id}/publish", dependencies=[scope("write:flows")])
async def publish_flow_v1(flow_id: str, deps: DepsDep, context: V1AuthDep) -> FlowPublishOut:
    """Publish the draft as an immutable new version through the promotion
    gate (P9.1, shared core with the studio publish). `published` means the
    version is live; `pending_gate` means its gate evals are running — poll
    `GET /flows/{id}` until `version` reflects the candidate (or it stays put
    because the gate blocked)."""
    from tamtree_server.publishing import dispatch_promotion, stage_publish

    async with _tx(deps) as conn:
        staged = await stage_publish(
            conn,
            ctx=_audit_ctx(deps, context),
            db=deps.db,
            registry=deps.registry,
            temporal=deps.temporal,
            workspace_id=deps.workspace_id,
            flow_id=flow_id,
        )
        # SEC-H1 flow.publish, same action name as the studio row (the
        # carried P9.1 note: /v1 publish was the one unaudited publish path).
        await record_audit(
            conn,
            _audit_ctx(deps, context),
            action="flow.publish",
            target_type="flow",
            target_id=flow_id,
            metadata={
                "version": staged.version,
                "gated": staged.status == "pending_gate",
                "surface": "v1",
            },
        )
    await dispatch_promotion(deps.temporal_system, staged)
    return FlowPublishOut(version=staged.version, status=staged.status)


@router.delete("/flows/{flow_id}", status_code=204, dependencies=[scope("write:flows")])
async def delete_flow(flow_id: str, deps: DepsDep) -> Response:
    async with _tx(deps) as conn:
        await conn.execute(
            text("UPDATE flows SET active_version_id = NULL WHERE id = :id"), {"id": flow_id}
        )
        result = await conn.execute(text("DELETE FROM flows WHERE id = :id"), {"id": flow_id})
    if result.rowcount == 0:
        raise ApiError(404, "not_found", f"flow {flow_id} not found")
    return Response(status_code=204)


# -- runs ---------------------------------------------------------------------


async def _run_status(deps: V1Deps, run_id: str) -> str:
    async with _tx(deps) as conn:
        status = (
            await conn.execute(text("SELECT status FROM runs WHERE id = :id"), {"id": run_id})
        ).scalar_one()
    return str(status)


async def _wait_terminal(deps: V1Deps, run_id: str, timeout_ms: int) -> bool:
    """§6.10 sync wait: check terminal in Postgres, then follow the event
    stream (its replay-from-0 closes the subscribe race by construction)."""
    if timeout_ms <= 0 or deps.events is None:
        return False
    try:
        async with asyncio.timeout(timeout_ms / 1000):
            if await _run_status(deps, run_id) in TERMINAL_STATUSES:
                return True
            async for _entry_id, event in deps.events.subscribe(run_id):
                if event.event in TERMINAL_EVENTS:
                    return True
    except TimeoutError:
        return False
    return await _run_status(deps, run_id) in TERMINAL_STATUSES


class RunFlowIn(BaseModel):
    """Optional run body: `input` is the payload the flow's trigger node
    receives, exactly as the webhook ingress and the MCP `run_flow` tool stage
    theirs (§17.1 — one item on `main`, the object as its `json`).

    Wrapped rather than posted bare so the body has somewhere to grow, and
    `extra="forbid"` so a caller who posts their payload *unwrapped* is told to
    wrap it. Ignoring the extra keys instead would start the run with an empty
    trigger and report success, which is the failure this endpoint had before:
    the body was read by nobody at all.
    """

    model_config = ConfigDict(extra="forbid")

    input: dict[str, Any] | None = None


@router.post("/flows/{flow_id}/run", dependencies=[scope("run:flow")])
async def run_flow(
    flow_id: str,
    request: Request,
    response: Response,
    deps: DepsDep,
    context: V1AuthDep,
    body: RunFlowIn | None = None,
) -> RunDetail:
    """Start a run, optionally with a trigger payload. Waits up to the flow's
    `sync_timeout_ms` for a terminal status (200), else returns the accepted run
    (202). An `Idempotency-Key` replay returns the original run without starting
    a new one."""
    idempotency_key = request.headers.get("Idempotency-Key")
    payload = body.input if body is not None else None
    if payload is not None and deps.object_store is None:
        raise ApiError(500, "internal", "object store is unavailable")
    async with _tx(deps) as conn:
        flow = (
            await conn.execute(
                text(
                    "SELECT f.id, f.flow_type, f.task_queue, f.sync_timeout_ms, v.version"
                    " FROM flows f LEFT JOIN flow_versions v ON v.id = f.active_version_id"
                    " WHERE f.id = :id"
                ),
                {"id": flow_id},
            )
        ).first()
        if flow is None:
            raise ApiError(404, "not_found", f"flow {flow_id} not found")
        if flow.flow_type == "crew":
            raise ApiError(
                409,
                "conflict",
                "crew flows run through conversations, not the run endpoint;"
                " start a conversation on this flow instead",
            )
        if flow.version is None:
            raise ApiError(409, "conflict", f"flow {flow_id} has no published version")
        if idempotency_key is not None:
            existing = (
                await conn.execute(
                    text("SELECT id FROM runs WHERE idempotency_key = :key"),
                    {"key": idempotency_key},
                )
            ).first()
            if existing is not None:  # replay returns the original run (§11.1)
                return await _fetch_run_detail(deps, str(existing.id))
        await check_budget(conn, deps.workspace_id)  # P4.9: 402 before the INSERT
    run_id = str(uuid7())
    # Staged before the INSERT so the row never points at an object that is not
    # there yet; the engine reads this key when it runs the trigger node. An
    # idempotent replay returned above, so this cannot double-write.
    input_ref: str | None = None
    if payload is not None and deps.object_store is not None:
        input_ref = trigger_input_key(deps.workspace_id, run_id)
        await deps.object_store.put_json(input_ref, {"main": [{"json": payload}]})
    try:
        async with _tx(deps) as conn:
            # P9.7: 429 in the INSERT's own transaction (advisory-lock exact).
            await check_concurrency(conn, deps.workspace_id)
            await conn.execute(
                text(
                    "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status,"
                    " trigger_type, idempotency_key, input_ref)"
                    " VALUES (:id, :workspace_id, :flow_id, :version, 'queued', 'api', :key,"
                    " :input_ref)"
                ),
                {
                    "id": run_id,
                    "workspace_id": deps.workspace_id,
                    "flow_id": flow_id,
                    "version": flow.version,
                    "key": idempotency_key,
                    "input_ref": input_ref,
                },
            )
            # SEC-H1 run trigger, atomic with the run row (an idempotent
            # replay returns above and never re-audits the fire).
            await record_audit(
                conn,
                _audit_ctx(deps, context),
                action="run.trigger",
                target_type="flow",
                target_id=flow_id,
                metadata={"run_id": run_id, "trigger": "api", "surface": "v1"},
            )
    except IntegrityError as error:  # lost the (workspace, key) race: replay
        if idempotency_key is None:
            raise ApiError(409, "conflict", "run conflicts with an existing run") from error
        async with _tx(deps) as conn:
            existing = (
                await conn.execute(
                    text("SELECT id FROM runs WHERE idempotency_key = :key"),
                    {"key": idempotency_key},
                )
            ).first()
        if existing is None:
            raise ApiError(409, "conflict", "run conflicts with an existing run") from error
        return await _fetch_run_detail(deps, str(existing.id))

    if deps.temporal is None:
        raise ApiError(500, "internal", "temporal is unavailable")
    with contextlib.suppress(WorkflowAlreadyStartedError):  # idempotent retry
        await deps.temporal.start_workflow(
            PipelineWorkflow.run,
            RunInput(
                run_id=run_id,
                flow_id=flow_id,
                flow_version=int(flow.version),
                workspace_id=deps.workspace_id,
            ),
            id=f"run-{run_id}",
            task_queue=flow.task_queue,
        )

    finished = await _wait_terminal(deps, run_id, int(flow.sync_timeout_ms))
    if not finished:
        response.status_code = 202
    return await _fetch_run_detail(deps, run_id)


@router.get("/runs", dependencies=[scope("read:runs")])
async def list_runs(
    deps: DepsDep, limit: int = DEFAULT_PAGE_LIMIT, cursor: str | None = None
) -> RunPage:
    limit, cursor = _page_query(limit, cursor)
    where = " WHERE id > :cursor" if cursor else ""
    async with _tx(deps) as conn:
        rows = (
            await conn.execute(
                text(f"{_RUN_SELECT}{where} ORDER BY id LIMIT :limit"),
                {"limit": limit} | ({"cursor": cursor} if cursor else {}),
            )
        ).all()
    return RunPage(
        items=[_run_out(row) for row in rows],
        next_cursor=str(rows[-1].id) if len(rows) == limit else None,
    )


@router.get("/runs/{run_id}", dependencies=[scope("read:runs")])
async def get_run(run_id: str, deps: DepsDep) -> RunOut:
    detail = await _fetch_run_detail(deps, run_id)
    return detail.run


@router.get("/runs/{run_id}/steps", dependencies=[scope("read:runs")])
async def get_run_steps(run_id: str, deps: DepsDep) -> StepPage:
    detail = await _fetch_run_detail(deps, run_id)
    return StepPage(items=detail.steps, next_cursor=None)


@router.get(
    "/runs/{run_id}/stream",
    dependencies=[scope("read:runs")],
    response_class=StreamingResponse,
)
async def stream_run(run_id: str, request: Request, deps: DepsDep) -> Response:
    """§6.10 run lifecycle stream as Server-Sent Events for an external client
    (CW1) — the same stream the studio consumes, now on the public `/v1`
    surface so integrations get pushed think/act/observe/token/…→`run_complete`
    frames instead of polling `GET …/runs/{id}`.

    `Last-Event-ID` (header or `?after=`) replays from exactly that stream
    position; `?tokens=false` omits the best-effort live token deltas (and their
    pub/sub channel). Replayed lifecycle events never carry tokens (§6.10). The
    stream ends after the terminal event; a run already finished at connect ends
    after a short grace if its stream has expired (fall back to `GET …/steps`).
    The P9.7 concurrency permit taken in `_v1_auth` is held for the connection's
    lifetime, so a long-lived stream counts against the key's `max_concurrency`."""
    async with _tx(deps) as conn:  # workspace-scoped: a cross-workspace run 404s
        row = (
            await conn.execute(text("SELECT status FROM runs WHERE id = :id"), {"id": run_id})
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"run {run_id} not found")
    if deps.events is None:
        raise ApiError(500, "internal", "event stream is unavailable")
    last_event_id = request.headers.get("Last-Event-ID") or request.query_params.get("after")
    include_tokens = request.query_params.get("tokens", "true").lower() != "false"
    return StreamingResponse(
        run_sse_frames(
            deps.events,
            run_id,
            last_event_id=last_event_id,
            terminal_at_connect=str(row.status) in TERMINAL_STATUSES,
            include_tokens=include_tokens,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# -- replay (DP-C/C4) --------------------------------------------------------


class ReplayIn(BaseModel):
    """Replay a run from one node: `from_step` is the node id to re-execute."""

    from_step: str


async def _load_run_definition(deps: V1Deps, run_id: str, flow_id: str, flow_version: int) -> Any:
    """The definition a finished run executed — a published version from
    `flow_versions`, or (for a draft/replay run, `flow_version == 0`) the
    snapshot stored alongside that run, exactly as the engine loads it."""
    if flow_version == 0:
        if deps.object_store is None:
            raise ApiError(500, "internal", "object store is unavailable")
        doc = await deps.object_store.get_json(draft_definition_key(deps.workspace_id, run_id))
        if doc is None:
            raise ApiError(409, "conflict", f"run {run_id} has no definition snapshot to replay")
        return FlowDefinition.model_validate(doc)
    async with _tx(deps) as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT definition FROM flow_versions"
                    " WHERE flow_id = :flow_id AND version = :version"
                ),
                {"flow_id": flow_id, "version": flow_version},
            )
        ).first()
    if row is None:
        raise ApiError(
            409, "conflict", f"flow {flow_id} version {flow_version} is no longer stored"
        )
    return FlowDefinition.model_validate(row.definition)


@router.post("/runs/{run_id}/replay", dependencies=[scope("run:flow")])
async def replay_run(
    run_id: str, body: ReplayIn, response: Response, deps: DepsDep, context: V1AuthDep
) -> RunDetail:
    """Re-run an existing run from one node (WS1 partial execution over `/v1`).
    Every step feeding `from_step` is replayed from the *original* run's recorded
    output as a pinned input — so it does not re-execute — while `from_step` and
    everything downstream run fresh. The replay is a brand-new run carrying a
    definition snapshot (`flow_version = 0`, the same shape as an editor
    test-run); the original run is never mutated. Returns 202 with the new run;
    follow it on `GET /v1/runs/{id}/stream`.

    422 if `from_step` is not in the flow, or an upstream step it depends on has
    no recorded output in the original run (nothing to pin — you can only replay
    from a node whose inputs were actually produced)."""
    if deps.object_store is None:
        raise ApiError(500, "internal", "object store is unavailable")
    if deps.temporal is None:
        raise ApiError(500, "internal", "temporal is unavailable")

    async with _tx(deps) as conn:
        orig = (
            await conn.execute(
                text(
                    "SELECT r.flow_id, r.flow_version, f.flow_type, f.task_queue"
                    " FROM runs r JOIN flows f ON f.id = r.flow_id WHERE r.id = :id"
                ),
                {"id": run_id},
            )
        ).first()
    if orig is None:
        raise ApiError(404, "not_found", f"run {run_id} not found")
    if orig.flow_type == "crew":
        raise ApiError(409, "conflict", "crew runs replay through conversations, not this endpoint")

    definition = await _load_run_definition(deps, run_id, str(orig.flow_id), int(orig.flow_version))
    manifests = {name: impl.manifest for name, impl in deps.registry.nodes().items()}
    if all(node.id != body.from_step for node in definition.nodes):
        raise ApiError(
            422, "validation_error", f"step {body.from_step!r} is not in this run's flow"
        )

    included, boundary = partial_run_nodes(definition, manifests, body.from_step)
    # Boundary pins keep the cut-set wired; also pin every other completed
    # ancestor so `$node('…')` in downstream prompts still resolves (WS1
    # partial runs only execute from_step+downstream, so farther upstream
    # must arrive as pins, not re-runs).
    pin_ids = set(boundary)
    for node in definition.nodes:
        if node.id in included:
            continue
        pin_ids.add(node.id)
    pinned: dict[str, list[Item]] = {}
    missing: list[str] = []
    for node_id in sorted(pin_ids):
        doc = await deps.object_store.get_json(step_output_key(deps.workspace_id, run_id, node_id))
        if not isinstance(doc, dict):
            if node_id in boundary:
                missing.append(node_id)
            continue
        # If/Switch record branch ports (`true`/`false`), not always `main`.
        raw_items = doc.get("main")
        if not raw_items:
            raw_items = doc.get("true") or doc.get("false") or []
        if not raw_items and node_id in boundary:
            missing.append(node_id)
            continue
        if not raw_items:
            continue
        pinned[node_id] = [Item.model_validate(raw) for raw in raw_items]
    if missing:
        raise ApiError(
            422,
            "validation_error",
            f"cannot replay from {body.from_step!r}: upstream steps have no recorded output",
            detail=[
                f"step {node_id!r} has no recorded output in run {run_id}" for node_id in missing
            ],
        )

    replay_def = definition.model_copy(update={"pinned_data": {**definition.pinned_data, **pinned}})
    new_run_id = str(uuid7())
    snapshot_key = draft_definition_key(deps.workspace_id, new_run_id)
    await deps.object_store.put_json(
        snapshot_key, replay_def.model_dump(mode="json", by_alias=True)
    )
    await deps.object_store.put_json(
        run_options_key(deps.workspace_id, new_run_id), {"start_node_id": body.from_step}
    )
    async with _tx(deps) as conn:
        await check_budget(conn, deps.workspace_id)  # P4.9: a replay spends real tokens
        await check_concurrency(conn, deps.workspace_id)  # P9.7: advisory-lock exact
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status,"
                " trigger_type, input_ref)"
                " VALUES (:id, :ws, :flow_id, 0, 'queued', 'api', :input_ref)"
            ),
            {
                "id": new_run_id,
                "ws": deps.workspace_id,
                "flow_id": str(orig.flow_id),
                "input_ref": snapshot_key,
            },
        )
        # SEC-H1: a replay is a fresh run trigger; carry what it replays.
        await record_audit(
            conn,
            _audit_ctx(deps, context),
            action="run.trigger",
            target_type="flow",
            target_id=str(orig.flow_id),
            metadata={
                "run_id": new_run_id,
                "trigger": "api",
                "surface": "v1",
                "replay_of": run_id,
                "from_step": body.from_step,
            },
        )

    with contextlib.suppress(WorkflowAlreadyStartedError):  # idempotent retry
        await deps.temporal.start_workflow(
            PipelineWorkflow.run,
            RunInput(
                run_id=new_run_id,
                flow_id=str(orig.flow_id),
                flow_version=0,
                workspace_id=deps.workspace_id,
            ),
            id=f"run-{new_run_id}",
            task_queue=str(orig.task_queue),
        )
    response.status_code = 202
    return await _fetch_run_detail(deps, new_run_id)


# -- conversations (§6.9) ----------------------------------------------------


class ConversationCreate(BaseModel):
    flow_id: str
    # SEC-F3 preview: bind the thread to a synthetic end user so its runs count
    # as untrusted-channel — the builder can exercise the §6.8 approval gate
    # from the editor test chat exactly as a real customer channel would
    # (P10.11/CW6). Off by default; real untrusted channels bind their own end
    # user. Making a run untrusted only *adds* the approval gate, never removes
    # one, so this is always safe to honour.
    simulate_untrusted: bool = False


class ConversationOut(BaseModel):
    id: str
    flow_id: str
    current_workflow_id: str | None
    created_at: datetime


class MessageIn(BaseModel):
    """A chat reply, or — for a run parked on a §6.8 approval gate — an
    explicit decision (`content` doubles as the reject/respond message,
    `edited_args` substitutes the tool arguments for `edit`)."""

    content: str = ""
    decision: HumanDecision | None = None
    edited_args: dict[str, Any] | None = None


class MessageAccepted(BaseModel):
    run_id: str


def _conversation_out(row: Any) -> ConversationOut:
    return ConversationOut(
        id=str(row.id),
        flow_id=str(row.flow_id),
        current_workflow_id=row.current_workflow_id,
        created_at=row.created_at,
    )


@router.post("/conversations", status_code=201, dependencies=[scope("run:flow")])
async def create_conversation(body: ConversationCreate, deps: DepsDep) -> ConversationOut:
    """One durable chat thread on a crew flow (§6.12: the conversation
    outlives every workflow it routes to)."""
    async with _tx(deps) as conn:
        flow = (
            await conn.execute(
                text("SELECT id, flow_type FROM flows WHERE id = :id"), {"id": body.flow_id}
            )
        ).first()
        if flow is None:
            raise ApiError(404, "not_found", f"flow {body.flow_id} not found")
        if flow.flow_type != "crew":
            raise ApiError(409, "conflict", "conversations require a crew flow")
        conversation_id = str(uuid7())
        await conn.execute(
            text(
                "INSERT INTO conversations (id, workspace_id, flow_id, preview_untrusted)"
                " VALUES (:id, :workspace_id, :flow_id, :preview_untrusted)"
            ),
            {
                "id": conversation_id,
                "workspace_id": deps.workspace_id,
                "flow_id": body.flow_id,
                "preview_untrusted": body.simulate_untrusted,
            },
        )
        row = (
            await conn.execute(
                text(
                    "SELECT id, flow_id, current_workflow_id, created_at"
                    " FROM conversations WHERE id = :id"
                ),
                {"id": conversation_id},
            )
        ).first()
    return _conversation_out(row)


@router.get("/conversations/{conversation_id}", dependencies=[scope("read:runs")])
async def get_conversation(conversation_id: str, deps: DepsDep) -> ConversationOut:
    async with _tx(deps) as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT id, flow_id, current_workflow_id, created_at"
                    " FROM conversations WHERE id = :id"
                ),
                {"id": conversation_id},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"conversation {conversation_id} not found")
    return _conversation_out(row)


async def _publish_human_message(deps: V1Deps, run_id: str, message: HumanMessage) -> None:
    """§17.4 `human_message` on the lifecycle stream when a human replies."""
    if deps.events is None:
        return
    if message.decision is not None:
        payload = {
            "decision": message.decision,
            "message": message.content,
            "edited_args": message.edited_args,
        }
        content = json.dumps(payload)
    else:
        content = message.content
    if not content:
        return
    await deps.events.publish(
        HumanMessageEvent(
            run_id=run_id,
            seq=0,
            ts=datetime.now(UTC),
            content=content,
        ),
        workspace_id=deps.workspace_id,
    )


async def route_conversation_message(
    conn: AsyncConnection,
    deps: V1Deps,
    conversation_id: str,
    message: HumanMessage,
    audit_ctx: "WorkspaceContext",
    *,
    surface: str,
) -> str:
    """§6.9 conversation routing core — shared by the `/v1/conversations`
    endpoint and the WS6 widget runtime. The caller owns the transaction (and
    its RLS context) and publishes the human message after commit; this
    row-locks the thread, signals a live workflow or starts a fresh
    `CrewWorkflow` bound to the same thread, audits a run that *starts*, and
    returns the run id. `surface` labels the audit row (studio/v1/widget)."""
    if deps.temporal is None:
        raise ApiError(500, "internal", "temporal is unavailable")
    # 1. Row lock — serializes racing messages (message-vs-message).
    row = (
        await conn.execute(
            text(
                "SELECT c.id, c.flow_id, c.current_workflow_id, c.end_user_id,"
                " c.preview_untrusted, f.task_queue, f.draft_definition, v.version"
                " FROM conversations c"
                " JOIN flows f ON f.id = c.flow_id"
                " LEFT JOIN flow_versions v ON v.id = f.active_version_id"
                " WHERE c.id = :id FOR UPDATE OF c"
            ),
            {"id": conversation_id},
        )
    ).first()
    if row is None:
        raise ApiError(404, "not_found", f"conversation {conversation_id} not found")
    workflow_id: str | None = row.current_workflow_id
    # 2. Live pointer -> signal; NotFound/AlreadyCompleted -> stale
    #    pointer, fall through (message-vs-completion).
    if workflow_id is not None:
        try:
            await deps.temporal.get_workflow_handle(workflow_id).signal(
                CrewWorkflow.human_input, message
            )
        except RPCError as error:
            if error.status != RPCStatusCode.NOT_FOUND:
                raise
            workflow_id = None
    # 3. No (live) workflow -> create the run and start one.
    if workflow_id is None:
        # B4-5/R2-F-005: an unpublished crew has no `active_version_id` to
        # pin a run to. Studio's Test chat gets the same escape hatch the
        # pipeline editor's draft test-run already has (§6.2) — snapshot the
        # draft into the object store and run it under the `flow_version = 0`
        # sentinel `CrewActivities._definition` already knows how to read
        # (packages/engine/tamtree_engine/activities/crew.py). Scoped to
        # `surface == "studio"` only: a `/v1` API-key caller or a widget
        # visitor must still target a published crew — untested draft
        # behaviour must never run in response to traffic the builder isn't
        # watching.
        version = row.version
        draft_snapshot = None
        if version is None:
            if surface != "studio":
                raise ApiError(409, "conflict", f"flow {row.flow_id} has no published version")
            if not row.draft_definition:
                raise ApiError(409, "conflict", f"flow {row.flow_id} has no draft definition")
            if deps.object_store is None:
                raise ApiError(500, "internal", "object store is unavailable")
            version = 0
            draft_snapshot = row.draft_definition
        # P4.9: a fresh CrewWorkflow is a new run — gate it; a signal to
        # a live workflow rides on (the kill-switch cancels in-flight).
        await check_budget(conn, deps.workspace_id)
        # P9.7: same rule for the concurrent-run quota — this transaction
        # also carries the INSERT, so the advisory lock covers it.
        await check_concurrency(conn, deps.workspace_id)
        run_id = str(uuid7())
        if draft_snapshot is not None:
            assert deps.object_store is not None
            await deps.object_store.put_json(
                draft_definition_key(deps.workspace_id, run_id), draft_snapshot
            )
        await conn.execute(
            text(
                "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status,"
                " trigger_type, conversation_id)"
                " VALUES (:id, :workspace_id, :flow_id, :version, 'queued', 'chat',"
                " :conversation_id)"
            ),
            {
                "id": run_id,
                "workspace_id": deps.workspace_id,
                "flow_id": str(row.flow_id),
                "version": version,
                "conversation_id": conversation_id,
            },
        )
        # SEC-H1 run trigger — only a message that *starts* a run is a
        # trigger; a signal into a live workflow is input to an already
        # audited run.
        await record_audit(
            conn,
            audit_ctx,
            action="run.trigger",
            target_type="conversation",
            target_id=conversation_id,
            metadata={"run_id": run_id, "trigger": "chat", "surface": surface},
        )
        workflow_id = f"conv-{conversation_id}-{run_id}"
        with contextlib.suppress(WorkflowAlreadyStartedError):
            await deps.temporal.start_workflow(
                CrewWorkflow.run,
                CrewRunInput(
                    run_id=run_id,
                    flow_id=str(row.flow_id),
                    flow_version=version,
                    workspace_id=deps.workspace_id,
                    conversation_id=conversation_id,
                    # SEC-F3: an end-user identity (a real customer channel)
                    # or the editor-preview marker makes the run
                    # untrusted-channel; API-key traffic is trusted.
                    untrusted_channel=row.end_user_id is not None or row.preview_untrusted,
                    # P6.4: carry the end user so the crew recalls their
                    # memory (block ⑤) and extraction runs at finalize.
                    end_user_id=(str(row.end_user_id) if row.end_user_id is not None else None),
                    # §6.12 scenario 3: if the thread holds a pending
                    # interrupt from a torn-down workflow, the fresh
                    # workflow resumes it with this payload.
                    resume_value=message.resume_payload(),
                ),
                id=workflow_id,
                task_queue=str(row.task_queue),
            )
        await conn.execute(
            text(
                "UPDATE conversations SET current_workflow_id = :workflow_id,"
                " last_active_at = now(), updated_at = now() WHERE id = :id"
            ),
            {"workflow_id": workflow_id, "id": conversation_id},
        )
    else:
        run_id = workflow_id.removeprefix(f"conv-{conversation_id}-")
        await conn.execute(
            text(
                "UPDATE conversations SET last_active_at = now(), updated_at = now() WHERE id = :id"
            ),
            {"id": conversation_id},
        )
    return run_id


@router.post(
    "/conversations/{conversation_id}/message",
    status_code=202,
    dependencies=[scope("run:flow")],
)
async def post_conversation_message(
    conversation_id: str, body: MessageIn, deps: DepsDep, context: V1AuthDep
) -> MessageAccepted:
    """§6.9 conversation routing, implemented exactly: the row lock
    serializes racing messages; a live workflow gets the `human_input`
    signal; a NULL or stale pointer starts a fresh `CrewWorkflow` bound to
    the same thread."""
    if deps.temporal is None:
        raise ApiError(500, "internal", "temporal is unavailable")
    message = HumanMessage(
        content=body.content, decision=body.decision, edited_args=body.edited_args
    )
    audit_ctx = _audit_ctx(deps, context)
    surface = "studio" if audit_ctx.principal.startswith("user:") else "v1"
    async with _tx(deps) as conn:
        run_id = await route_conversation_message(
            conn, deps, conversation_id, message, audit_ctx, surface=surface
        )
    await _publish_human_message(deps, run_id, message)
    return MessageAccepted(run_id=run_id)


class RunDecisionIn(BaseModel):
    """One answer to a run parked on a §6.8 approval gate. `node_id` names the
    gate being answered — carried so a client that raced a resume is answering
    something it can still identify, and so the audit row says *what* was
    approved rather than only that something was."""

    node_id: str
    decision: Literal["approve", "reject"]
    message: str = ""


@router.post("/runs/{run_id}/human", status_code=202, dependencies=[scope("run:flow")])
async def post_run_decision(
    run_id: str, body: RunDecisionIn, deps: DepsDep, context: V1AuthDep
) -> MessageAccepted:
    """Answer a pipeline run parked on an approval gate.

    The crew path for this is `POST /v1/conversations/{id}/message` — a
    pipeline has no conversation to hang a reply off, so the decision is
    addressed to the run itself. Everything below it is the same mechanism:
    the same `human_input` signal, the same `HumanMessage` payload, so the
    cross-run approval inbox (§16, post-v1) has one thing to build on.

    409, never a silent no-op, when the run is not parked: an approval that
    arrives after someone else answered, or after the gate timed out, must
    tell the caller so rather than accepting a decision that changed nothing.
    Two reviewers racing is the expected case, not an edge case.
    """
    if deps.temporal is None:
        raise ApiError(500, "internal", "temporal is unavailable")
    audit_ctx = _audit_ctx(deps, context)
    message = HumanMessage(
        decision=body.decision,
        content=body.message,
        # SEC-H1: attribution comes from the authenticated caller, never from
        # the request body — "approved by" is the point of an approval gate.
        decided_by=audit_ctx.principal,
    )
    async with _tx(deps) as conn:
        row = (
            await conn.execute(text("SELECT id, status FROM runs WHERE id = :id"), {"id": run_id})
        ).first()
        if row is None:  # RLS already scoped the read to this workspace
            raise ApiError(404, "not_found", f"run {run_id} not found")
        if row.status != "awaiting_human":
            raise ApiError(
                409, "conflict", f"run {run_id} is not waiting for anyone (status {row.status})"
            )
        try:
            await deps.temporal.get_workflow_handle(f"run-{run_id}").signal(
                PipelineWorkflow.human_input, message
            )
        except RPCError as error:
            if error.status != RPCStatusCode.NOT_FOUND:
                raise
            # The row still says parked but the execution is gone — the same
            # stale-pointer shape the conversation router handles, and the same
            # answer: tell the caller instead of pretending it landed.
            raise ApiError(
                409, "conflict", f"run {run_id} is no longer waiting for a decision"
            ) from error
        await record_audit(
            conn,
            audit_ctx,
            action="run.approval",
            target_type="run",
            target_id=run_id,
            metadata={"node_id": body.node_id, "decision": body.decision},
        )
    await _publish_human_message(deps, run_id, message)
    return MessageAccepted(run_id=run_id)


async def cancel_run(run_id: str, deps: DepsDep, context: V1AuthDep) -> MessageAccepted:
    """A person asking a run to stop (P0 gap: the engine has modelled
    `cancelled` since P4.9 — the budget kill-switch, an approval gate's own
    timeout — but nothing let a *person* ask for it; a runaway or simply
    wrong run had no way to be killed).

    Requests Temporal's own workflow cancellation; the workflow's T2.1
    catch-all (`PipelineWorkflow`/`CrewWorkflow`'s outer `except
    CancelledError`) finalizes the run row once cancellation is delivered —
    this call does not wait for that, the same async contract `/human`
    already has. Studio-only (no `/v1` route): an operator action, same
    surface as reading a step's output.
    """
    if deps.temporal is None:
        raise ApiError(500, "internal", "temporal is unavailable")
    audit_ctx = _audit_ctx(deps, context)
    async with _tx(deps) as conn:
        row = (
            await conn.execute(
                text("SELECT id, status, conversation_id FROM runs WHERE id = :id"),
                {"id": run_id},
            )
        ).first()
        if row is None:  # RLS already scoped the read to this workspace
            raise ApiError(404, "not_found", f"run {run_id} not found")
        if row.status in TERMINAL_STATUSES:
            raise ApiError(
                409, "conflict", f"run {run_id} has already finished (status {row.status})"
            )
        # A conversation-routed run (chat: studio Test Chat, `/v1/conversations`,
        # the widget) executes as a `CrewWorkflow` under `conv-{conversation_id}-
        # {run_id}` (`route_conversation_message`'s deterministic id), not
        # `run-{run_id}` — that convention is for a directly-started run (a
        # pipeline test-run, a sync `/v1` trigger). Get the wrong one and this
        # always 409s a live chat run as "no longer running".
        workflow_id = (
            f"conv-{row.conversation_id}-{run_id}"
            if row.conversation_id is not None
            else f"run-{run_id}"
        )
        try:
            await deps.temporal.get_workflow_handle(workflow_id).cancel()
        except RPCError as error:
            if error.status != RPCStatusCode.NOT_FOUND:
                raise
            # Same stale-pointer shape `/human` handles: the row says live but
            # the execution is gone — tell the caller instead of a silent no-op.
            raise ApiError(
                409, "conflict", f"run {run_id}'s execution is no longer running"
            ) from error
        await record_audit(
            conn,
            audit_ctx,
            action="run.cancel",
            target_type="run",
            target_id=run_id,
            metadata={},
        )
    return MessageAccepted(run_id=run_id)


@router.get("/openapi.json", include_in_schema=False)
async def openapi_v1(request: Request) -> JSONResponse:
    """The §11.1 committed-snapshot schema: `/v1` paths only."""
    schema = dict(request.app.openapi())
    schema["paths"] = {
        path: spec for path, spec in schema["paths"].items() if path.startswith("/v1")
    }
    return JSONResponse(schema)
