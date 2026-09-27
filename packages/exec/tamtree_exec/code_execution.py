"""The Code step's execution core — one implementation, two drivers.

Everything here was born in `tamtree_nodes.code` and moved when the App Runtime
gained a second driver (D16, external-runtime batch 2). What the subprocess
driver does on a self-hosted worker and what the runtime agent does inside a
workspace pod must be the *same* execution, not two implementations that agree
for now: same launchers, same JSON protocol, same payload, same error copy. The
agent ships from another repo and installs this wheel, so "byte-identical output
through either driver" is a property of the code rather than a test that would
one day start lying.

Two languages, one contract. Python runs as a clean `python -I` subprocess with
a `sys.addaudithook` that refuses `socket.*` — network is blocked by default and
cannot be re-enabled from inside the process (audit hooks are irremovable).
JavaScript runs as a `deno run` subprocess whose permission flags are built up
from nothing, so network, filesystem, subprocess, and FFI are all denied unless
explicitly granted (D-CN2, signed off at CP-C2). Both speak the same JSON
stdin/stdout protocol and see the same `items`/`inputs`/`variables` bindings.

The SEC-D1 confinement underneath — UID drop, cleared environment, per-invocation
temp CWD, the five rlimits, process-group kill, 10 MB payload caps, network
namespace — is `tamtree_exec.sandbox`, and is applied by `run_code` here so a
caller cannot assemble a weaker one by accident.

What is deliberately *not* here: the hosted-profile gate (SEC-D3 belongs to the
driver selection, not to the execution), package resolution (the subprocess
driver builds sets on the worker; the agent bakes them into its image at build
time, D-RT3), and binary materialization (a node-level opt-in that needs an
`ExecutionContext`). Each stays with the caller that has the context for it.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, NamedTuple

from tamtree_exec.sandbox import (
    DEFAULT_FSIZE_BYTES,
    MAX_PAYLOAD_BYTES,
    PayloadTooLarge,
    SandboxResult,
    UnsafeWorkdirPath,
    run_sandboxed,
)

NetworkLevel = Literal["off", "allowlist", "full"]


@dataclass(frozen=True)
class ExecLimits:
    """The limits one execution runs under — what `run_code` enforces.

    Its own type rather than the kernel's `ToolLimits` because this package
    imports no other Tamtree package (import-linter Rule 9): the runtime agent
    installs it alone, and the product converts at the one seam where a
    `ToolLimits` becomes an execution. Same four fields and defaults, so the
    conversion is a copy, never a decision.
    """

    timeout_s: int = 60
    memory_mb: int = 512
    network: NetworkLevel = "off"
    #: Hosts reachable at `network="allowlist"`; ignored at the other levels.
    egress_allowlist: tuple[str, ...] = ()

    @property
    def allow_network(self) -> bool:
        """Whether any egress is permitted at all."""
        return self.network != "off"


__all__ = [
    "DENO_BIN_ENV",
    "EMPTY_CODE_MESSAGE",
    "ERROR_HINTS",
    "JS_LAUNCHER",
    "LANGUAGES",
    "LAUNCHER_FILENAME",
    "LOG_MAX_BYTES",
    "LOG_MAX_LINES",
    "NO_PACKAGES",
    "PAYLOAD_TOO_LARGE",
    "PY_LAUNCHER",
    "CodeExecution",
    "MissingRuntime",
    "PackagePaths",
    "SpawnPlan",
    "cap_logs",
    "deno_binary",
    "explain_error",
    "run_code",
    "spawn_plan",
    "unsupported_language",
]


class MissingRuntime(Exception):
    """The runtime binary a tool needs (Deno, ffmpeg, …) isn't on this worker."""


class PackagePaths(NamedTuple):
    """Where a built package set lives on the machine that will run the code.

    `read_roots` is what the sandbox must be allowed to read — passed straight to
    the SEC-D1 confinement rather than assembled there, so adding a language
    cannot accidentally widen the filesystem grant.
    """

    #: Directory to prepend to `sys.path` (Python), or None.
    python_path: str | None = None
    #: `DENO_DIR` holding the cached npm modules (JavaScript), or None.
    deno_dir: str | None = None
    read_roots: tuple[str, ...] = ()


PY_LAUNCHER = r"""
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
    sys.__stderr__.write(captured.getvalue())
    traceback.print_exc(file=sys.__stderr__)
    # D16 (F): and the same logs on the result channel, structured, so the
    # runtime can hand them to the step row without having to tell user output
    # apart from a traceback in one stderr blob. stdout is ours alone — user
    # writes were redirected to `captured` above — so nothing the code printed
    # can forge this envelope. `ok` is what marks it as the failure shape; the
    # error sentence still comes from stderr's last line (I5), unchanged.
    json.dump({"ok": False, "logs": captured.getvalue()}, result_channel)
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

JS_LAUNCHER = r"""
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
  // D16 (F): the same logs on the result channel, structured, so the runtime
  // can put them on the step row without separating user output from the error
  // line in one stderr blob. stdout is the launcher's alone — `console.*` was
  // rebound to the buffer above — so user code cannot forge this envelope.
  await write(Deno.stdout, JSON.stringify({ ok: false, logs: logs.join("\n") }));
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

