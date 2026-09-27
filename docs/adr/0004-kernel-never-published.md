# ADR 0004 — The kernel is never published; only contracts ship

**Status** Accepted · **Decided** 2026-09-27 · **Accepted** 2026-09-27 (merged to `main` as `99188ec7`)

*Architecture decision D17. Planned in the `2026-09-27-sdk-separation` planning subproject.
Code citations are pinned to `b9499e0d`, the tree this decision was measured against, when the
kernel was still `packages/sdk/tamtree_sdk`.*

---

## Context

`tamtree_sdk` was the kernel: about 9,900 lines across 45 modules, holding the registry, the
application hooks (auth, entitlement, audit, workspace resolution), pricing, `git_auth`, the
`ToolRuntime` seam, the guardrail runner and the SEC-D1 sandbox. Two consumers needed a small
part of it:

- **Plugin authors.** `tamtree-plugin-sdk` was a re-export facade that *depended on*
  `tamtree-sdk`, so installing the plugin contract installed the whole kernel. It also handed
  plugins kernel names: the `PluginRegistry` itself, passed to every `tamtree.plugins`
  callable (`packages/sdk/tamtree_sdk/registry.py:317 @ b9499e0d`), `IdempotencyStore`, and the
  application hooks.
- **The App Runtime agent** (D16) used four execution modules, about 1,500 lines, but depended
  on all of `tamtree-sdk`, pinned from TestPyPI.

The external-runtime work was about to publish `tamtree-sdk` to PyPI. A published name and
version can never be reused or taken back, so the boundary had to be drawn before anything was
published, or it could never be fully withdrawn.

## Decision

> **Kernel code is never published — not for plugins, not for the runtime service. It stays
> with the main application code. Only the minimum service contracts are exposed, as SDKs.**
> (product direction, 2026-09-27)

Three packages are published, and each is a leaf that depends on no other Tamtree package:

| Package | Holds | Why it is published |
|---|---|---|
| `tamtree-plugin-sdk` | the plugin contract: the data plugins receive, the Protocols they implement (including `ToolRuntime` for `tamtree.tools` and `CuratedBackend` for `tamtree.curated_backends`), the manifest vocabulary, `SafeHttpClient` and `HostServices`, `PluginRegistrar`, `CONTRACTS_VERSION`, and the family test kit | third parties implement it |
| `tamtree-exec` | `run_code` and the SEC-D1 sandbox, standard library only | the server and the App Runtime agent both run tenant code, and SEC-D1 must have exactly one implementation |
| `tamtree-runtime-proto` | the App Runtime gRPC contract | unchanged (D16) |

Everything else is the **kernel**, `tamtree_kernel` (renamed from `tamtree_sdk`). It depends
on the leaves and exists on no package index. Which module went where is recorded in
`scripts/sdk_split.toml`, which the import codemod reads.

Decided alongside:

- `tamtree-exec` lives in this repo, `packages/exec`, rather than in the runtime repo.
- `CONTRACTS_VERSION` moves to the plugin SDK and becomes **2.0.0**. Kernel-only changes stop
  bumping it.
- The application hooks (`AuthProvider`, `WorkspaceResolver`, `EntitlementGate`, `AuditSink`)
  are application-only. `tamtree.plugins` callables receive a narrow `PluginRegistrar` (`host`,
  and `register` bound to the plugin's manifest), not the registry, so `register_hook` is
  unreachable from third-party code. The application's own callables reach the full registry
  through `tamtree_kernel.registry.unwrap_registrar`, which a plugin cannot import.
- `ExecutionContext.emit_event` leaves the plugin contract for a kernel `RunContext`, which
  keeps the run-event and run-error vocabularies private.
- Schema *validation* (the dialect a manifest may declare) is public; inference, merging and
  drift detection are kernel.
- Where the public packages are finally published (public PyPI or a private index) is held:
  both are on TestPyPI only until the Tamtree name clears its pre-release legal review (D11).

## Consequences

- **Plugin contract 2.0.0 is incompatible.** It drops `PluginRegistry`, `IdempotencyStore`, the
  hooks and `emit_event`, and turns `register(registry)` into `register(registrar)`. This was
  the only free moment for that bump, since nothing had been published. Every in-repo
  `sdk = "^1.0"` pin moved to `"^2.0"`, and `docs/package/migrating-to-2.0.md` is the checklist
  for out-of-tree plugins. The codemod (`scripts/codemod_sdk_split.py`) runs on an out-of-tree
  checkout too.
- **Plugins can no longer register hooks.** `tamtree.plugins` had been described as the carrier
  for `ee/` hooks (`packages/sdk/tamtree_sdk/groups.py:33 @ b9499e0d`), and "send audit events
  to your SIEM" was advertised as a plugin use case. Both are withdrawn: a SIEM audit sink is
  application code. Reopening that needs a new ADR and a new major version.
- **The agent image is built from two small leaves** (`tamtree-exec` and
  `tamtree-runtime-proto`), and the runtime repo can no longer import a kernel class.
  Driver-over-the-wire conformance runs on this side only, and fails rather than skips without
  an image.
- **It is enforced mechanically:** import-linter Rules 5 (the plugin SDK imports no Tamtree
  package), 8 (plugins import only the plugin SDK) and 9 (`tamtree_exec` imports none), a
  source scan for `examples/`, the publish gate's wheel-contents check, the kernel's
  `Private :: Do Not Upload` classifier, and `make public-wheels-check`, which installs only the
  public wheels into a fresh virtualenv and runs an example plugin's contract tests against
  them.
- **Three module-root string comparisons had to move with the code, or fail silently:** egress
  error classification (`packages/sdk/tamtree_sdk/errors.py:381 @ b9499e0d`), the Temporal
  sandbox passthrough (`packages/engine/tamtree_engine/temporal.py:72 @ b9499e0d`) and the
  registry's defaults-first ordering (`packages/sdk/tamtree_sdk/registry.py:283 @ b9499e0d`).
  All three now name their target by import, not by string, and each has a guard test.
- **Cost:** a rerunnable import codemod over about 470 files, and one rename phase, kept apart
  so the semantic diff and the rename were reviewed separately.

## Alternatives considered

- **Publish `tamtree-sdk` as planned.** The status quo. It would have shipped the registry,
  hooks, pricing and `git_auth` to every plugin author and into the agent image, permanently.
  Rejected by the principle.
- **Keep the facade and hide kernel names from its `__all__`.** The wheel would still contain
  the kernel, and anything in a wheel is importable. It changes nothing that matters.
- **A conformance kit instead of a shared executor.** Each side owns its executor and a
  published suite enforces parity. Literal to the principle, but it lets the security boundary
  drift wherever the suite has no coverage.
- **Image-only execution.** Delete `SubprocessToolRuntime` and run every Code node through the
  agent. That makes the agent container a requirement for every deployment, local development
  and test run.
- **Keep the event vocabulary public.** It would publish the run-event and run-error modules,
  including composer events and database error classification, to serve a method no plugin
  calls.
