# ADR 0026 — Code execution is built in, independent of the App Runtime

**Status** Accepted · **Decided** 2026-11-11 · **Accepted** 2026-11-11 (merged to `main` as `3342a5c2`)

*Planned in the `2026-11-11-code-execution-independent` planning subproject (local label D1). Citations are pinned
to `3342a5c2`, the merge commit.*

---

## Context

Tamtree runs code in two ways:

- **Code execution:** the Code node in workflows, and the `code_run` tool and code tools in crews. These are short
  snippets the main app runs itself.
- **The App Runtime (D16):** it hosts complex applications with their own libraries, the way cloud functions do.
  Workflows reach them through the App node.

Before this ADR the two shared one driver. `build_code_runtime` sent Code steps to the App Runtime whenever one
was configured: a self-host endpoint, or per-workspace pods on the `hosted` profile. `code_run` was switched off
in both cases, because the App Runtime agent doesn't speak it. On `hosted`, a Code step could run only if the
workspace's App Runtime was "lifted" (SEC-D3); otherwise it was refused.

## Decision

1. **Code execution always runs in the main app's own sandbox and never depends on the App Runtime.** This covers
   the Code node, crew code tools, `code_run` and the studio's Run code. Only `kind="app"` goes to the App
   Runtime: `packages/ai/tamtree_ai/tool_runtime.py:107 @ 3342a5c2`, `build_app_runtime` at
   `packages/server/tamtree_server/tool_runtime_wiring.py:124 @ 3342a5c2`, and `bind_node_runtimes` at
   `packages/server/tamtree_server/tool_runtime_wiring.py:66 @ 3342a5c2`.
2. **The `hosted` profile runs built-in code too.** SEC-D3's refusal of the subprocess sandbox on `hosted` is
   withdrawn for code execution. Publish admission keeps the plan gate (`code_node`, `network_egress`) but no
   longer lifts Code steps onto the App Runtime: `packages/server/tamtree_server/v1.py:600 @ 3342a5c2`.
3. `Settings.code_run_available()` is true on every profile: `packages/server/tamtree_server/settings.py:405 @ 3342a5c2`.
4. `/api/app-runtime`'s `tier` describes App steps only: `app_runtime` or `unavailable`.

## Consequences

- On `hosted`, tenant code runs in the shared worker's subprocess sandbox: UID drop, rlimits and a network
  namespace (SEC-D1). That is defence-in-depth, **not hostile-tenant isolation**, and the risk is accepted. A
  stronger built-in sandbox (gVisor or nsjail class) is future work, and it stays inside the main app.
- A self-host with `TAMTREE_APP_RUNTIME_ENDPOINT` set now runs Code steps locally and gains `code_run`.
- The hosted deployment at tamtree-app runs the `self_host` profile with no App Runtime, so its behaviour is
  unchanged.
- This supersedes, for code execution, D16's "Code and App on one driver" and its SEC-D3 lift. App steps keep the
  D16 design unchanged.
