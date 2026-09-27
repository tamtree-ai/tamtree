# `packages/runner` (`tamtree_runner`)

**An unimplemented placeholder, not a working package.** `pyproject.toml`
describes it as "Tamtree sandboxed code and tool execution (`ToolRuntime`
implementations)," but the entire source tree is `__init__.py` — a docstring
and `__version__ = "0.1.0.dev0"` — and its one test asserts that version
string. No CLI, no classes, no logic.

**Don't confuse this with the real sandboxed-execution code**, which already
ships and lives elsewhere: `packages/nodes/tamtree_nodes/code.py`
(`SubprocessToolRuntime`) and `packages/exec/tamtree_exec/sandbox.py` (UID drop,
rlimits, network-namespace isolation, per §SEC-D1 — moved into the SDK by D16 so
the out-of-repo App Runtime agent installs the same controls rather than forking
them). Anything you came here looking for — Code-node execution, tool
sandboxing — is there instead.

## Depends on / depended on by

Declares `tamtree-kernel` as a dependency but doesn't use it. Depended on by
nothing — no other package or plugin imports `tamtree_runner`.

## Why it's still in the tree

It's a reserved package name and slot in `root_packages`
(import-linter, layers Rule 1) — the boundary is drawn even though nothing
fills it yet. **D16 settled what it was reserved for, in the negative:** the
out-of-process runtime ships from the separate `tamtree-runtime` repo, not from
here, and the sandbox primitives went up into the SDK rather than sideways into
this package. Nothing is now planned to fill it; retiring it is a loose end for
a later batch of `changes/2026-08-21-external-runtime/`.
