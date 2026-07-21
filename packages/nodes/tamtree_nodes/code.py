"""Code node + `SubprocessToolRuntime` (§6.6, §17.6).

Two languages, one contract. Python runs as a clean `python -I` subprocess with
a `sys.addaudithook` that refuses `socket.*` — network is blocked by default and
cannot be re-enabled from inside the process (audit hooks are irremovable).
JavaScript runs as a `deno run` subprocess whose permission flags are built up
from nothing, so network, filesystem, subprocess, and FFI are all denied unless
explicitly granted (D-CN2, signed off at CP-C2). Both speak the same JSON
stdin/stdout protocol and see the same `items`/`inputs` bindings.

Everything else — UID drop, cleared environment, per-invocation temp CWD, the
five rlimits, process-group kill, 10 MB payload caps, network-namespace
isolation — is the normative SEC-D1 spec, implemented once in `sandbox.py` so
that the JavaScript runtime (T2.2) cannot drift onto a weaker sandbox. The
hosted multi-tenant trust boundary is SEC-D3 (§7.1).
"""

import json
import os
import shutil
import sys
import time
from collections.abc import Callable
from typing import Any, ClassVar, NamedTuple

from tamtree_sdk import (
    BinaryPutter,
    ExecutionContext,
    Item,
    NodeManifest,
    ToolLimits,
    ToolResult,
    ToolSpec,
)
from tamtree_sdk.tools import NetworkLevel

from tamtree_nodes.packages import (
    PackagePaths,
    PackageProvider,
    PackageUnavailable,
    build_packages,
    set_hash,
)
from tamtree_nodes.sandbox import MAX_PAYLOAD_BYTES, PayloadTooLarge, run_sandboxed
from tamtree_nodes.utility import _manifest

__all__ = [
    "CodeNode",
    "SubprocessToolRuntime",
    "build_hosts",
    "build_inputs",
    "explain_error",
    "resolve_network_level",
]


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


def resolve_network_level(network: Any, allow_network: Any = None) -> NetworkLevel:
    """The node's egress level, migrating the pre-D-CN8 boolean.

    Flows saved before T2.4 carry `allow_network` instead of `network`; `true`
    meant "reach anything", which is `full`. Migration happens on read rather
    than in a data migration so an unsaved older flow keeps working.
    """
    if network == "off":
        return "off"
    if network == "allowlist":
        return "allowlist"
    if network == "full":
        return "full"
    if network in (None, "") and allow_network:
        return "full"
    if network in (None, "", False):
        return "off"
    raise ValueError(f"unknown internet access setting {network!r}")


def build_hosts(rows: Any) -> list[str]:
    """Flatten the Allowed-websites rows into hostnames. Accepts the collection
    param's row shape and a plain list of strings, so a flow written by hand or
    by the API behaves the same as one written in the editor."""
    if rows in (None, ""):
        return []
    if not isinstance(rows, list):
        raise ValueError("Allowed websites must be a list of hosts")
    hosts: list[str] = []
    for row in rows:
        raw = row.get("value") if isinstance(row, dict) else row
        if raw in (None, ""):
            continue
        if not isinstance(raw, str):
            raise ValueError("each allowed website must be a hostname")
        host = raw.strip().lower()
        # Forgiving about what people paste, strict about what we enforce.
        host = host.removeprefix("https://").removeprefix("http://").split("/")[0]
        if host and host not in hosts:
            hosts.append(host)
    return hosts


