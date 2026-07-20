"""Code node + `SubprocessToolRuntime` (§6.6, §17.6).

The sandbox is a clean `python -I` subprocess: JSON on stdin/stdout, and a
`sys.addaudithook` that refuses `socket.*` — network is blocked by default and
cannot be re-enabled from inside the process (audit hooks are irremovable).
Everything else — UID drop, cleared environment, per-invocation temp CWD, the
five rlimits, process-group kill, 10 MB payload caps, network-namespace
isolation — is the normative SEC-D1 spec, implemented once in `sandbox.py` so
that the JavaScript runtime (T2.2) cannot drift onto a weaker sandbox. The
hosted multi-tenant trust boundary is SEC-D3 (§7.1).
"""

import json
import sys
import time
from typing import Any, ClassVar

from tamtree_sdk import (
    BinaryPutter,
    ExecutionContext,
    Item,
    NodeManifest,
    ToolLimits,
    ToolResult,
    ToolSpec,
)

from tamtree_nodes.sandbox import MAX_PAYLOAD_BYTES, PayloadTooLarge, run_sandboxed
from tamtree_nodes.utility import _manifest

__all__ = ["CodeNode", "SubprocessToolRuntime", "build_inputs"]


def build_inputs(rows: Any) -> dict[str, Any]:
    """Turn resolved Input Data rows (`[{key, value}, …]`, `{{ }}` already
    resolved by the caller's expression scope) into the `inputs` dict the code
    sees. Shared by `CodeNode.execute` and the studio Run Code endpoint so both
    apply the same validation and duplicate-name rule (CN2)."""
    if rows in (None, ""):
        return {}
    if not isinstance(rows, list):
        raise ValueError("Input Data must be a list of key/value rows")
    inputs: dict[str, Any] = {}
    for row in rows:
        if not isinstance(row, dict) or "key" not in row:
            raise ValueError("each Input Data row needs a name and a value")
        key = row["key"]
        if not isinstance(key, str) or not key.strip():
            raise ValueError("each Input Data row needs a non-empty name")
        if key in inputs:
            raise ValueError(f"two Input Data rows can't share the name {key!r}")
        inputs[key] = row.get("value")
    return inputs


_PY_LAUNCHER = r"""
import io, json, sys, traceback

payload = json.loads(sys.stdin.read())

if not payload.get("allow_network"):
    def _deny(event, args):
        if event.startswith("socket."):
            raise PermissionError("network access is disabled in the Code node")
    sys.addaudithook(_deny)

scope = {"items": payload["items"], "inputs": payload.get("inputs", {})}
result_channel = sys.stdout
captured = io.StringIO()
# User print()/write goes to a buffer we return as logs — never the result
# channel (which stays a clean JSON stream) and never discarded on success.
sys.stdout = captured
sys.stderr = captured
try:
    exec(compile(payload["code"], "<code-node>", "exec"), scope)
except BaseException:
    sys.stdout = result_channel
    # Keep any logs emitted before the failure, then the traceback, on the real
    # stderr so the runtime builds its error message from the last line.
    sys.__stderr__.write(captured.getvalue())
    traceback.print_exc(file=sys.__stderr__)
    raise SystemExit(1)
sys.stdout = result_channel
json.dump({"items": scope.get("items", []), "logs": captured.getvalue()}, result_channel)
"""

_LOG_MAX_LINES = 200
_LOG_MAX_BYTES = 64 * 1024

_MAX_PAYLOAD_MB = MAX_PAYLOAD_BYTES // (1024 * 1024)
# SEC-D1 caps both directions at 10 MB and treats an over-cap as a node error.
# Truncating instead would hand the next step a short answer that looks whole.
_PAYLOAD_TOO_LARGE = {
    "stdin": (
        f"the items and Input Data sent to your code are over the {_MAX_PAYLOAD_MB} MB limit — "
        "filter or batch them in an earlier step"
    ),
    "stdout": (
        f"your code produced more than {_MAX_PAYLOAD_MB} MB of output — "
        "return fewer or smaller items"
    ),
    "stderr": (
        f"your code produced more than {_MAX_PAYLOAD_MB} MB of error output — "
        "check for a print or exception inside a large loop"
    ),
}


def _cap_logs(text: str) -> list[str]:
    """Split captured stdout/stderr into lines, keeping only the tail within the
    line and byte caps (T1.3). Over-cap prepends a plain-language truncation
    notice so the UI never silently drops output."""
    if not text:
        return []
    truncated = False
    encoded = text.encode("utf-8", "replace")
    if len(encoded) > _LOG_MAX_BYTES:
        text = encoded[-_LOG_MAX_BYTES:].decode("utf-8", "replace")
        truncated = True
    lines = text.splitlines()
    if len(lines) > _LOG_MAX_LINES:
        lines = lines[-_LOG_MAX_LINES:]
        truncated = True
    if truncated:
        return ["… earlier log output was truncated …", *lines]
    return lines


