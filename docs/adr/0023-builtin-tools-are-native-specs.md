# ADR 0023 — Built-in tools are synthetic native specs, not catalog rows

**Status** Accepted · **Decided** 2026-10-31 · **Accepted** 2026-11-02 (merged to `main` as `4b1ad849`)

*Planned in the `2026-10-31-crew-essentials` planning subproject (local label D-CE4, task CE4; the `code_run` addendum is CE15). Citations are pinned to `4b1ad849`, the merge commit.*

---

## Context

Agents and crew members need a few first-party tools that work with no MCP setup: `web_fetch`, `http_request`, `web_search` and `current_datetime`. Tamtree already has two ways to put a tool in front of a model:

1. **Catalog rows** (`tools`, attached through `agent_tools`). Each workspace has its own rows, with review status, sync and side-effect flags.
2. **Synthetic native specs.** `knowledge_search` has no row: `agentresolver._knowledge_tool_spec` builds its `ToolSpec` at graph build from what the version has attached.

## Decision

Built-ins follow the second pattern.

- **Registry in code.** `tamtree_ai.builtin_tools.BUILTIN_TOOLS` holds the id (also the name the model calls, from the `[A-Za-z0-9_-]` alphabet), the native `entrypoint` (`builtin.<id>`), the description and input schema shown to the model, and the `side_effecting` and `untrusted_source` flags.
- **Stored state is only what's switched on.** `agent_versions.builtin_tools jsonb NOT NULL DEFAULT '[]'` holds one `{id, allow_autonomous}` per enabled tool, and a blank crew member uses the same shape in its `builtin_tools` param. Turning a tool off takes effect on the next run, with no cleanup.
- **The harness binds them, not the resolver.** `CrewConfig.builtin_tools` and `MemberConfig.builtin_tools` carry the entries. At graph build, `with_builtin_tools(tools, builtin_tools)` adds the native specs beside the catalog specs, both for the tools the model gets and for the approval gate. The resolver only passes the stored entries through, dropping ids the registry no longer knows. A member referencing an agent inherits `builtin_tools` field by field, like every other inherited field.
  - *Deviation from the crew-essentials plan, which had the resolver build the specs.* Binding in the harness gives inline members and agent-backed agents one code path. If the resolver built them, inline members would need a second one.
- **Runtimes are server-side** (CE5). They're registered in `native_runtimes` under each `entrypoint`, because they need the egress-pinned `SafeHttpClient` and `Settings`, which `packages/ai` doesn't own.
- **`ToolSpec.untrusted_source`** (SDK contracts 2.12.0, additive) marks tools whose output is outside content. The stricter approval rule (CE5) keys on it, so MCP tools can opt in later without any change specific to built-ins.

## Why not catalog rows

- **Upkeep.** A row per workspace means seeding on workspace creation, backfilling every existing workspace, and repairing rows that someone deletes or edits. The `knowledge_search` decision rejected that for the same reasons.
- **Wrong lifecycle.** Catalog rows carry review status, MCP sync and per-row side-effect flags that admins can change. A built-in's flags are part of the product, not workspace data. An admin must not be able to mark `http_request` as not side-effecting.
- **Versioning.** Built-ins change when Tamtree is released, not when a workspace edits them. Code is the right home for them.

## Consequences

- An unknown id is a 422 at the Agents API (`BuiltinToolEntry` validation). A stored id later removed from the registry is dropped on read and at graph build, never a crash.
- If a catalog tool already uses a built-in's id, the catalog tool wins and the built-in is skipped, so the same tool id is never bound twice.
- Built-ins don't travel in agent packages yet. `AgentSpec` (kernel `resources.py`) has no `builtin_tools`, so an exported agent loses them. Unlike MCP tools, they aren't tied to an environment, so a later additive `AgentSpec.builtin_tools` field is safe.
- `web_search` also needs a workspace provider credential (CE6, D1: Tavily). Without one, it shows as disabled at authoring time instead of failing at run time.

## Addendum: `code_run` (CE15, 2026-11-01)

`code_run` is a built-in like the others (`{id, allow_autonomous, approval}`), with two exceptions the rest of this record doesn't cover:

- **It has no native runtime.** Its `entrypoint` (`builtin.code_run`) is never registered in `native_runtimes`. The harness binds an interrupt tool instead (`tamtree_ai/code_run.py`). The segment parks, `CrewWorkflow` runs `CrewActivities.run_code_tool` on `tq-default` (engine-workers), and the segment resumes with the result. The code never runs in the ai-worker, which holds the provider keys.
- **Its entry carries an approval mode** (`always` · `after_untrusted_content` · `never`, D7) instead of the plain `allow_autonomous` opt-out. `never` maps onto `allow_autonomous`, `after_untrusted_content` is CE5's taint gate, and `always` adds its own gate.

**Python can't be made safe by inspection.** The static pre-check (`tamtree_exec.code_run_policy`) and the launcher's restricted builtins exist to make refusals readable and to shrink what the boundary has to stop. They are not the boundary. What contains an escape is the SEC-D1 process confinement and the platform-fixed limits: no network, no secrets, no packages, 30 s, 256 MB. That's why hosted multi-tenant refuses `code_run` until the per-workspace App Runtime exists (SEC-D3), and why a worker without a network namespace refuses it outside dev.


## Citations

- Registry: `packages/ai/tamtree_ai/builtin_tools.py:57 @ 4b1ad849` (`BUILTIN_TOOLS`); binding: `packages/ai/tamtree_ai/builtin_tools.py:198 @ 4b1ad849` (`with_builtin_tools`).
- Stored entry: `packages/kernel/tamtree_kernel/builtin_tools.py:36 @ 4b1ad849` (`BuiltinToolEntry`); migration `packages/server/tamtree_server/migrations/versions/1792900000_agent_builtin_tools.py @ 4b1ad849`.
- The precedent: `packages/server/tamtree_server/agentresolver.py:195 @ 4b1ad849` (`_knowledge_tool_spec`).
- Runtimes: `packages/server/tamtree_server/builtin_tools.py:124 @ 4b1ad849` (`WebFetchRuntime` and siblings), registered in `packages/server/tamtree_server/tool_runtime_wiring.py:225 @ 4b1ad849` (`native_runtimes`).
- Contract flag: `packages/plugin-sdk/tamtree_plugin_sdk/tools.py:59 @ 4b1ad849` (`ToolSpec.untrusted_source`), contracts 2.12.0 (`packages/plugin-sdk/tamtree_plugin_sdk/_version.py:738 @ 4b1ad849`).
- Packaging gap: `packages/kernel/tamtree_kernel/resources.py:96 @ 4b1ad849` (`AgentSpec`).
- `code_run`: `packages/engine/tamtree_engine/activities/crew.py:401 @ 4b1ad849` (`CrewActivities.run_code_tool`); `packages/exec/tamtree_exec/code_run_policy.py @ 4b1ad849`.