_PY_LAUNCHER = r"""
import io, json, sys, traceback

payload = json.loads(sys.stdin.read())

# D-CN8 egress. Enforced with an audit hook, which cannot be removed once
# installed — but which is best-effort against a native wheel calling connect(2)
# directly, hence the honest labelling in the UI at the allowlist level.
# Listening is refused at every level, including `full` (ST-13): a code step is a
# run-to-completion function, never a server.
_network = payload.get("network", "off")
_allowlist = payload.get("egress_allowlist") or []


def _host_allowed(address):
    if not isinstance(address, tuple) or not address:
        return False
    host = str(address[0])
    return any(host == entry or host.endswith("." + entry) for entry in _allowlist)


# MC-2/ST-2. Deno scopes filesystem access with --allow-read/--allow-write;
# Python has no such layer, so the audit hook confines `open` to the run's own
# scratch directory plus the interpreter's own files (imports need those). Same
# best-effort caveat as the network hook: a native extension calling open(2)
# directly bypasses it, which is what the SEC-D3 pod runtime is for.
import os as _os

_scratch = _os.path.realpath(_os.getcwd())
# Declared packages (CN6): the cache directory is readable and on sys.path, and
# nothing else is added — the grant comes from the runtime, not from user code.
_pkg_path = payload.get("python_path")
if _pkg_path:
    sys.path.insert(0, _pkg_path)
_readable = tuple(
    _os.path.realpath(p)
    for p in {
        sys.prefix,
        sys.base_prefix,
        _os.path.dirname(_os.__file__),
        _scratch,
        *(payload.get("read_roots") or []),
    }
    if p
)


def _path_allowed(path):
    if not isinstance(path, (str, bytes)):
        return True  # a file descriptor: already-open, already checked
    try:
        real = _os.path.realpath(_os.fsdecode(path))
    except Exception:
        return False
    return any(real == root or real.startswith(root + _os.sep) for root in _readable)


def _deny(event, args):
    if event == "open" and not _path_allowed(args[0] if args else None):
        raise PermissionError(
            "your code can only open files in its own folder"
        )
    if event in ("socket.bind", "socket.listen"):
        raise PermissionError("code steps can't listen for incoming connections")
    if not event.startswith("socket."):
        return
    if _network == "full":
        return
    if _network == "off":
        raise PermissionError("network access is disabled in the Code node")
    if event == "socket.connect" and not _host_allowed(args[1] if len(args) > 1 else None):
        raise PermissionError(
            "this code step may only reach: " + (", ".join(_allowlist) or "(no hosts)")
        )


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

_JS_LAUNCHER = r"""
const raw = await new Response(Deno.stdin.readable).text();
const payload = JSON.parse(raw);

// User console output goes to a buffer we return as logs — never the result
// channel (which stays a clean JSON stream) and never discarded on success.
const logs = [];
const capture = (...parts) =>
  logs.push(
    parts.map((p) => (typeof p === "string" ? p : Deno.inspect(p))).join(" "),
  );
for (const level of ["log", "error", "warn", "info", "debug"]) {
  globalThis.console[level] = capture;
}

const write = (stream, text) =>
  stream.write(new TextEncoder().encode(text));

// ST-13: listening is impossible at every egress level, including `full`.
// Deno's --allow-net has no "outbound only" form, so the server APIs are removed
// here; a code step is a run-to-completion function, never a server.
for (const name of ["listen", "listenTls", "listenDatagram", "serve"]) {
  try {
    Deno[name] = () => {
      throw new Error("code steps can't listen for incoming connections");
    };
  } catch {
    // A non-writable property would mean Deno changed shape; the permission
    // flags are still the boundary, so carry on rather than failing the run.
  }
}

