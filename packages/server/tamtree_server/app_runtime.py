"""The control plane's half of the App Runtime (D16, §17.6, batch 3).

`GrpcWorkspaceRuntime` (batch 1) knows how to dial a runtime and `run_code`
(batch 2) knows how to execute in one. Neither knows *which* runtime, or
whether this workspace is allowed one — those are control-plane questions, and
this module is where they are answered, once, for every surface that asks:

* **the dispatch path** — `PostgresEndpointResolver` turns a workspace id into
  the endpoint the driver dials, or `None`, which the driver treats as a refusal
  and never as a reason to run the code somewhere weaker;
* **admission** — `evaluate_lift()` answers SEC-D3's lift condition for a
  workspace: entitlement (a), a healthy runtime speaking a contract major we
  know (b), and the isolation floor (c). Publish, the studio's Run Code, and the
  admin surface all read the same answer, so the three cannot drift into
  disagreeing about whether a workspace may run code.

**Nothing is cached.** SEC-D3 says the lift is re-evaluated at admission and
never held per deployment, and the reason is the failure it prevents: a
workspace whose runtime went unhealthy an hour ago must lose `code_node` on its
next publish, not on the next redeploy. Each evaluation is one primary-key
lookup on a workspace-scoped connection.

**Self-report is not proof.** The isolation floor here is read from what the pod
said about itself in its last health response. The proof is the escape suite
(batch 5) and the pod spec the reconciler applies (batch 3's Helm work) — this
check exists to refuse the case where the pod *knows* it is running without the
floor, which is a real state (a cluster with no gVisor `runtimeClass` installed
silently schedules on the default one) and a cheap one to catch.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_sdk.hooks import EntitlementGate
from tamtree_sdk.workspace_runtime import CONTRACT_MAJOR, RuntimeEndpoint

__all__ = [
    "APP_RUNTIME_FEATURE",
    "STATUS_DEPROVISIONING",
    "STATUS_FAILED",
    "STATUS_PROVISIONING",
    "STATUS_READY",
    "STATUS_REQUESTED",
    "STATUS_SLEEPING",
    "STATUS_UNHEALTHY",
    "LiftDecision",
    "PostgresEndpointResolver",
    "WorkspaceRuntime",
    "build_channel_credentials",
    "evaluate_lift",
    "isolation_shortfall",
    "load_runtime",
]

#: The entitlement key SEC-D3 (a) checks. Named for the capability, not the
#: tier: if product names the plan something else, the plan's mapping changes
#: and this key does not.
APP_RUNTIME_FEATURE = "app_runtime"

STATUS_REQUESTED = "requested"
STATUS_PROVISIONING = "provisioning"
STATUS_READY = "ready"
STATUS_SLEEPING = "sleeping"
STATUS_UNHEALTHY = "unhealthy"
STATUS_DEPROVISIONING = "deprovisioning"
STATUS_FAILED = "failed"

#: The `runtimeClass` values that count as a kernel boundary. `runsc` is
#: gVisor's own binary name and the value most charts use; `gvisor` is the
#: RuntimeClass name Kubernetes distributions ship. Anything else — including
#: an empty string, which is what a pod on the default class reports — is not a
#: boundary between hostile tenants, whatever else it may be.
KERNEL_ISOLATED_CLASSES = frozenset({"gvisor", "runsc"})

_COLUMNS = (
    "workspace_id, status, status_reason, endpoint, contract_version, agent_version,"
    " image_digest, isolation, cpu_millis, memory_mb, max_timeout_s, idle_gc_seconds,"
    " last_health_at, last_used_at, status_since, created_at, updated_at"
)


@dataclass(frozen=True)
class WorkspaceRuntime:
    """One row of `workspace_runtimes` — what the control plane last knew about
    this workspace's runtime. Observed state, not desired: `status` is what the
    reconciler saw, and every reader treats anything but `ready` as "not now"."""

    workspace_id: str
    status: str
    status_reason: str | None
    endpoint: str | None
    contract_version: int | None
    agent_version: str | None
    image_digest: str | None
    isolation: dict[str, Any]
    cpu_millis: int
    memory_mb: int
    max_timeout_s: int
    idle_gc_seconds: int
    last_health_at: datetime | None
    last_used_at: datetime | None
    #: When the current `status` began. Distinct from `updated_at`, which moves
    #: on every reconcile tick: this is what makes "stuck provisioning" a
    #: question with an answer.
    status_since: datetime
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class LiftDecision:
    """Whether SEC-D3's prohibition is lifted for this workspace, and why not.

    `reason` is written for the person who will read it — a workspace admin in
    the App Runtime panel, an operator in an audit row — so it names the
    condition that failed rather than restating the rule.
    """

    lifted: bool
    reason: str | None = None
    #: The runtime's status when there is a row, for the surfaces that show it.
    status: str | None = None
    entitled: bool = False


def isolation_shortfall(isolation: dict[str, Any] | None) -> str | None:
    """SEC-D3 (c) against the pod's last `IsolationReport`, or why not.

    The report carries what the pod can observe about itself. The two floor
    elements it cannot — the per-workspace scoped Secret and the absence of
    platform credentials — are properties of the spec the reconciler applies,
    guaranteed at provisioning time rather than asserted at admission, because
    a pod claiming it holds no credentials would be believing a compromised
    process about its own compromise.
    """
    if not isolation:
        return "its runtime has not reported its isolation posture yet"
    runtime_class = str(isolation.get("runtime_class") or "").strip().lower()
    if runtime_class not in KERNEL_ISOLATED_CLASSES:
        return "its runtime is not running under a kernel-isolating runtimeClass"
    if not isolation.get("network_policy_enforced"):
        return "its runtime reports no default-deny network policy"
    if not isolation.get("seccomp_enforced"):
        return "its runtime reports no seccomp profile"
    if not isolation.get("read_only_root_fs"):
        return "its runtime reports a writable root filesystem"
    return None


async def load_runtime(conn: AsyncConnection, workspace_id: str) -> WorkspaceRuntime | None:
    """This workspace's runtime row, or `None` when it has none.

    The connection is already workspace-scoped by the caller (`app.workspace_id`
    is set), so RLS — not a WHERE clause someone could forget — is what keeps
    another tenant's endpoint invisible. The `workspace_id` predicate is still
    written, because a row read without one is a row that depends on a session
    variable being set correctly to be correct at all.
    """
    row = (
        await conn.execute(
            text(f"SELECT {_COLUMNS} FROM workspace_runtimes WHERE workspace_id = :ws"),
            {"ws": workspace_id},
        )
    ).first()
    if row is None:
        return None
    return WorkspaceRuntime(
        workspace_id=str(row.workspace_id),
        status=str(row.status),
        status_reason=row.status_reason,
        endpoint=row.endpoint,
        contract_version=row.contract_version,
        agent_version=row.agent_version,
        image_digest=row.image_digest,
        isolation=dict(row.isolation or {}),
        cpu_millis=int(row.cpu_millis),
        memory_mb=int(row.memory_mb),
        max_timeout_s=int(row.max_timeout_s),
        idle_gc_seconds=int(row.idle_gc_seconds),
        last_health_at=row.last_health_at,
        last_used_at=row.last_used_at,
        status_since=row.status_since,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def runtime_refusal(runtime: WorkspaceRuntime | None, *, contract_major: int) -> str | None:
    """SEC-D3 (b) and (c) against one row, or why the runtime cannot take work.

    Split out from `evaluate_lift` because the dispatch path asks exactly this
    question and has no entitlement to check: by the time a step is dispatching,
    admission has already answered (a).
    """
    if runtime is None:
        return "no App Runtime is provisioned for this workspace"
    if runtime.status != STATUS_READY:
        # Every non-ready state lands here, including `sleeping`: waking a
        # scaled-to-zero runtime is the reconciler's job (batch 3's scale-to-zero
        # work), and until it reports `ready` there is nothing to dispatch to.
        return runtime.status_reason or f"its App Runtime is {runtime.status}, not ready"
    if not runtime.endpoint:
        return "its App Runtime is ready but has no address"
    if runtime.contract_version != contract_major:
        # Refused rather than probed, for the reason the client refuses it on
        # the wire: negotiating around a version mismatch is how tenant code
        # ends up dispatched to something we do not understand.
        return (
            f"its App Runtime speaks contract v{runtime.contract_version}"
            f" and this build speaks v{contract_major}"
        )
    return isolation_shortfall(runtime.isolation)


async def evaluate_lift(
    engine: AsyncEngine,
    gate: EntitlementGate,
    workspace_id: str,
    *,
    contract_major: int = CONTRACT_MAJOR,
) -> LiftDecision:
    """SEC-D3's lift condition, all three parts, for one workspace.

    Order matters for what a caller is told: the entitlement is checked first
    because "your plan does not include this" is a different conversation from
    "your runtime is unhealthy", and a workspace without the entitlement should
    not learn the state of a runtime it is not allowed to have.
    """
    entitled = await gate.check(workspace_id, APP_RUNTIME_FEATURE)
    if not entitled:
        return LiftDecision(
            lifted=False, reason="this workspace's plan does not include the App Runtime"
        )
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        runtime = await load_runtime(conn, workspace_id)
    refusal = runtime_refusal(runtime, contract_major=contract_major)
    return LiftDecision(
        lifted=refusal is None,
        reason=refusal,
        status=runtime.status if runtime is not None else None,
        entitled=True,
    )


class PostgresEndpointResolver:
    """Workspace → runtime endpoint, from `workspace_runtimes` (the hosted
    shape). The `StaticEndpointResolver` it replaces answers the same question
    with one address for the whole deployment, which is only ever correct where
    the whole deployment is one tenant.

    Returns `None` for every workspace whose runtime cannot take work — no row,
    not ready, wrong contract major, below the isolation floor. The driver turns
    that into a failed step with an operator-legible message, which is the
    behaviour SEC-D3 requires and the reason this resolver deliberately has no
    fallback to hand back.
    """

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        credentials: Any | None = None,
        contract_major: int = CONTRACT_MAJOR,
    ) -> None:
        self._engine = engine
        # In-cluster mTLS material (edge ⑦), built once at boot by the caller.
        # `None` is the Compose/self-host case and the test case; the channel is
        # then insecure, which is why the hosted profile is the only place this
        # resolver is wired without one being required of it later.
        self._credentials = credentials
        self._contract_major = contract_major

    async def resolve(self, workspace_id: str) -> RuntimeEndpoint | None:
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            runtime = await load_runtime(conn, workspace_id)
        if runtime is None or not runtime.endpoint:
            return None
        if runtime_refusal(runtime, contract_major=self._contract_major) is not None:
            return None
        return RuntimeEndpoint(target=runtime.endpoint, credentials=self._credentials)


def build_channel_credentials(settings: Any) -> Any | None:
    """Edge ⑦'s client half: the mTLS material every dial to a runtime carries.

    Three files, all three or none — the platform CA that signs the runtime
    pods' server certificates, and this worker's own certificate and key, which
    the pod's Envoy sidecar requires (`require_client_certificate`). Built once
    at boot and shared by the two things that dial a pod: the dispatch path's
    `PostgresEndpointResolver` and the reconciler's health probe. One object
    means the reconciler cannot end up trusting a runtime the dispatch path
    would refuse to speak to.

    **Hosted refuses to boot without it.** Elsewhere `None` is a legitimate
    answer — a Compose profile on a private network, a `kind` cluster, a test —
    and the channel is then insecure, which is exactly what it looks like. What
    must not happen is a hosted deployment quietly dialing tenant runtimes in
    plaintext because a path was mistyped, so a partial configuration is an
    error rather than a downgrade.
    """
    ca = (getattr(settings, "app_runtime_ca_file", "") or "").strip()
    cert = (getattr(settings, "app_runtime_cert_file", "") or "").strip()
    key = (getattr(settings, "app_runtime_key_file", "") or "").strip()
    supplied = [bool(ca), bool(cert), bool(key)]
    if not any(supplied):
        if settings.is_hosted_profile():
            raise RuntimeError(
                "hosted multi-tenant requires mTLS to the App Runtime: set "
                "TAMTREE_APP_RUNTIME_CA_FILE, TAMTREE_APP_RUNTIME_CERT_FILE and "
                "TAMTREE_APP_RUNTIME_KEY_FILE (SEC-D3, edge ⑦)"
            )
        return None
    if not all(supplied):
        raise RuntimeError(
            "App Runtime mTLS needs all three of TAMTREE_APP_RUNTIME_CA_FILE, "
            "TAMTREE_APP_RUNTIME_CERT_FILE and TAMTREE_APP_RUNTIME_KEY_FILE — "
            "a partial configuration would dial tenant runtimes unauthenticated"
        )
    import grpc

    return grpc.ssl_channel_credentials(
        root_certificates=Path(ca).read_bytes(),
        private_key=Path(key).read_bytes(),
        certificate_chain=Path(cert).read_bytes(),
    )