class SubprocessToolRuntime:
    """§17.6 `ToolRuntime`; v0 executes `kind="code"` tools only. The
    idempotency ledger is in-memory until the Postgres `IdempotencyStore`
    lands (P3+); refusal and dedup semantics already match the contract."""

    name: ClassVar[str] = "subprocess"

    def __init__(self) -> None:
        self._ledger: dict[str, ToolResult] = {}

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
        # T7 (SEC-D3-gated) will consume `binary_store` for code-node binary
        # materialization; T6 only threads it through the runtime seam.
        del binary_store
        if tool.side_effecting and idempotency_key is None:
            raise ValueError(f"tool {tool.id!r} is side-effecting: idempotency_key is required")
        if idempotency_key is not None and idempotency_key in self._ledger:
            return self._ledger[idempotency_key].model_copy(update={"deduplicated": True})
        result = await self._run(tool, input, limits)
        if idempotency_key is not None:
            self._ledger[idempotency_key] = result
        return result

    async def _run(self, tool: ToolSpec, input: dict[str, Any], limits: ToolLimits) -> ToolResult:
        started = time.monotonic()

        def fail(message: str) -> ToolResult:
            return ToolResult(
                ok=False,
                output=None,
                error=message,
                duration_ms=int((time.monotonic() - started) * 1000),
            )

        if tool.kind != "code":
            return fail(f"SubprocessToolRuntime v0 only executes code tools, got {tool.kind!r}")
        language = input.get("language", "python")
        if language != "python":
            return fail(
                f"language {language!r} is not available until the container sandbox (SEC-D1)"
            )
        code = input.get("code")
        if not isinstance(code, str) or not code.strip():
            return fail("input['code'] must be a non-empty string")

        payload = json.dumps(
            {
                "code": code,
                "items": input.get("items", []),
                "inputs": input.get("inputs", {}),
                "allow_network": limits.allow_network,
            }
        ).encode()

        try:
            run = await run_sandboxed(
                [sys.executable, "-I", "-c", _PY_LAUNCHER],
                payload,
                memory_mb=limits.memory_mb,
                timeout_s=limits.timeout_s,
                network_off=not limits.allow_network,
            )
        except PayloadTooLarge as error:
            return fail(_PAYLOAD_TOO_LARGE[error.channel])

        if run.timed_out:
            return fail(f"code timed out after {limits.timeout_s}s and was killed")
        if run.returncode != 0:
            # I5: lead with what the code actually said (the traceback's last
            # line), not the exit status — "exited with status 1" is machine
            # noise in front of the only useful sentence.
            detail = run.stderr.decode(errors="replace").strip().splitlines()
            last = detail[-1].strip() if detail else ""
            return fail(last or f"code stopped with exit status {run.returncode}")
        try:
            output = json.loads(run.stdout)
        except json.JSONDecodeError:
            return fail("code produced invalid JSON output")
        return ToolResult(
            ok=True,
            output={
                "items": output.get("items", []),
                "logs": _cap_logs(output.get("logs", "")),
            },
            error=None,
            duration_ms=int((time.monotonic() - started) * 1000),
        )


class CodeNode:
    name: ClassVar[str] = "tamtree.code"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.code",
        display_name="Code",
        description=(
            "Runs your Python code in a sandbox. Your code sees `items` (the "
            "incoming items) and `inputs` (your Input Data values). Set `items` "
            "to what the next step should receive."
        ),
        params=[
            {
                "name": "language",
                "label": "Language",
                "type": "options",
                "default": "python",
                "options": [{"value": "python", "label": "Python"}],
            },
            {
                "name": "input_data",
                "label": "Input Data",
                "type": "collection",
                "default": [],
                "description": (
                    "Named values your code reads as `inputs`. Each value can be a "
                    "literal or a {{ }} expression pulling from an earlier step."
                ),
            },
            {"name": "code", "label": "Code", "type": "code", "required": True},
            {"name": "timeout_s", "label": "Timeout (seconds)", "type": "number", "default": 30},
            {
                "name": "allow_network",
                "label": "Allow network access",
                "type": "boolean",
                "default": False,
            },
        ],
    )

    def __init__(self, runtime: SubprocessToolRuntime | None = None) -> None:
        self._runtime = runtime or SubprocessToolRuntime()

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        items = [item.model_dump(mode="json", by_alias=True) for item in ctx.input_items()]
        limits = ToolLimits(
            timeout_s=int(ctx.param("timeout_s") or 30),
            allow_network=bool(ctx.param("allow_network")),
        )
        # `input_data` is a collection param: `ctx.param` resolves its `{{ }}`
        # values recursively (§6.7); `build_inputs` validates and flattens.
        try:
            inputs = build_inputs(ctx.param("input_data"))
        except ValueError as error:
            raise RuntimeError(f"Code node failed: {error}") from error
        result = await self._runtime.execute(
            ToolSpec(id=f"code:{ctx.node_id}", kind="code"),
            {
                "language": ctx.param("language") or "python",
                "code": ctx.param("code") or "",
                "items": items,
                "inputs": inputs,
            },
            workspace_id=ctx.workspace_id,
            idempotency_key=None,
            limits=limits,
        )
        if not result.ok:
            raise RuntimeError(f"Code node failed: {result.error}")
        # Captured print/console output rides the node's existing logger — the
        # same diagnostic path errors use, not a new SSE channel (T1.3). The
        # in-editor Run Code endpoint returns these logs directly (T1.5).
        logs = (result.output or {}).get("logs", [])
        if logs:
            ctx.logger.info("Code node output:\n%s", "\n".join(logs))
        raw_items = (result.output or {}).get("items", [])
        if not isinstance(raw_items, list):
            raise RuntimeError("code must leave `items` as a list of objects")
        outputs: list[Item] = []
        for raw in raw_items:
            if not isinstance(raw, dict):
                raise RuntimeError("code must leave `items` as a list of objects")
            outputs.append(Item.model_validate(raw if "json" in raw else {"json": raw}))
        return {"main": outputs}