// AsyncFunction rather than eval: it gives `items`/`inputs` as real bindings,
// supports top-level await, and lets the code reassign `items` the same way the
// Python launcher's exec scope does.
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
try {
  const run = new AsyncFunction("items", "inputs", payload.code + "\n;return items;");
  const items = await run(payload.items, payload.inputs ?? {});
  await write(Deno.stdout, JSON.stringify({ items: items ?? [], logs: logs.join("\n") }));
} catch (error) {
  // Keep any logs emitted before the failure, then one clean final line the
  // runtime turns into the node error (I5) — not Deno's stack trace, which
  // names our launcher file and means nothing to the person who wrote the code.
  if (logs.length) await write(Deno.stderr, logs.join("\n") + "\n");
  const name = error?.name ?? "Error";
  const raw = error?.message ?? String(error);
  let message = `${name}: ${raw}`;
  if (name === "NotCapable") {
    message = /net access/.test(raw)
      ? "network access is disabled in the Code node"
      : "the Code node sandbox blocked that operation";
  } else if (/import statement outside a module/.test(raw)) {
    // A code step is evaluated as a function body so `items`/`inputs` can be
    // real bindings, which makes a top-level `import` illegal. Deno's own
    // message doesn't say what to write instead, so this does.
    message =
      'use await import("npm:package") instead of a top-level import statement ' +
      "— the Copy import button next to each package gives you the right line";
  }
  await write(Deno.stderr, message + "\n");
  Deno.exit(1);
}
"""

_LOG_MAX_LINES = 200
_LOG_MAX_BYTES = 64 * 1024

#: I5, as signed off at CP-C1: *prefix* the exception, never replace it. A
#: mapper that paraphrases an exception it doesn't recognise produces confident
#: nonsense, so only the handful that genuinely recur get a sentence, and the
#: original line always follows verbatim. Anything unrecognised passes through
#: untouched. Keys are matched against the start of the error line.
_ERROR_HINTS: tuple[tuple[str, str], ...] = (
    ("KeyError", "Your code asked for a field that isn't there."),
    ("IndexError", "Your code asked for an item past the end of a list."),
    ("NameError", "Your code used a name that hasn't been defined."),
    ("ZeroDivisionError", "Your code divided by zero."),
    ("JSONDecodeError", "Your code tried to read text that isn't valid JSON."),
    ("ModuleNotFoundError", "Your code imported something this step doesn't have."),
    ("ReferenceError", "Your code used a name that hasn't been defined."),
)

#: The empty-value case is worth a hint whichever exception carries it — it
#: arrives as `AttributeError` as often as `TypeError`, and "NoneType" is the
#: signal, not the class. A bare TypeError with no `None` in it says plenty on
#: its own and gets nothing.
_NONE_HINT = "Something your code expected to have a value was empty."


def explain_error(message: str) -> str:
    """Prepend one plain sentence to the recurring failures, keeping the
    exception line intact behind it."""
    line = message.strip()
    if not line:
        return message
    if "NoneType" in line or "of null" in line or "of undefined" in line:
        return f"{_NONE_HINT} {line}"
    for prefix, hint in _ERROR_HINTS:
        if line.startswith(prefix):
            return f"{hint} {line}"
    return line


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


_LANGUAGES = ("python", "javascript")

#: Override to point at a specific Deno binary; otherwise it is found on `PATH`.
_DENO_BIN_ENV = "TAMTREE_DENO_BIN"

_LAUNCHER_FILENAME = "_tamtree_launcher.js"


#: SEC-D3 / TI-4. Mirrors `Settings.deployment_profile` rather than importing it:
#: the nodes package must not depend on the server package. Read per call, never
#: cached, so an operator changing the profile doesn't need a restart to be safe.
_DEPLOYMENT_PROFILE_ENV = "TAMTREE_DEPLOYMENT_PROFILE"

_HOSTED_REFUSAL = (
    "Code steps are turned off on this deployment. Running customer code in the "
    "shared subprocess sandbox is only supported on self-hosted installations "
    "(SEC-D3); hosted multi-tenant requires the per-tool pod runtime."
)


def _is_hosted_profile() -> bool:
    return os.environ.get(_DEPLOYMENT_PROFILE_ENV, "self_host").strip().lower() == "hosted"


class MissingRuntime(Exception):
    """The interpreter for the requested language isn't on this worker."""


class _SpawnPlan(NamedTuple):
    argv: Callable[[str], list[str]]
    files: dict[str, str]
    limit_address_space: bool
    extra_env: dict[str, str]


def _deno_binary() -> str:
    binary = os.environ.get(_DENO_BIN_ENV) or shutil.which("deno")
    if not binary:
        raise MissingRuntime(
            "JavaScript needs the Deno runtime installed on the worker — "
            "install it, or switch this step to Python"
        )
    return binary


