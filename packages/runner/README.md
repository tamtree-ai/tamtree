# `packages/runner` (`tamtree_runner`)

**An unimplemented placeholder, not a working package.** `pyproject.toml`
describes it as "Tamtree sandboxed code and tool execution (`ToolRuntime`
implementations)," but the entire source tree is `__init__.py` — a docstring
and `__version__ = "0.1.0.dev0"` — and its one test asserts that version
string. No CLI, no classes, no logic.

**Don't confuse this with the real sandboxed-execution code**, which already
ships and lives elsewhere: `packages/nodes/tamtree_nodes/code.py`
(`SubprocessToolRuntime`) and `packages/nodes/tamtree_nodes/sandbox.py` (UID
drop, rlimits, network-namespace isolation, per §SEC-D1). Anything you came
here looking for — Code-node execution, tool sandboxing — is there instead.

## Depends on / depended on by

Declares `tamtree-sdk` as a dependency but doesn't use it. Depended on by
nothing — no other package or plugin imports `tamtree_runner`.

## Why it's still in the tree

It's a reserved package name and slot in `root_packages`
(import-linter, layers Rule 1) — the boundary is drawn even though nothing
fills it yet. If you're picking up work that would give this package real
content, check with the team first: it isn't clear from the code alone
whether the sandboxed-execution logic in `packages/nodes` is meant to move
here eventually, or whether this package should be retired.
