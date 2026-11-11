"""`tamtree code-executor`: the built-in code executor (code-execution-independent, E2).

A process that runs code and does nothing else. It is the main app's own image,
run with this command in a container of its own (`code-exec`, E5). That
container holds the rights code isolation needs: root, `CAP_SYS_ADMIN` and
`CAP_NET_ADMIN`, for per-run uids and namespaces. It holds none of what the
app holds: no database URL, no secrets, no cloud identity. The app keeps all
of that, and keeps none of the rights.

**Wire format (O2).** It serves the `tamtree.runtime.v1` contract the App
Runtime agent serves, so the app reaches it through the same
`GrpcWorkspaceRuntime` driver. Only the wire is shared: there are no
per-workspace pods, no entitlement and no reconciler behind it. No contract
change was needed. `GrpcWorkspaceRuntime._build_spec` lifts `code`, `language`
and `package_set_hash` into `InlineCode` and forwards every other input key in
`input_json`, so `code_run`, `require_netns`, `data`, `items` and the rest
arrive intact. `_input_from_spec` puts the two halves back together into the
exact `input` dict `SubprocessToolRuntime` receives in-process.

**What runs the code.** `SubprocessToolRuntime`, unchanged, so a step behaves
the same through the executor as in-process. A later sandbox backend (gVisor,
a VM per run) replaces what this module calls; the wire and the app's driver
stay as they are.

**Not yet carried (E3).** Package sets and `materialize_binaries`. The package
cache and the object store live with the app, so those steps fail here with
`SubprocessToolRuntime`'s own refusal ("package support isn't configured",
"needs a binary store") and never run with less than they asked for.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Any

from tamtree_exec.sandbox import (
    MAX_PAYLOAD_BYTES,
    loopback_in_netns_available,
    netns_isolation_available,
    pidns_isolation_available,
    sandbox_uid_pool_size,
)
from tamtree_plugin_sdk.tools import ToolLimits, ToolResult, ToolSpec

__all__ = ["DEFAULT_ADDRESS", "CodeExecutorService", "isolation_summary", "serve"]

logger = logging.getLogger(__name__)

DEFAULT_ADDRESS = "0.0.0.0:50061"

#: Concurrency when no uid pool sizes it (dev, macOS). With a pool, the pool
#: size is the ceiling, so a run never fails for want of a uid; it waits.
_DEFAULT_CONCURRENCY = 16

#: A request is one execution spec, capped at `MAX_PAYLOAD_BYTES` by the
#: client. The slack covers the envelope around it.
_MAX_MESSAGE_BYTES = MAX_PAYLOAD_BYTES + 1024 * 1024

_TOOL = ToolSpec(id="code_executor", kind="code", entrypoint="code")


def _language(rt: Any, value: int) -> str:
    return "javascript" if value == rt.Language.LANGUAGE_NODE else "python"


def _network(rt: Any, value: int) -> str:
    if value == rt.NetworkLevel.NETWORK_LEVEL_FULL:
        return "full"
    if value == rt.NetworkLevel.NETWORK_LEVEL_ALLOWLIST:
        return "allowlist"
    # UNSPECIFIED reads as off: the safe reading of a field the client forgot.
    return "off"


def _input_from_spec(rt: Any, spec: Any) -> dict[str, Any]:
    """The inverse of `GrpcWorkspaceRuntime._build_spec` for inline code."""
    payload = json.loads(spec.input_json or b"{}")
    if not isinstance(payload, dict):
        raise ValueError("input_json must be a JSON object")
    payload["code"] = spec.inline.source
    payload["language"] = _language(rt, spec.inline.language)
    if spec.inline.package_set_hash:
        payload["package_set_hash"] = spec.inline.package_set_hash
    return payload


def _limits(rt: Any, spec: Any) -> ToolLimits:
    limits = spec.limits
    return ToolLimits(
        timeout_s=limits.timeout_s or ToolLimits().timeout_s,
        memory_mb=limits.memory_mb or ToolLimits().memory_mb,
        network=_network(rt, limits.network),  # type: ignore[arg-type]
        egress_allowlist=list(limits.egress_allowlist),
    )


def isolation_summary() -> dict[str, Any]:
    """What this host can actually enforce, probed rather than assumed."""
    try:
        pool = sandbox_uid_pool_size()
        pool_error = None
    except Exception as error:  # a misconfigured pool is reported, not hidden
        pool, pool_error = 0, str(error)
    return {
        "network_namespace": netns_isolation_available(),
        "loopback_in_namespace": loopback_in_netns_available(),
        "pid_namespace": pidns_isolation_available(),
        "uid_pool_size": pool,
        "uid_pool_error": pool_error,
        "read_only_root": _read_only_root(),
    }


def _read_only_root() -> bool:
    try:
        return bool(os.statvfs("/").f_flag & os.ST_RDONLY)
    except OSError:  # pragma: no cover - statvfs on / does not fail in practice
        return False


class CodeExecutorService:
    """The `RuntimeService` servicer. Duck-typed rather than subclassing the
    generated base, as the contract tests' fake agent is: registration reads
    the five handlers off the object."""

    def __init__(self, runtime: Any | None = None, *, concurrency: int | None = None) -> None:
        import tamtree_runtime_proto as rt
        from tamtree_nodes.code import SubprocessToolRuntime

        self._rt = rt
        # No package provider: the cache lives with the app (E3).
        self._runtime = runtime if runtime is not None else SubprocessToolRuntime()
        size = concurrency or sandbox_uid_pool_size() or _DEFAULT_CONCURRENCY
        self._slots = asyncio.Semaphore(size)

    async def Health(self, request: Any, context: Any) -> Any:
        rt = self._rt
        summary = isolation_summary()
        return rt.HealthResponse(
            status=rt.ServingStatus.SERVING_STATUS_SERVING,
            contract_version=rt.CONTRACT_VERSION,
            agent_version="tamtree-code-executor",
            isolation=rt.IsolationReport(
                runtime_class="tamtree-sandbox",
                network_policy_enforced=summary["network_namespace"],
                seccomp_enforced=False,
                read_only_root_fs=summary["read_only_root"],
            ),
        )

    async def Execute(self, request: Any, context: Any) -> Any:
        rt = self._rt
        spec = request.spec
        started = time.monotonic()

        def refuse(message: str) -> Any:
            return rt.ExecuteResponse(
                result=rt.ExecutionResult(
                    ok=False,
                    error=rt.ExecutionError(code="refused", message=message, retryable=False),
                    duration_ms=int((time.monotonic() - started) * 1000),
                )
            )

        if spec.HasField("app"):
            return refuse("the code executor runs code steps, not Apps")
        if not spec.HasField("inline"):
            return refuse("this request carries no code to run")
        if spec.HasField("input_ref") or len(spec.binaries):
            return refuse("the code executor takes its input inline")
        try:
            tool_input = _input_from_spec(rt, spec)
        except (ValueError, UnicodeDecodeError) as error:
            return refuse(f"this request's input is not valid JSON: {error}")

        async with self._slots:
            try:
                result: ToolResult = await self._runtime.execute(
                    _TOOL,
                    tool_input,
                    workspace_id=spec.workspace_id,
                    idempotency_key=spec.idempotency_key or None,
                    limits=_limits(rt, spec),
                )
            except Exception as error:
                # A sandbox that could not be set up (no uid free, a control
                # refused) is the executor's failure, reported as one. The code
                # did not run.
                logger.exception("code executor: the run could not start")
                return refuse(f"the code executor could not start this run: {error}")
        return rt.ExecuteResponse(result=_to_wire(rt, result))

    async def Submit(self, request: Any, context: Any) -> Any:
        return await self._unimplemented(context)

    async def Watch(self, request: Any, context: Any) -> Any:
        return await self._unimplemented(context)

    async def Cancel(self, request: Any, context: Any) -> Any:
        return await self._unimplemented(context)

    async def _unimplemented(self, context: Any) -> Any:
        import grpc

        await context.abort(
            grpc.StatusCode.UNIMPLEMENTED, "the code executor runs code synchronously only"
        )


def _to_wire(rt: Any, result: ToolResult) -> Any:
    """`ToolResult` → `ExecutionResult`, the inverse of the driver's `_to_result`.

    A failure's `output` (`{"logs": [...], "error_line": n}`) goes back in
    `output_json` as well, which the driver reads as the run's diagnostics."""
    wire = rt.ExecutionResult(
        ok=result.ok,
        duration_ms=result.duration_ms,
        deduplicated=result.deduplicated,
    )
    if result.output is not None:
        wire.output_json = json.dumps(result.output).encode()
    if not result.ok:
        wire.error.CopyFrom(
            rt.ExecutionError(
                code="failed", message=result.error or "the step failed", retryable=False
            )
        )
    return wire


async def _serve(address: str) -> None:
    import grpc
    import tamtree_runtime_proto as rt

    summary = isolation_summary()
    logger.info("code executor isolation: %s", json.dumps(summary))
    if summary["uid_pool_error"]:
        # A pool that was asked for and cannot be used is fatal: running every
        # run as one user is the boundary the operator configured away.
        raise SystemExit(f"code executor: {summary['uid_pool_error']}")
    for control in ("network_namespace", "pid_namespace"):
        if not summary[control]:
            logger.warning("code executor: %s isolation is unavailable on this host", control)

    server = grpc.aio.server(
        options=[
            ("grpc.max_receive_message_length", _MAX_MESSAGE_BYTES),
            ("grpc.max_send_message_length", _MAX_MESSAGE_BYTES),
        ]
    )
    rt.add_RuntimeServiceServicer_to_server(CodeExecutorService(), server)
    server.add_insecure_port(address)
    await server.start()
    logger.info("code executor listening on %s", address)
    await server.wait_for_termination()


def serve(address: str = DEFAULT_ADDRESS) -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(_serve(address))