def _spawn_plan(language: str, limits: ToolLimits, paths: PackagePaths) -> _SpawnPlan:
    if language == "python":
        # The launcher puts the cache on sys.path itself (it is in the payload),
        # so nothing leaks through the environment.
        return _SpawnPlan(
            argv=lambda _workdir: [sys.executable, "-I", "-c", _PY_LAUNCHER],
            files={},
            limit_address_space=True,
            extra_env={},
        )

    deno = _deno_binary()

    def argv(workdir: str) -> list[str]:
        # Deny-by-default, built up from nothing: a dropped flag fails closed.
        # `--allow-read/write` are scoped to the per-invocation temp dir, which
        # is both the scratch area and where the launcher module lives.
        # `--allow-ffi`, `--allow-run`, and `--allow-env` are never granted —
        # each is a way straight back out through the permission layer (CP-C2).
        command = [
            deno,
            "run",
            "--quiet",
            "--no-prompt",
            "--no-remote",
            # Read covers the scratch dir plus any package cache; write never
            # does — a run must not be able to alter the modules a later run
            # imports (TI-3).
            "--allow-read=" + ",".join([workdir, *paths.read_roots]),
            f"--allow-write={workdir}",
            # V8's own heap cap: the RLIMIT_AS the Python path uses would stop
            # Deno from starting at all (see `limit_address_space` below).
            f"--v8-flags=--max-old-space-size={limits.memory_mb}",
        ]
        if limits.network == "full":
            command.append("--allow-net")
        elif limits.network == "allowlist":
            # Runtime-enforced, unlike the Python audit hook: Deno checks every
            # connection against this list itself.
            command.append("--allow-net=" + ",".join(limits.egress_allowlist))
        command.append(os.path.join(workdir, _LAUNCHER_FILENAME))
        return command

    return _SpawnPlan(
        argv=argv,
        files={_LAUNCHER_FILENAME: _JS_LAUNCHER},
        extra_env=({"DENO_DIR": paths.deno_dir} if paths.deno_dir else {}),
        # SEC-D1 divergence, flagged not silent: V8 reserves a multi-terabyte
        # virtual-memory cage at startup, so `RLIMIT_AS = memory_mb` makes Deno
        # fail to boot rather than cap it. Memory is capped at the V8 heap
        # instead; every other SEC-D1 control applies unchanged.
        limit_address_space=False,
    )


