# `tamtree-kernel`

The kernel package of Tamtree, an agent-first workflow
orchestrator. In the monorepo it is `packages/kernel`; installed, it is `tamtree_kernel`.

The microkernel's contracts. Every normative Protocol, data model, manifest
schema, and the plugin registry itself live here — everything else in the
monorepo (`engine`, `ai`, `server`, `nodes`, the built-in extension packs, and
every third-party plugin) compiles against this package, and this package
compiles against nothing else in the workspace. That asymmetry *is* the
microkernel claim (D10) — `docs/architecture.md` §20.

Not to be confused with `https://docs.tamtree.io/developer-guide/connect/client-sdks/`, which documents the
generated REST clients in `clients/` (`tamtree-client` / `@tamtree/client`).
Those have no dependency on this package or on any `tamtree-*` package; they
talk to the HTTP API from outside the process. This package is for code that
runs *inside* Tamtree.

## What's here

- `registry.py` — `PluginRegistry`, the sole entry-point discovery/boot
  mechanism. Per its own docstring, "the only code that imports plugin
  modules."
- `context.py` — `ExecutionContext`, the `Node` Protocol, `NodeConfigurationError`.
- `extensions.py` — the extension Protocols: `GuardrailDetector`, `EvalJudge`,
  `KnowledgeSource`, `SkillSource`, `MemoryStore`, `CredentialProvider`,
  `TelemetryExporter`, `IdempotencyStore`.
- `hooks.py` — the `ee/` seam: `AuthProvider`, `WorkspaceResolver`,
  `EntitlementGate`, `AuditSink`.
- `flowdef.py` — `FlowDefinition`, `NodeInstance`, `Connection`: the §17.10
  canonical flow shape every compiler (visual editor, `tamtree_authoring`)
  produces and `tamtree_engine.graph.validate_flow` checks.
- `manifest.py` / `plugin_manifest.py` / `extension_manifest.py` —
  `NodeManifest`, `PluginManifest`, the `tamtree-plugin.toml` schema.
- `groups.py` — `ENTRY_POINT_GROUPS`, the 15 `GROUP_*` constants every
  extension family registers under.
- `host.py` — `HostServices`, exposed to plugins as `registry.host`: the
  credentials/http/object-store/ledger seam. Platform access through here or
  the Protocols above is the only sanctioned path — see `plugins/README.md`
  rule 4.
- `vectorstore.py`, `tools.py`, `reranker.py`, `embeddings.py` — the remaining
  extension contracts.
- `testing/` — contract-test bases (`contracts.py`, `fakes.py`,
  `node_test_kit.py`) that every implementation is checked against.
- `defaults.py` — the core default `AuthProvider`/`WorkspaceResolver`,
  registered through the kernel's own `tamtree.plugins` entry point.

## Contracts

This package **is** the implementation behind
`https://docs.tamtree.io/developer-guide/package/extension-contracts/`
— every Protocol and signature on that page lives here, and
`packages/server/tests/test_docs_interface_reference.py` fails CI if the two
drift.

Protocols are **structural** (no base class): `PluginRegistry` boot checks
`isinstance`, which verifies presence, not signature shape. A
wrong-signature implementation passes boot and fails at first use — which is
why the `testing/` contract-test bases exist and why `tamtree plugin test`
runs them. One exception: `tamtree.tools` is the one live extension family
with no boot-time check at all.

## Depends on / depended on by

Depends on nothing in-repo — this is the leaf of the dependency graph
(import-linter Rule 5), only third-party libraries (`pydantic`, `httpx`,
`fastapi`). Depended on by every other package: `plugin-sdk`, `authoring`,
`guardrails`, `evals`, `testkit`, `engine`, `ai`, `nodes`, `server`.

## Start here

`registry.py`, then `extensions.py` for the Protocol shapes a plugin
implements. If you're writing a plugin rather than working on the kernel,
start at `packages/plugin-sdk` instead — it is the
facade meant for `pip install`.
