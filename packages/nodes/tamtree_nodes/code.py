"""Code node + `SubprocessToolRuntime` (§6.6, §17.6).

Two languages, one contract. Python runs as a clean `python -I` subprocess with
a `sys.addaudithook` that refuses `socket.*` — network is blocked by default and
cannot be re-enabled from inside the process (audit hooks are irremovable).
JavaScript runs as a `deno run` subprocess whose permission flags are built up
from nothing, so network, filesystem, subprocess, and FFI are all denied unless
explicitly granted (D-CN2, signed off at CP-C2). Both speak the same JSON
stdin/stdout protocol and see the same `items`/`inputs`/`variables` bindings.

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
    BinaryStore,
    ExecutionContext,
    Item,
    NodeConfigurationError,
    NodeManifest,
    ToolLimits,
    ToolResult,
    ToolSpec,
)
from tamtree_sdk.items import BinaryRef
from tamtree_sdk.tools import NetworkLevel

from tamtree_nodes.packages import (
    PackagePaths,
    PackageProvider,
    PackageUnavailable,
    build_packages,
    set_hash,
)
from tamtree_nodes.runtime_base import CtxBinaryStore, MissingRuntime, is_hosted_profile
from tamtree_nodes.sandbox import (
    DEFAULT_FSIZE_BYTES,
    MAX_PAYLOAD_BYTES,
    PayloadTooLarge,
    SandboxResult,
    UnsafeWorkdirPath,
    run_sandboxed,
    safe_workdir_path,
)
from tamtree_nodes.utility import _manifest

# Shared with the curated-CLI runtime (T7b), kept under their historical private
# names here so existing call sites and `from tamtree_nodes.code import
# MissingRuntime` stay valid.
_is_hosted_profile = is_hosted_profile
_CtxBinaryStore = CtxBinaryStore

__all__ = [
    "CodeNode",
    "MissingRuntime",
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

# `variables` is the run's $vars as of dispatch, read-only in practice:
# it is a copy, so assigning to it changes nothing outside this process.
# D3(a) keeps Set Variable the single writer, and a binding that looked
# writable would be the one way to make that rule invisible.
# `.get` rather than `[...]`: a runtime rolled forward ahead of a worker
# is a real deployment state, and an older payload should bind an empty
# dict rather than KeyError on every step.
scope = {
    "items": payload["items"],
    "inputs": payload.get("inputs", {}),
    "variables": dict(payload.get("variables") or {}),
}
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
    #
    # The marker between the two is what lets `_run` tell them apart: everything
    # above it is the author's own print output and belongs in the Logs pane,
    # everything below is ours. Without it the whole stream was indistinguishable
    # from a traceback, so the runtime kept the last line and dropped the rest —
    # every print written to explain the failure, discarded at the failure.
    # Kept in step with `_TRACEBACK_MARK`, which is the literal spelled here.
    sys.__stderr__.write(captured.getvalue())
    sys.__stderr__.write("\n__TAMTREE_TRACEBACK__\n")
    traceback.print_exc(file=sys.__stderr__)
    raise SystemExit(1)
sys.stdout = result_channel
# `output_files` (P14 T7) is the optional materialize manifest: when the step
# opted into materialize_binaries, user code sets it to a list of
# {path, item, name, mime_type} the runtime reads back off disk. Absent on
# every ordinary step, so the shape is unchanged for them.
json.dump(
    {
        "items": scope.get("items", []),
        "logs": captured.getvalue(),
        "output_files": scope.get("output_files", []),
    },
    result_channel,
)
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

// AsyncFunction rather than eval: it gives `items`/`inputs`/`variables` as
// real bindings, supports top-level await, and lets the code reassign `items`
// the same way the Python launcher's exec scope does.
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
try {
  // `output_files` (P14 T7) is the optional materialize manifest — a var the
  // step may set; `typeof` keeps it safe to reference when it never declared
  // one, so an ordinary step's output shape is unchanged.
  const run = new AsyncFunction(
    "items",
    "inputs",
    // The run's $vars as of dispatch. A fresh object per step, so mutating it
    // changes nothing outside this process — D3(a) keeps Set Variable the one
    // writer. `?? {}` for the same reason the Python launcher defaults: a
    // runtime ahead of its worker should bind empty, not throw.
    "variables",
    payload.code +
      "\n;const __of = typeof output_files !== 'undefined' ? output_files : [];" +
      "\n;return {items: items, output_files: __of};",
  );
  const out = await run(payload.items, payload.inputs ?? {}, { ...(payload.variables ?? {}) });
  await write(
    Deno.stdout,
    JSON.stringify({
      items: out.items ?? [],
      logs: logs.join("\n"),
      output_files: out.output_files ?? [],
    }),
  );
} catch (error) {
  // Keep any logs emitted before the failure, then one clean final line the
  // runtime turns into the node error (I5) — not Deno's stack trace, which
  // names our launcher file and means nothing to the person who wrote the code.
  if (logs.length) await write(Deno.stderr, logs.join("\n") + "\n");
  // See the Python launcher: above this line is the author's console output,
  // below it the one line the runtime turns into the node error. Written even
  // with nothing logged, so `_run` splits the same way every time.
  await write(Deno.stderr, "__TAMTREE_TRACEBACK__\n");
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

#: Written to stderr by both launchers between the author's captured output and
#: the traceback/error line that follows it. Spelled literally in each launcher
#: (they are source strings, not f-strings) — change one, change all three.
_TRACEBACK_MARK = "__TAMTREE_TRACEBACK__"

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


#: SEC-D3 / TI-4. The hosted gate itself is `is_hosted_profile` in
#: `runtime_base` (shared with the curated runtime); this is the code-node's own
#: refusal copy.
_HOSTED_REFUSAL = (
    "Code steps are turned off on this deployment. Running customer code in the "
    "shared subprocess sandbox is only supported on self-hosted installations "
    "(SEC-D3); hosted multi-tenant requires the per-tool pod runtime."
)


#: P14 T7. The per-invocation `RLIMIT_FSIZE` carve-out for a code step that opted
#: into `materialize_binaries` — well above the 64 MB SEC-D1 default so a
#: realistic short-form video render fits, config-overridable. Bounded by the
#: workspace storage quota once T9.3 lands; a fixed ceiling until then. Only ever
#: reached on the self-hosted subprocess path — SEC-D3 refuses all code on hosted
#: (`_is_hosted_profile`) before materialization runs, so no extra gate is needed.
_MATERIALIZE_FSIZE_ENV = "TAMTREE_CODE_MATERIALIZE_FSIZE"
_DEFAULT_MATERIALIZE_FSIZE = 512 * 1024 * 1024


def _materialize_fsize_bytes() -> int:
    raw = os.environ.get(_MATERIALIZE_FSIZE_ENV)
    if raw:
        try:
            return max(1, int(raw))
        except ValueError:
            pass
    return _DEFAULT_MATERIALIZE_FSIZE


#: A step may declare at most this many output files — a bound on the manifest,
#: separate from the per-file `RLIMIT_FSIZE` byte ceiling.
_MAX_OUTPUT_FILES = 32


class _OutputManifestError(Exception):
    """The materialize output manifest is malformed or names a missing file."""


async def _materialize_inputs(
    items: list[Any], store: BinaryStore
) -> tuple[list[Any], dict[str, bytes]]:
    """Fetch each input item's binary refs to per-item workdir paths and inject
    that path beside the ref (`items[i].binary[name].path`). Returns rewritten
    items (shallow copies — originals untouched) plus the name→bytes map the
    sandbox writes into the workdir before exec."""
    binary_files: dict[str, bytes] = {}
    out: list[Any] = []
    for idx, item in enumerate(items):
        refs = item.get("binary") if isinstance(item, dict) else None
        if not isinstance(refs, dict) or not refs:
            out.append(item)
            continue
        new_refs: dict[str, Any] = {}
        for name, ref_dict in refs.items():
            ref = BinaryRef.model_validate(ref_dict)
            rel = f"_in/{idx}/{name}"
            binary_files[rel] = await store.get_binary(ref)
            new_refs[name] = {**ref_dict, "path": rel} if isinstance(ref_dict, dict) else ref_dict
        out.append({**item, "binary": new_refs})
    return out, binary_files


def _collect_declared_outputs(workdir: str, result: SandboxResult, fsize: int) -> dict[str, bytes]:
    """Runs inside `run_sandboxed` before teardown: parse the stdout manifest,
    confirm each declared path stays in the workdir, and read the bytes back.
    A missing or over-ceiling file is an error, never a silent skip (SEC-D1)."""
    try:
        manifest = json.loads(result.stdout).get("output_files", [])
    except json.JSONDecodeError:
        return {}
    if not isinstance(manifest, list):
        raise _OutputManifestError("output_files must be a list")
    if len(manifest) > _MAX_OUTPUT_FILES:
        raise _OutputManifestError(f"a step may declare at most {_MAX_OUTPUT_FILES} output files")
    files: dict[str, bytes] = {}
    for entry in manifest:
        if not isinstance(entry, dict):
            raise _OutputManifestError("each output_files entry must be an object")
        path = entry.get("path")
        if not isinstance(path, str):
            raise _OutputManifestError("each output_files entry needs a string 'path'")
        target = safe_workdir_path(workdir, path)  # raises UnsafeWorkdirPath
        try:
            size = os.path.getsize(target)
        except OSError:
            raise _OutputManifestError(f"declared output file was not written: {path}") from None
        if size > fsize:
            raise _OutputManifestError(f"output file {path!r} exceeds the {fsize}-byte limit")
        with open(target, "rb") as handle:
            files[path] = handle.read()
    return files


async def _attach_outputs(
    out_items: list[Any],
    manifest: list[Any],
    output_files: dict[str, bytes],
    store: BinaryStore,
) -> list[Any]:
    """Persist each declared output file via `put_binary` and attach the ref to
    the named output item (`items[item].binary[name]`). Refs only — the bytes
    are already in the object store, never in the item (§6.2)."""
    if not manifest:
        return out_items
    items = [dict(it) if isinstance(it, dict) else it for it in out_items]
    for entry in manifest:
        path = entry.get("path")
        idx = entry.get("item", 0)
        name = entry.get("name")
        if not isinstance(name, str) or not name:
            raise _OutputManifestError("each output_files entry needs a string 'name'")
        if not isinstance(idx, int) or not (0 <= idx < len(items)):
            raise _OutputManifestError(f"output_files points at item {idx!r}, which does not exist")
        blob = output_files.get(path) if isinstance(path, str) else None
        if blob is None:
            raise _OutputManifestError(f"declared output file was not read back: {path}")
        target = items[idx]
        if not isinstance(target, dict):
            raise _OutputManifestError(f"output item {idx} is not an object")
        mime = entry.get("mime_type") or "application/octet-stream"
        ref = await store.put_binary(blob, str(mime), os.path.basename(str(path)))
        binary = dict(target.get("binary") or {})
        binary[name] = ref.model_dump(mode="json")
        target["binary"] = binary
    return items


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
        # P14 T7: `binary_store` is consumed only on the opt-in
        # `materialize_binaries` path, which needs a bidirectional `BinaryStore`
        # (get + put). The Code node always hands one; any other caller's
        # put-only handle simply never triggers materialization.
        if tool.side_effecting and idempotency_key is None:
            raise ValueError(f"tool {tool.id!r} is side-effecting: idempotency_key is required")
        if idempotency_key is not None and idempotency_key in self._ledger:
            return self._ledger[idempotency_key].model_copy(update={"deduplicated": True})
        result = await self._run(tool, input, limits, binary_store)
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

    async def _run(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        limits: ToolLimits,
        binary_store: BinaryPutter | None = None,
    ) -> ToolResult:
        started = time.monotonic()

        def fail(message: str, logs: list[str] | None = None) -> ToolResult:
            # A failure reports `output` only when it has logs to carry: every
            # other refusal here happens before the sandbox exists, and an empty
            # dict would tell the caller "ran, printed nothing" about code that
            # never started.
            return ToolResult(
                ok=False,
                output={"logs": logs} if logs else None,
                error=message,
                duration_ms=int((time.monotonic() - started) * 1000),
            )

        if tool.kind != "code":
            return fail(f"SubprocessToolRuntime only executes code tools, got {tool.kind!r}")
        # TI-4: refusal, not a warning, and before anything language-specific —
        # this is the line between "shared worker" and "shared worker running
        # attacker code", so adding a language must never add a second gate.
        # Materialization is a subset of "code runs", so this also gates it off
        # on hosted (SEC-D3) before any binary is fetched — no extra gate (T7).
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

        # P14 T7 ingress: when the step opted into materialize_binaries, fetch
        # each input item's binary refs to the workdir and inject their paths
        # alongside the ref, so user code sees items[i].binary[name].path.
        items = input.get("items", [])
        materialize = bool(input.get("materialize_binaries"))
        binary_files: dict[str, bytes] = {}
        fsize = DEFAULT_FSIZE_BYTES
        if materialize:
            if not isinstance(binary_store, BinaryStore):
                return fail("materialize_binaries needs a binary store — this worker has none")
            fsize = int(input.get("materialize_fsize_bytes") or _DEFAULT_MATERIALIZE_FSIZE)
            try:
                items, binary_files = await _materialize_inputs(items, binary_store)
            except FileNotFoundError as error:
                return fail(f"an input binary could not be read: {error}")

        payload = json.dumps(
            {
                "code": code,
                "items": items,
                "inputs": input.get("inputs", {}),
                # §6.7 `$vars`, forwarded to the launcher's `variables` binding.
                # This dict is rebuilt key by key rather than passed through, so
                # a field the node sets and this list forgets reaches the
                # sandbox as silently absent — which is how `variables` bound
                # empty on its first run. Anything new the node sends belongs
                # here too.
                "variables": input.get("variables") or {},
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
                binary_files=binary_files or None,
                collect=(lambda wd, res: _collect_declared_outputs(wd, res, fsize))
                if materialize
                else None,
                fsize_limit_bytes=fsize,
                limit_address_space=spawn.limit_address_space,
                extra_env=spawn.extra_env,
            )
        except PayloadTooLarge as error:
            return fail(_PAYLOAD_TOO_LARGE[error.channel])
        except UnsafeWorkdirPath as error:
            return fail(f"an output file path escapes the step's folder: {error}")
        except _OutputManifestError as error:
            return fail(str(error))

        if run.timed_out:
            return fail(f"code timed out after {limits.timeout_s}s and was killed")
        if run.returncode != 0:
            # I5: lead with what the code actually said (the traceback's last
            # line), not the exit status — "exited with status 1" is machine
            # noise in front of the only useful sentence.
            #
            # And keep what the code printed on the way there. Both launchers
            # flush the author's captured output ahead of `_TRACEBACK_MARK`
            # precisely so this branch can report it, which it did not: a run
            # that failed came back with no logs at all, so the Logs pane said
            # "Nothing logged" under a traceback the print was written to
            # explain. A failing run is when a print is worth most.
            stderr_text = run.stderr.decode(errors="replace")
            captured, marked, traced = stderr_text.partition(_TRACEBACK_MARK)
            # No marker means the launcher never reached its own handler (a
            # segfault, an OOM kill, the sandbox itself refusing): nothing on
            # that stream is the author's, so it stays out of the Logs pane and
            # the whole text is read for the error line, exactly as before.
            logs = _cap_logs(captured.strip("\n")) if marked else []
            detail = (traced if marked else stderr_text).strip().splitlines()
            last = detail[-1].strip() if detail else ""
            if not last:
                return fail(f"code stopped with exit status {run.returncode}", logs)
            return fail(explain_error(last), logs)
        try:
            output = json.loads(run.stdout)
        except json.JSONDecodeError:
            return fail("code produced invalid JSON output")
        out_items = output.get("items", [])
        if materialize:
            # `binary_store` is a `BinaryStore` here (checked above).
            try:
                out_items = await _attach_outputs(
                    out_items,
                    output.get("output_files", []),
                    run.output_files,
                    binary_store,  # type: ignore[arg-type]
                )
            except _OutputManifestError as error:
                return fail(str(error))
        return ToolResult(
            ok=True,
            output={
                "items": out_items,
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
            "incoming items), `inputs` (your Inputs values) and `variables` "
            "(the flow's variables, read-only). Set `items` to what the next "
            "step should receive."
        ),
        category="Flow",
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
                # Labelled "Inputs", matching the binding it becomes. "Input
                # Data" collided with the *incoming* items — the editor had
                # three labels containing "input" for three different things —
                # and the binding's own name is the one word that cannot be
                # ambiguous here.
                "name": "input_data",
                "label": "Inputs",
                "type": "collection",
                "default": [],
                # Described in *time order*, not by notation. The two spellings
                # on this card — `{{ }}` in the row, `inputs['name']` in the
                # editor — are one wire's two ends, resolved by two different
                # engines at two different moments, and a sentence naming both
                # notations at once (the previous wording) explains neither.
                # What an author needs is that the fetching has already
                # happened by the time their code runs.
                "description": (
                    "Tamtree works these out before your code runs, then hands "
                    "them over. Your code just reads the value — {{ }} never "
                    "goes inside code."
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
            {
                # T3.10: the *inferred* provenance of this step's output
                # contract (§17.12). Windmill infers a code step's parameter
                # types from its signature; nobody infers a code step's
                # *output*, which is why a substring node's downstream fields
                # are a mystery everywhere. Filled by "Use this shape" after a
                # run — the observed schema promoted to a statement the author
                # has looked at — and editable as typed rows after that.
                #
                # Descriptive, never enforced, like every other schema here: a
                # code step whose output stops matching gets a drift badge, not
                # a failed run.
                # "What this step produces" read as a second thing to fill in,
                # sitting six sections below the editor whose items it
                # describes. It is a promise about the returned items, so it is
                # named after them and the editor now carries it directly.
                "name": "output_schema",
                "label": "Returned items — expected shape",
                "type": "json",
                "description": (
                    "The fields later steps can offer from this one, before it has run. "
                    "Run your code and use “Use this shape” to fill it in."
                ),
            },
            {
                "name": "materialize_binaries",
                "label": "Work with binary files",
                "type": "boolean",
                "default": False,
                "description": (
                    "Give your code the attached files on disk: each incoming "
                    "attachment appears at items[i].binary[name].path, and any "
                    "file you list in output_files is saved back as an "
                    "attachment. Self-hosted only."
                ),
            },
        ],
    )

    def __init__(self, runtime: SubprocessToolRuntime | None = None) -> None:
        self._runtime = runtime or SubprocessToolRuntime()

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        # A step with an empty code box does nothing, so it *is* nothing: the
        # items go straight out and the run carries on. Short-circuited here
        # rather than handed to the sandbox because a step that runs no code
        # should not need a runtime installed, a package cache, or a hosted
        # profile that permits code at all — an empty JavaScript step failing
        # with "needs the Deno runtime" would be absurd.
        #
        # Pass-through, never zero items: `emitted_ports` counts only ports
        # that carried something (activities/pipeline.py), so emitting nothing
        # prunes every downstream step — an empty step in the middle of a flow
        # would silently delete the rest of it. Passing items through is also
        # exactly what both launchers already do when `exec`/`AsyncFunction`
        # runs an empty body, so this is the same answer by a cheaper route.
        #
        # The blank box is surfaced as an editor-time warning on the required
        # `code` param, not as a run failure — a half-built step is a normal
        # state to save and test through, and failing the run said otherwise.
        blank = ctx.param("code")
        if not isinstance(blank, str) or not blank.strip():
            return {"main": list(ctx.input_items())}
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
            raise NodeConfigurationError(f"Code node failed: {error}") from error
        language = str(ctx.param("language") or "python")
        # The author's params are checked here, before the runtime, and as
        # `NodeConfigurationError` — the seam that says "this is the flow, not
        # the platform". Left as a bare `RuntimeError`, a bad param was
        # classified `platform.unexpected` and the run banner apologised for an
        # outage ("not caused by your workflow configuration") over the one
        # thing the author had to fix. The runtime keeps its own copies of
        # these checks: it is a public entry point in its own right, and empty
        # code is the one case where the two layers differ on purpose — the
        # runtime still refuses it (give it code or don't call it), while the
        # node above has already turned that case into a no-op.
        code = blank
        if language not in _LANGUAGES:
            supported = ", ".join(sorted(_LANGUAGES))
            raise NodeConfigurationError(
                f"Code node failed: language {language!r} is not supported — "
                f"choose one of: {supported}"
            )
        # The node computes the set hash from its own params — the same function
        # the save path used — so the runtime never has to guess which closure a
        # step meant, and never queries a database itself.
        try:
            specs = build_packages(ctx.param("packages"), language=language)
        except ValueError as error:
            raise NodeConfigurationError(f"Code node failed: {error}") from error
        # P14 T7: only when the step opts in does the runtime get a binary
        # handle (built off this node's own ctx — no worker-boot wiring) and the
        # materialize flags. An ordinary step passes neither.
        materialize = bool(ctx.param("materialize_binaries"))
        result = await self._runtime.execute(
            ToolSpec(id=f"code:{ctx.node_id}", kind="code"),
            {
                "language": language,
                "code": code,
                "items": items,
                "inputs": inputs,
                # §6.7: the run's variables, forwarded rather than resolved.
                # `ctx.variables()` is the snapshot fixed when this step was
                # dispatched (SDK 1.14.0), which is the same value an expression
                # in any other param would read as `$vars` on this step — so the
                # binding and `{{ $vars[...] }}` cannot disagree.
                "variables": ctx.variables(),
                "workspace_id": ctx.workspace_id,
                "package_set_hash": set_hash(specs, language=language) if specs else None,
                "materialize_binaries": materialize,
                "materialize_fsize_bytes": _materialize_fsize_bytes() if materialize else None,
            },
            workspace_id=ctx.workspace_id,
            idempotency_key=None,
            limits=limits,
            binary_store=_CtxBinaryStore(ctx) if materialize else None,
        )
        # Captured print/console output rides the node's existing logger — the
        # same diagnostic path errors use, not a new SSE channel (T1.3). The
        # in-editor Run Code endpoint returns these logs directly (T1.5).
        #
        # Emitted before the failure check, not after it: a step that raised is
        # the case where the print explaining it matters most, and the runtime
        # now carries those logs on a failed result rather than dropping them.
        logs = (result.output or {}).get("logs", [])
        if logs:
            ctx.logger.info("Code node output:\n%s", "\n".join(logs))
        if not result.ok:
            raise RuntimeError(f"Code node failed: {result.error}")
        raw_items = (result.output or {}).get("items", [])
        if not isinstance(raw_items, list):
            raise RuntimeError("code must leave `items` as a list of objects")
        outputs: list[Item] = []
        for raw in raw_items:
            if not isinstance(raw, dict):
                raise RuntimeError("code must leave `items` as a list of objects")
            outputs.append(Item.model_validate(raw if "json" in raw else {"json": raw}))
        return {"main": outputs}