LOG_MAX_LINES = 200
LOG_MAX_BYTES = 64 * 1024

#: I5, as signed off at CP-C1: *prefix* the exception, never replace it. A
#: mapper that paraphrases an exception it doesn't recognise produces confident
#: nonsense, so only the handful that genuinely recur get a sentence, and the
#: original line always follows verbatim. Anything unrecognised passes through
#: untouched. Keys are matched against the start of the error line.
ERROR_HINTS: tuple[tuple[str, str], ...] = (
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
NONE_HINT = "Something your code expected to have a value was empty."


def explain_error(message: str) -> str:
    """Prepend one plain sentence to the recurring failures, keeping the
    exception line intact behind it."""
    line = message.strip()
    if not line:
        return message
    if "NoneType" in line or "of null" in line or "of undefined" in line:
        return f"{NONE_HINT} {line}"
    for prefix, hint in ERROR_HINTS:
        if line.startswith(prefix):
            return f"{hint} {line}"
    return line


MAX_PAYLOAD_MB = MAX_PAYLOAD_BYTES // (1024 * 1024)
# SEC-D1 caps both directions at 10 MB and treats an over-cap as a node error.
# Truncating instead would hand the next step a short answer that looks whole.
PAYLOAD_TOO_LARGE = {
    "stdin": (
        f"the items and Input Data sent to your code are over the {MAX_PAYLOAD_MB} MB limit — "
        "filter or batch them in an earlier step"
    ),
    "stdout": (
        f"your code produced more than {MAX_PAYLOAD_MB} MB of output — "
        "return fewer or smaller items"
    ),
    "stderr": (
        f"your code produced more than {MAX_PAYLOAD_MB} MB of error output — "
        "check for a print or exception inside a large loop"
    ),
}


def cap_logs(text: str) -> list[str]:
    """Split captured stdout/stderr into lines, keeping only the tail within the
    line and byte caps (T1.3). Over-cap prepends a plain-language truncation
    notice so the UI never silently drops output."""
    if not text:
        return []
    truncated = False
    encoded = text.encode("utf-8", "replace")
    if len(encoded) > LOG_MAX_BYTES:
        text = encoded[-LOG_MAX_BYTES:].decode("utf-8", "replace")
        truncated = True
    lines = text.splitlines()
    if len(lines) > LOG_MAX_LINES:
        lines = lines[-LOG_MAX_LINES:]
        truncated = True
    if truncated:
        return ["… earlier log output was truncated …", *lines]
    return lines


LANGUAGES = ("python", "javascript")

#: Override to point at a specific Deno binary; otherwise it is found on `PATH`.
DENO_BIN_ENV = "TAMTREE_DENO_BIN"

LAUNCHER_FILENAME = "_tamtree_launcher.js"


class SpawnPlan(NamedTuple):
    argv: Callable[[str], list[str]]
    files: dict[str, str]
    limit_address_space: bool
    extra_env: dict[str, str]


def deno_binary() -> str:
    binary = os.environ.get(DENO_BIN_ENV) or shutil.which("deno")
    if not binary:
        raise MissingRuntime(
            "JavaScript needs the Deno runtime installed on the worker — "
            "install it, or switch this step to Python"
        )
    return binary


def spawn_plan(language: str, limits: ExecLimits, paths: PackagePaths) -> SpawnPlan:
    if language == "python":
        # The launcher puts the cache on sys.path itself (it is in the payload),
        # so nothing leaks through the environment.
        return SpawnPlan(
            argv=lambda _workdir: [sys.executable, "-I", "-c", PY_LAUNCHER],
            files={},
            limit_address_space=True,
            extra_env={},
        )

    deno = deno_binary()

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
        command.append(os.path.join(workdir, LAUNCHER_FILENAME))
        return command

    return SpawnPlan(
        argv=argv,
        files={LAUNCHER_FILENAME: JS_LAUNCHER},
        extra_env=({"DENO_DIR": paths.deno_dir} if paths.deno_dir else {}),
        # SEC-D1 divergence, flagged not silent: V8 reserves a multi-terabyte
        # virtual-memory cage at startup, so `RLIMIT_AS = memory_mb` makes Deno
        # fail to boot rather than cap it. Memory is capped at the V8 heap
        # instead; every other SEC-D1 control applies unchanged.
        limit_address_space=False,
    )


#: "No package set" — a module-level singleton so `run_code` can default to it
#: without constructing one per call.
NO_PACKAGES = PackagePaths()

#: Both refusals a caller may need to make *before* it has resolved packages or
#: fetched binaries, and which `run_code` also makes for itself. One definition
#: each, because two copies of a sentence shown to an author are two sentences
#: that drift.
EMPTY_CODE_MESSAGE = "input['code'] must be a non-empty string"


def unsupported_language(language: object) -> str:
    supported = ", ".join(sorted(LANGUAGES))
    return f"language {language!r} is not supported — choose one of: {supported}"


@dataclass
class CodeExecution:
    """One code step's outcome, before any caller wraps it in a `ToolResult`.

    `ok=False` carries a sentence written for the person who wrote the step —
    every refusal in `run_code` produces one, and none of them raise, because a
    step failing is an ordinary outcome and an exception here would make each
    caller re-derive the same copy.
    """

    ok: bool
    error: str | None = None
    items: list[Any] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)
    duration_ms: int = 0
    #: The launcher's parsed stdout, for a caller that needs more than `items` —
    #: the `output_files` manifest of a materializing step, specifically.
    raw: dict[str, Any] = field(default_factory=dict)
    #: Files the sandbox collected before teardown, keyed by declared name.
    output_files: dict[str, bytes] = field(default_factory=dict)


