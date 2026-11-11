"""`GrpcWorkspaceRuntime` — the App Runtime client (§17.6 driver model, D16).

The second `ToolRuntime` driver. It runs the same Code node the subprocess
driver runs, except the code executes in a per-workspace pod reached over mTLS
gRPC (edge ⑦) instead of in a child process on this worker. Everything above it
is unchanged: same `execute()` signature, same `ToolResult`, same idempotency
rule, same limits — which is the entire reason a driver can be swapped at all.

Three properties this module exists to hold:

* **It never falls back.** A workspace with no provisioned runtime, an
  unreachable pod, or an agent speaking a contract major we do not know gets a
  failed step with an operator-legible message. Quietly running the code on the
  subprocess runtime instead would defeat SEC-D3, which is the whole control.
* **It is not a sandbox.** No isolation decision is made here. The pod's
  runtimeClass, NetworkPolicy and scoped secret are the boundary; this file is
  a client that dials it and normalises the reply.
* **It costs the kernel nothing.** `grpcio` and the generated stubs are an
  optional extra (`tamtree-kernel[runtime-client]`), imported lazily on first
  dispatch, so a zero-extension kernel still boots with neither installed
  (§20.1).
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar, Final, Protocol, runtime_checkable

from tamtree_exec.sandbox import MAX_PAYLOAD_BYTES
from tamtree_plugin_sdk.tools import BinaryPutter, ToolLimits, ToolResult, ToolSpec

__all__ = [
    "APP_WAKE_BUDGET_S",
    "CLIENT_NOT_INSTALLED",
    "CODE_ISOLATION_UNAVAILABLE",
    "CONTRACT_MAJOR",
    "NO_APP_RUNTIME_CONFIGURED",
    "NO_WORKSPACE_RUNTIME",
    "EndpointResolver",
    "GrpcWorkspaceRuntime",
    "RuntimeEndpoint",
    "StaticEndpointResolver",
    "is_runtime_configuration_refusal",
]

#: The contract major this client speaks. An agent advertising anything else in
#: its health response is refused rather than probed: a client that negotiates
#: around a version mismatch is a client that will one day dispatch tenant code
#: to something it does not understand.
CONTRACT_MAJOR = 1

#: How long an App step's deadline may be spent waiting for that App's own pod
#: to start serving, on top of the step's own timeout.
#:
#: D-RT10 (a) puts a published version in a Deployment of its own, so the first
#: call after a publish — and, once App idle-GC ships, the first call after a
#: quiet period — arrives while the pod is still rolling out. Until now that was
#: a failed run: `retry_on_fail` is off by default, so "this App's runtime is
#: not running yet" ended the step at the first attempt.
#:
#: The wait is granted here and *spent by the agent*, which is the only process
#: with a route to the App's pod. Granting it means one thing only: the client
#: deadline for an App step is widened by this much, so the waiting comes out of
#: slack rather than out of the step's own `timeout_s`. An agent that finds no
#: slack waits not at all, which is exactly the behaviour before this existed.
#:
#: 30 s covers a rollout and an image pull from a warm node. It is deliberately
#: not the workspace runtime waker's 90 s: that wait happens off the step's
#: critical path, and this one holds a worker slot while someone watches a
#: spinner.
APP_WAKE_BUDGET_S = 30.0

#: The three ways a step can fail because this *deployment* is not set up to run
#: it, as opposed to the step itself going wrong. They are constants rather than
#: sentences typed at the point of refusal because a node has to be able to tell
#: them apart from an execution failure: a configuration gap is non-retryable and
#: the operator's to fix, so it is surfaced verbatim as a `NodeConfigurationError`
#: rather than buried under an error ref and a retry budget.
CLIENT_NOT_INSTALLED: Final = (
    "the App Runtime client is not installed on this worker — "
    "install tamtree-kernel[runtime-client]"
)
NO_WORKSPACE_RUNTIME: Final = (
    "no App Runtime is provisioned for this workspace, so this step cannot run here"
)
#: Reached when an App step lands on the subprocess driver — which happens only
#: where no App Runtime was configured at all, because an App has nowhere weaker
#: to fall back to (the image Pipeline B built *is* the App).
NO_APP_RUNTIME_CONFIGURED: Final = (
    "this deployment has no App Runtime configured, so App steps cannot run here — "
    "configure one, or ask whoever operates this Tamtree to"
)

#: E4 (code-execution-independent): a network-off code step on a host that
#: cannot put it in an empty network namespace. One rule for every code path,
#: and no silent fallback to the in-process guards; the fix is the operator's.
CODE_ISOLATION_UNAVAILABLE: Final = (
    "this server can't isolate code from the network, so code steps can't run here — "
    "the code executor service (TAMTREE_CODE_EXECUTOR_URL) runs them isolated"
)

_CONFIGURATION_REFUSALS: Final = frozenset(
    {
        CLIENT_NOT_INSTALLED,
        NO_WORKSPACE_RUNTIME,
        NO_APP_RUNTIME_CONFIGURED,
        CODE_ISOLATION_UNAVAILABLE,
    }
)


def is_runtime_configuration_refusal(error: str | None) -> bool:
    """Is this failed `ToolResult` the deployment's fault rather than the step's?

    A node asks this to decide *how* to fail. Everything else a driver returns is
    a step that ran and went wrong — retryable, and the flow author's to read. A
    configuration refusal is neither: no attempt two will change it, and the
    person who can fix it is not the person watching the run."""
    return error in _CONFIGURATION_REFUSALS


@dataclass(frozen=True)
class RuntimeEndpoint:
    """Where a workspace's runtime answers, and how to trust it.

    `credentials` is a `grpc.ChannelCredentials` when the caller has one — the
    in-cluster mTLS material. It is deliberately typed loosely so importing this
    module never imports grpc.
    """

    target: str
    credentials: Any | None = None


@runtime_checkable
class EndpointResolver(Protocol):
    """Workspace → runtime endpoint. The control plane owns the answer (it owns
    `workspace_runtimes`, the entitlement and the reconciler); this driver only
    asks. `None` means "this workspace has no runtime", which is a refusal, not
    an error to retry.

    `kind` is the tool kind being dispatched, and the driver passes it because
    the answer can differ by kind without the driver knowing why: SEC-D3's
    isolation floor gates the `code_node` entitlement, and a deployment whose
    operator has declared its cluster single-tenant may run a published App on
    a runtime that may not run a pasted snippet. Which kinds that applies to is
    the control plane's policy, not this driver's — so the kind travels and the
    resolver decides.
    """

    async def resolve(self, workspace_id: str, *, kind: str = "code") -> RuntimeEndpoint | None: ...


class StaticEndpointResolver:
    """One runtime for every workspace on this deployment.

    The self-host shape: a Compose profile runs a single agent container beside
    the app, and every workspace on that deployment is the same tenant. It is
    deliberately *not* the hosted shape — there, one endpoint for all workspaces
    would be one pod for all tenants, which is the boundary this whole
    subproject exists to draw. The per-workspace resolver reads
    `workspace_runtimes` and lands in batch 3.
    """

    def __init__(self, target: str, *, credentials: Any | None = None) -> None:
        self._endpoint = RuntimeEndpoint(target=target, credentials=credentials)

    async def resolve(self, workspace_id: str, *, kind: str = "code") -> RuntimeEndpoint | None:
        # `kind` is ignored here and that is the whole shape of this resolver:
        # one deployment, one tenant, one runtime, and no per-workspace row to
        # hold a different answer in.
        return self._endpoint


def _failure_output(output_json: bytes) -> dict[str, Any] | None:
    """D16 (F): the diagnostic body of a *failed* execution, or `None`.

    An agent whose sandbox actually ran sends `{"logs": [...]}` here; one that
    refused before reaching a sandbox — and every agent built before this
    shipped — sends nothing, and `None` is the honest reading of that: no output
    was captured, as against a captured empty one.

    Malformed bytes read as `None` too. This is the failure path; a decode error
    here would replace the author's error message with a `JSONDecodeError` from
    inside the driver, which is the worst possible trade for a diagnostic.
    """
    if not output_json:
        return None
    try:
        decoded = json.loads(output_json)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return None
    return decoded if isinstance(decoded, dict) else None


class GrpcWorkspaceRuntime:
    """§17.6 `ToolRuntime` over the `tamtree.runtime.v1` contract."""

    name: ClassVar[str] = "grpc_workspace"

    def __init__(
        self,
        resolver: EndpointResolver,
        *,
        channel_factory: Callable[[RuntimeEndpoint], Any] | None = None,
        contract_major: int = CONTRACT_MAJOR,
        handshake_timeout_s: float = 5.0,
        deadline_grace_s: float = 2.0,
        wake_budget_s: float = APP_WAKE_BUDGET_S,
        label: str = "the App Runtime for this workspace",
    ) -> None:
        self._resolver = resolver
        # What the step's error calls the far end. The built-in code executor
        # speaks this same contract (code-execution-independent, O2), and a
        # Code step failing with "the App Runtime could not be reached" would
        # send its reader looking for a feature they never turned on.
        self._label = label
        self._channel_factory = channel_factory
        self._contract_major = contract_major
        self._handshake_timeout_s = handshake_timeout_s
        # SEC-D1's own +2 s grace, applied to the wire: the agent is expected to
        # kill the execution at `timeout_s`, so the client waits slightly longer
        # and reports the agent's own timeout message rather than racing it into
        # a less informative DEADLINE_EXCEEDED.
        self._deadline_grace_s = deadline_grace_s
        # Granted on App steps only. A Code step runs in the workspace pod the
        # resolver just woke and probed, so there is nothing left to wait for;
        # widening its deadline would only delay the report of a genuinely
        # unreachable runtime.
        self._wake_budget_s = wake_budget_s
        # Mirrors `SubprocessToolRuntime`: in-memory, and not the record. The
        # store of record is Postgres `idempotency_keys` through
        # `CompositeToolRuntime`; this only absorbs a replay inside one worker's
        # lifetime, which is what the §17.6 contract tests assert.
        self._ledger: dict[str, ToolResult] = {}
        self._verified: dict[str, int] = {}

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: BinaryPutter | None = None,
    ) -> ToolResult:
        if tool.side_effecting and idempotency_key is None:
            raise ValueError(f"tool {tool.id!r} is side-effecting: idempotency_key is required")
        if idempotency_key is not None and idempotency_key in self._ledger:
            return self._ledger[idempotency_key].model_copy(update={"deduplicated": True})
        result = await self._dispatch(tool, input, workspace_id, idempotency_key, limits)
        if idempotency_key is not None:
            self._ledger[idempotency_key] = result
        return result

    async def _dispatch(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
    ) -> ToolResult:
        started = time.monotonic()

        def fail(message: str) -> ToolResult:
            return ToolResult(
                ok=False,
                output=None,
                error=message,
                duration_ms=int((time.monotonic() - started) * 1000),
            )

        if tool.kind not in ("code", "app"):
            return fail(f"the App Runtime executes code and app tools, got {tool.kind!r}")

        try:
            import grpc
            import tamtree_runtime_proto as rt
        except ImportError:
            return fail(CLIENT_NOT_INSTALLED)

        endpoint = await self._resolver.resolve(workspace_id, kind=tool.kind)
        if endpoint is None:
            # Not an error to retry, and explicitly not a reason to run the code
            # somewhere weaker: SEC-D3's prohibition is lifted by the runtime
            # existing, so its absence is a refusal.
            return fail(NO_WORKSPACE_RUNTIME)

        try:
            spec = self._build_spec(rt, input, workspace_id, idempotency_key, limits)
        except _PayloadTooLarge as error:
            return fail(str(error))

        # The grant, and the whole of this side of it: the agent reads its own
        # remaining deadline, subtracts what the execution is owed, and waits
        # with the difference. Nothing else here knows how long an App pod takes
        # to start, and nothing here should — the pod that can see it is the one
        # that decides.
        wake_budget = self._wake_budget_s if tool.kind == "app" else 0.0

        channel = self._open(grpc, endpoint)
        try:
            refusal = await self._verify_contract(rt, channel, endpoint)
            if refusal is not None:
                return fail(refusal)
            reply = await channel.unary_unary(
                "/tamtree.runtime.v1.RuntimeService/Execute",
                request_serializer=rt.ExecuteRequest.SerializeToString,
                response_deserializer=rt.ExecuteResponse.FromString,
            )(
                rt.ExecuteRequest(spec=spec),
                timeout=limits.timeout_s + self._deadline_grace_s + wake_budget,
            )
        except grpc.aio.AioRpcError as error:
            return fail(self._explain(grpc, error, limits))
        finally:
            await channel.close()

        return self._to_result(reply.result, started)

    # --- translation -------------------------------------------------------

    def _build_spec(
        self,
        rt: Any,
        input: dict[str, Any],
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
    ) -> Any:
        """Tamtree's tool vocabulary → the runtime's execution vocabulary.

        The runtime knows nothing of `ToolSpec.kind`, MCP or native runtimes; it
        executes code. Translating here rather than widening the contract is
        what lets the product reshape its own vocabulary without a wire change.
        """
        payload = {k: v for k, v in input.items() if k not in _TARGET_KEYS}
        spec = rt.ExecutionSpec(
            workspace_id=workspace_id,
            idempotency_key=idempotency_key or "",
            limits=rt.Limits(
                timeout_s=limits.timeout_s,
                memory_mb=limits.memory_mb,
                allow_network=limits.allow_network,
                network=_NETWORK_LEVELS[limits.network](rt),
                egress_allowlist=list(limits.egress_allowlist),
            ),
        )
        app_id = input.get("app_id")
        if app_id:
            spec.app.CopyFrom(
                rt.AppRef(
                    app_id=str(app_id),
                    version=str(input.get("app_version") or ""),
                    entrypoint=str(input.get("entrypoint") or ""),
                )
            )
        else:
            spec.inline.CopyFrom(
                rt.InlineCode(
                    language=_LANGUAGES[str(input.get("language") or "python")](rt),
                    source=str(input.get("code") or ""),
                    package_set_hash=str(input.get("package_set_hash") or ""),
                )
            )
        # JSON, not a protobuf Struct: a Struct stores every number as a
        # double, so an item carrying `{"n": 2}` would come back `{"n": 2.0}`
        # and the two drivers would disagree about a customer's data. The
        # subprocess driver writes this same JSON to the sandbox's stdin.
        spec.input_json = json.dumps(payload).encode()
        # The §6.11/§19.4 payload rule, applied to the wire. Over the cap the
        # step fails here rather than at the agent: a 10 MB refusal is cheaper
        # to explain than a truncated result is to debug, and truncation is what
        # SEC-D1 already refuses to do on stdin/stdout.
        if spec.ByteSize() > MAX_PAYLOAD_BYTES:
            raise _PayloadTooLarge(
                "this step's input is larger than the 10 MB the runtime accepts inline"
            )
        return spec

    def _to_result(self, result: Any, started: float) -> ToolResult:
        duration = result.duration_ms or int((time.monotonic() - started) * 1000)
        if result.ok:
            return ToolResult(
                ok=True,
                output=json.loads(result.output_json or b"{}"),
                error=None,
                duration_ms=duration,
                deduplicated=result.deduplicated,
                # Binary outputs travel with the agent (batch 2) — the contract
                # carries the refs, and nothing yet produces them.
                binary={},
            )
        message = result.error.message if result.HasField("error") else "the step failed"
        # D16 (F): a failure whose code actually ran carries what it printed,
        # under the same `"logs"` key a success uses — so the App node reads a
        # failed step exactly as it reads a failed Code step through the
        # in-process driver. An agent that refused before reaching a sandbox
        # sends no `output_json` at all, and `None` is what says so; a *newer*
        # agent talking to this client and an older agent talking to it both
        # land on the correct one of those two without a version check.
        return ToolResult(
            ok=False,
            output=_failure_output(result.output_json),
            error=message,
            duration_ms=duration,
        )

    # --- transport ---------------------------------------------------------

    def _open(self, grpc: Any, endpoint: RuntimeEndpoint) -> Any:
        if self._channel_factory is not None:
            return self._channel_factory(endpoint)
        if endpoint.credentials is not None:
            return grpc.aio.secure_channel(endpoint.target, endpoint.credentials)
        # Only reachable where the caller resolved an endpoint with no
        # credentials — a self-host Compose profile or a test. In-cluster the
        # control plane always supplies mTLS material.
        return grpc.aio.insecure_channel(endpoint.target)

    async def _verify_contract(
        self, rt: Any, channel: Any, endpoint: RuntimeEndpoint
    ) -> str | None:
        """The §17.6 version handshake. Once per endpoint per client: a pod's
        contract major cannot change without the pod being replaced, and the
        reconciler replaces it by rolling a new digest."""
        known = self._verified.get(endpoint.target)
        if known == self._contract_major:
            return None
        health = await channel.unary_unary(
            "/tamtree.runtime.v1.RuntimeService/Health",
            request_serializer=rt.HealthRequest.SerializeToString,
            response_deserializer=rt.HealthResponse.FromString,
        )(rt.HealthRequest(), timeout=self._handshake_timeout_s)
        if health.status != rt.ServingStatus.SERVING_STATUS_SERVING:
            return f"{self._label} is not ready yet"
        if health.contract_version != self._contract_major:
            return (
                f"this worker speaks runtime contract v{self._contract_major} and "
                f"{self._label} answers v{health.contract_version} — refusing to dispatch "
                "until they match"
            )
        self._verified[endpoint.target] = health.contract_version
        return None

    def _explain(self, grpc: Any, error: Any, limits: ToolLimits) -> str:
        code = error.code()
        if code == grpc.StatusCode.DEADLINE_EXCEEDED:
            return f"this step ran longer than its {limits.timeout_s}s timeout and was stopped"
        if code == grpc.StatusCode.UNAVAILABLE:
            return f"{self._label} could not be reached"
        if code == grpc.StatusCode.RESOURCE_EXHAUSTED:
            return f"{self._label} refused this step: it is over its configured limits"
        if code == grpc.StatusCode.UNIMPLEMENTED:
            return f"{self._label} does not support this call yet"
        return f"{self._label} failed this step ({code.name.lower()})"


class _PayloadTooLarge(Exception):
    pass


#: Input keys consumed by the *target* rather than forwarded as payload — the
#: split mirrors the subprocess driver's own, where `code` is the program and
#: `items`/`inputs`/`variables` are what it is run against.
_TARGET_KEYS = frozenset(
    {"code", "language", "package_set_hash", "app_id", "app_version", "entrypoint"}
)

_LANGUAGES: dict[str, Callable[[Any], Any]] = {
    "python": lambda rt: rt.Language.LANGUAGE_PYTHON,
    "javascript": lambda rt: rt.Language.LANGUAGE_NODE,
}

_NETWORK_LEVELS: dict[str, Callable[[Any], Any]] = {
    "off": lambda rt: rt.NetworkLevel.NETWORK_LEVEL_OFF,
    "allowlist": lambda rt: rt.NetworkLevel.NETWORK_LEVEL_ALLOWLIST,
    "full": lambda rt: rt.NetworkLevel.NETWORK_LEVEL_FULL,
}