class SubprocessToolRuntime:
    """§17.6 `ToolRuntime`; v0 executes `kind="code"` tools only. The
    idempotency ledger is in-memory until the Postgres `IdempotencyStore`
    lands (P3+); refusal and dedup semantics already match the contract."""

    name: ClassVar[str] = "subprocess"

    def __init__(self, packages: PackageProvider | None = None) -> None:
        self._ledger: dict[str, ToolResult] = {}
        self._packages = packages

    def set_package_provider(self, packages: PackageProvider | None) -> None:
        """Attach the package cache (T3.2). Set by `build_tool_runtime` on the
        registry's singleton, so the worker and the studio share one cache and
        one code path (I3)."""
        self._packages = packages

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

    async def _package_paths(self, input: dict[str, Any], language: str) -> PackagePaths:
        """Resolve the node's declared package set to on-disk paths, building the
        cache entry if this worker hasn't seen it. No declared packages is the
        common case and costs nothing."""
        digest = input.get("package_set_hash")
        if not digest:
            return PackagePaths()
        if self._packages is None:
            raise PackageUnavailable(
                "this step uses packages, but package support isn't configured on this worker"
            )
        return await self._packages.ensure(
            workspace_id=str(input.get("workspace_id") or ""),
            language=language,
            set_hash=str(digest),
        )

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
            return fail(f"SubprocessToolRuntime only executes code tools, got {tool.kind!r}")
        # TI-4: refusal, not a warning, and before anything language-specific —
        # this is the line between "shared worker" and "shared worker running
        # attacker code", so adding a language must never add a second gate.
        if _is_hosted_profile():
            return fail(_HOSTED_REFUSAL)
        language = input.get("language", "python")
        if language not in _LANGUAGES:
            supported = ", ".join(sorted(_LANGUAGES))
            return fail(f"language {language!r} is not supported — choose one of: {supported}")
        code = input.get("code")
        if not isinstance(code, str) or not code.strip():
            return fail("input['code'] must be a non-empty string")

        # CN6: a declared package set must be `ready` *and* built before the
        # sandbox starts. Failing here keeps run time free of registry access.
        try:
            paths = await self._package_paths(input, language)
        except PackageUnavailable as error:
            return fail(str(error))

        payload = json.dumps(
            {
                "code": code,
                "items": input.get("items", []),
                "inputs": input.get("inputs", {}),
                "network": limits.network,
                "egress_allowlist": limits.egress_allowlist,
                "python_path": paths.python_path,
                "read_roots": list(paths.read_roots),
            }
        ).encode()

        try:
            spawn = _spawn_plan(language, limits, paths)
        except MissingRuntime as error:
            return fail(str(error))
        try:
            run = await run_sandboxed(
                spawn.argv,
                payload,
                memory_mb=limits.memory_mb,
                timeout_s=limits.timeout_s,
                network_off=not limits.allow_network,
                files=spawn.files,
                limit_address_space=spawn.limit_address_space,
                extra_env=spawn.extra_env,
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
            if not last:
                return fail(f"code stopped with exit status {run.returncode}")
            return fail(explain_error(last))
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
                "options": [
                    {"value": "python", "label": "Python"},
                    {"value": "javascript", "label": "JavaScript"},
                ],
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
            {
                "name": "packages",
                "label": "Packages",
                "type": "collection",
                "default": [],
                "description": (
                    "Public PyPI or npm packages this step can import. Leave the "
                    "version blank to use the newest at the time you add it — it "
                    "is then locked, so later runs get the same code."
                ),
            },
            {"name": "code", "label": "Code", "type": "code", "required": True},
            {"name": "timeout_s", "label": "Timeout (seconds)", "type": "number", "default": 30},
            {
                "name": "network",
                "label": "Internet access",
                "type": "options",
                "default": "off",
                "options": [
                    {"value": "off", "label": "No internet access"},
                    {"value": "allowlist", "label": "Only these websites"},
                    {"value": "full", "label": "Full internet access"},
                ],
                "description": (
                    "Code steps can't reach the internet unless you allow it. "
                    "Listing specific websites is safer than full access."
                ),
            },
            {
                "name": "network_hosts",
                "label": "Allowed websites",
                "type": "collection",
                "default": [],
                "description": (
                    "One host per row, like api.example.com. Subdomains are "
                    "included. Only used with “Only these websites”."
                ),
            },
        ],
    )

    def __init__(self, runtime: SubprocessToolRuntime | None = None) -> None:
        self._runtime = runtime or SubprocessToolRuntime()

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        items = [item.model_dump(mode="json", by_alias=True) for item in ctx.input_items()]
        limits = ToolLimits(
            timeout_s=int(ctx.param("timeout_s") or 30),
            network=resolve_network_level(ctx.param("network"), ctx.param("allow_network")),
            egress_allowlist=build_hosts(ctx.param("network_hosts")),
        )
        # `input_data` is a collection param: `ctx.param` resolves its `{{ }}`
        # values recursively (§6.7); `build_inputs` validates and flattens.
        try:
            inputs = build_inputs(ctx.param("input_data"))
        except ValueError as error:
            raise RuntimeError(f"Code node failed: {error}") from error
        language = str(ctx.param("language") or "python")
        # The node computes the set hash from its own params — the same function
        # the save path used — so the runtime never has to guess which closure a
        # step meant, and never queries a database itself.
        try:
            specs = build_packages(ctx.param("packages"), language=language)
        except ValueError as error:
            raise RuntimeError(f"Code node failed: {error}") from error
        result = await self._runtime.execute(
            ToolSpec(id=f"code:{ctx.node_id}", kind="code"),
            {
                "language": language,
                "code": ctx.param("code") or "",
                "items": items,
                "inputs": inputs,
                "workspace_id": ctx.workspace_id,
                "package_set_hash": set_hash(specs, language=language) if specs else None,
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