async def run_code(
    *,
    code: str,
    language: str,
    items: list[Any],
    inputs: dict[str, Any] | None = None,
    variables: dict[str, Any] | None = None,
    limits: ExecLimits,
    paths: PackagePaths = NO_PACKAGES,
    binary_files: dict[str, bytes] | None = None,
    collect: Callable[[str, SandboxResult], dict[str, bytes]] | None = None,
    fsize_limit_bytes: int = DEFAULT_FSIZE_BYTES,
) -> CodeExecution:
    """Run one code step under SEC-D1 confinement and normalise what came back.

    This is the whole execution: build the launcher payload, choose the spawn
    plan, confine it, and turn stdout, a non-zero exit, a timeout or an
    over-cap payload into the one shape both drivers report. A caller adds only
    what it alone knows — the subprocess driver adds the hosted gate and package
    resolution, the agent adds the gRPC envelope.
    """
    started = time.monotonic()

    def elapsed() -> int:
        return int((time.monotonic() - started) * 1000)

    def fail(message: str, logs: list[str] | None = None) -> CodeExecution:
        return CodeExecution(ok=False, error=message, logs=logs or [], duration_ms=elapsed())

    def failure_logs(stdout: bytes) -> list[str]:
        """D16 (F): what the code printed before it broke.

        The launchers write `{"ok": false, "logs": …}` on the result channel on
        their way out, precisely so this does not have to separate user output
        from a traceback inside one stderr blob. Anything else on stdout — an
        empty channel, a half-written line from a process killed mid-write, or
        an *older* launcher that predates the envelope — reads as "no logs
        recovered" rather than as an error: this runs on a path that has already
        failed, and a second failure here would replace the author's error
        message with ours.
        """
        try:
            envelope = json.loads(stdout)
        except (json.JSONDecodeError, ValueError):
            return []
        if not isinstance(envelope, dict) or envelope.get("ok") is not False:
            return []
        captured = envelope.get("logs")
        return cap_logs(captured) if isinstance(captured, str) else []

    if language not in LANGUAGES:
        return fail(unsupported_language(language))
    if not code.strip():
        return fail(EMPTY_CODE_MESSAGE)

    payload = json.dumps(
        {
            "code": code,
            "items": items,
            "inputs": inputs or {},
            # §6.7 `$vars`, forwarded to the launcher's `variables` binding.
            # Rebuilt key by key rather than passed through, so a field the node
            # sets and this list forgets reaches the sandbox as silently absent
            # — which is how `variables` bound empty on its first run. Anything
            # new a caller sends belongs here too.
            "variables": variables or {},
            "network": limits.network,
            "egress_allowlist": limits.egress_allowlist,
            "python_path": paths.python_path,
            "read_roots": list(paths.read_roots),
        }
    ).encode()

    try:
        spawn = spawn_plan(language, limits, paths)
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
            collect=collect,
            fsize_limit_bytes=fsize_limit_bytes,
            limit_address_space=spawn.limit_address_space,
            extra_env=spawn.extra_env,
        )
    except PayloadTooLarge as error:
        return fail(PAYLOAD_TOO_LARGE[error.channel])
    except UnsafeWorkdirPath as error:
        return fail(f"an output file path escapes the step's folder: {error}")

    if run.timed_out:
        # Killed, so the launcher never reached its `except` and the result
        # channel is normally empty — `failure_logs` returns `[]` and the step
        # simply records none. It is asked anyway because a launcher that did
        # manage to flush should not have its output thrown away for the sake of
        # a symmetry.
        return fail(
            f"code timed out after {limits.timeout_s}s and was killed",
            failure_logs(run.stdout),
        )
    if run.returncode != 0:
        # I5: lead with what the code actually said (the traceback's last line),
        # not the exit status — "exited with status 1" is machine noise in front
        # of the only useful sentence.
        detail = run.stderr.decode(errors="replace").strip().splitlines()
        last = detail[-1].strip() if detail else ""
        logs = failure_logs(run.stdout)
        if not last:
            return fail(f"code stopped with exit status {run.returncode}", logs)
        return fail(explain_error(last), logs)
    try:
        output = json.loads(run.stdout)
    except json.JSONDecodeError:
        return fail("code produced invalid JSON output")
    return CodeExecution(
        ok=True,
        items=output.get("items", []),
        logs=cap_logs(output.get("logs", "")),
        duration_ms=elapsed(),
        raw=output,
        output_files=run.output_files,
    )
