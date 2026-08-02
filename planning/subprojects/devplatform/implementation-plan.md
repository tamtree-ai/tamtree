# Developer Platform — Implementation Plan (executor: Claude Opus)

**Date:** 2026-07-20 · **Executes in:** product repo `~/sites/tamtree`, feature branch `feat/devplatform-w1`
**Scope:** DP-A (foundations) + DP-B (authoring SDK) + DP-C (developer loop) + the R10 schema
freeze, capped by a worked **example package** that proves the whole framework end-to-end.
**Out of scope (later waves):** the registry service (DP-D), Cloud custom-code runtime (DP-E),
per-tenant deployments (DP-F).

---

## 0. Executor preamble (read before any task)

**Read first, in order:** the gap analysis at
`~/sites/multiagent/changes/2026-07-20-developer-platform/gap-analysis.md` (especially §6 DP-B
guardrails, §7 local dev model, and the `requires` v2 block in DP-D), then in the product repo:
`UNIFIED-ARCHITECTURE.md` §17.8–§17.10, §18.2, §20; `packages/sdk/tamtree_sdk/flowdef.py`,
`plugin_manifest.py`, `resources.py`; `packages/plugin-sdk/`; `packages/server/tamtree_server/cli.py`.

**Setup step (before A1):** copy this plan and `gap-analysis.md` into the product repo as
`docs/subprojects/devplatform/` on branch `feat/devplatform-w1` (the D8 pattern — the product
repo carries its own copy of what it implements) and commit. The status tracker you maintain is
the copy in the **planning repo** (this folder).

**Baseline — what already exists (extend, never recreate):** the CLI
(`packages/server/tamtree_server/cli.py`, argparse) already implements `api`, `webhook`, `db
upgrade`, `worker`, `run`, `seed`, `keys`, `template package|install`, `login` (stores instance
URL + API key), `pull`, `push`, `diff`, `plugin test`. The Makefile provides `bootstrap`,
`infra`, `dev`, `worker`, `gates` (= lint + test), `kernel-smoke`, `journey`. All new CLI verbs
join this parser; all new checks join these targets. **Sequencing dependency:** if the P10
kernel-smoke work is still open when you start, land/verify `make kernel-smoke` green first —
this plan's rule 1 depends on it as the baseline.

**Hard rules (violating any of these fails the wave, regardless of green tests):**

1. **No kernel edits for features.** `tamtree-kernel-smoke` must stay green; adding authoring/
   CLI features never edits `packages/engine` or `packages/ai` (§20.2). New code lives in
   `packages/sdk` (models/authoring), `packages/server` (API), CLI entry points, and new
   packages (`tamtree-testkit`).
2. **DP-B guardrails verbatim** (gap-analysis §6): compile is local-only; no runtime
   compilation; one canonical artifact (no DSL-only features — schema grows first, via §20.3);
   deterministic compilation; `managed_by: code` one-way discipline; target-pinned compile.
3. **Append-only contracts.** Every model change in `packages/sdk` adds optional fields with
   defaults; nothing is renamed or removed; every changed Protocol updates its contract-test
   base in the same commit (§20.3).
4. **Secrets never in artifacts.** No task may cause a key, token, or URL-with-credentials to
   appear in YAML, manifests, or the example package. The secret scan must pass on everything
   the plan produces.
5. **Import-linter + license audit stay green** after every task. New deps must satisfy §18.3.
6. **One commit per task**, message prefixed `devplatform:`. No AI-attribution trailers.
7. **Checkpoint protocol** (planning-repo CLAUDE.md): batch = 2–3 tasks; stop and ask
   Proceed / Stop-&-hand-over between batches; track status in the table at the bottom of this
   file (this folder is the subproject tracker — do NOT touch the shared ROADMAP.md).

**Gates to run after every task:** `make gates` (lint + test) · `make kernel-smoke` (whenever
`packages/sdk` or `packages/engine` is touched) · targeted `uv run pytest` on the touched
package for the inner loop. Import-linter and license audit run inside `make gates`/CI — if
they don't yet, wiring them in is part of the first task that would violate them.

---

## Wave 1 — DP-A foundations (schema freeze + scaffolds)

### A1 — Manifest lifecycle fields
- **Build:** add optional `license: str | None` and `publisher: str | None` (+ `homepage`,
  `repository`) to the plugin manifest model (`plugin_manifest.py`) and the template manifest
  model. Surface them in manifest validation errors when malformed (SPDX-id check for
  `license`, warn-only).
- **Accept:** existing manifests without the fields still validate (append-only test); a
  manifest with `license: "Apache-2.0", publisher: "acme"` round-trips; contract-test bases
  updated in the same commit.

### A2 — `requires` v2: external dependency slots
- **Build:** extend the template-manifest `requires` model with `mcp` (slot, description,
  tools list) and `knowledge` (slot, description, optional embedder slot-ref) exactly as
  specified in gap-analysis DP-D. Extend the single validation function: slot names unique
  across families; `knowledge.embedder` must reference a declared model slot; resources may
  reference external deps **only by slot name** (lint: no raw URLs in MCP/KB fields of
  packaged resources).
- **Accept:** the worked YAML block from gap-analysis parses to a typed model and re-serializes
  identically; a package resource containing a raw MCP URL fails validation with a
  plain-language error naming the slot mechanism.

### A3 — `tamtree new tool --mcp` scaffold
- **Build:** CLI subcommand rendering an MCP-server project (pyproject, `server.py`,
  `tools.py` with one typed sample tool, pytest skeleton, `.vscode/launch.json` running the
  server under debugpy).
- **Accept:** scaffolded project's own tests pass in a fresh venv (`uv run pytest` inside it);
  the sample server starts and lists its tool over stdio (asserted by a subprocess test).

### A4 — Generated client SDKs
- **Build:** CI job + `make clients`: generate `tamtree-client` (Python, via
  `openapi-python-client`, MIT) and `@tamtree/client` (TS, via `openapi-typescript`, MIT) from
  the FastAPI OpenAPI schema into `clients/`; both generators satisfy §18.3 — do not
  substitute others without checking the license allowlist. Smoke test = kickoff a seeded
  flow and read its run status against a dev-loop instance.
- **Accept:** `make clients && git diff --exit-code clients/` in CI (generation is
  deterministic and committed); smoke test green in the e2e job.

### A5 — Cloud extensibility matrix (R1, docs)
- **Build:** `docs/cloud-extensibility.md` in the product repo: the per-rung self-host vs Cloud
  matrix + the invariant *"tenant-authored code never executes in-process in a shared
  service"*; cross-link from SEC-G1 section of the repo's architecture copy.
- **Accept:** doc exists, matrix covers all six ladder rungs, invariant quoted verbatim.

**Wave-1 end goal (verify before Wave 2):** `packages/sdk` contract tests green including new
fields; a developer can scaffold and debug an MCP tool with F5; the schema every later wave
depends on is frozen.

---

## Wave 2 — DP-B authoring SDK (`tamtree_sdk.authoring`)

### B1 — Core builders + compiler
- **Build:** `tamtree_sdk/authoring/`: `Pipeline()`, `Crew()`, `Agent()`, `node(...)`,
  `>>`-style connection helpers; `.compile() -> FlowDefinition` computing node ids (stable:
  slugified var/name, collision-suffixed), `nodes_in_order` (topological), connections.
  Compile output validates via the **existing single validation function** — the compiler
  calls it, never reimplements it.
- **Accept:** golden tests — a builder script reproduces the §17.10 worked example
  (`github-issues-to-slack`) byte-identical after YAML serialization; compile of the same
  source twice ⇒ identical bytes (determinism test); an invalid graph (cycle, unknown port)
  fails with the validator's error, not a compiler-specific one.

### B2 — Node factories from manifests
- **Build:** `authoring.nodes` factory: for every registered `NodeManifest`, expose a typed
  constructor (params → keyword args with types from the manifest; unknown param = TypeError
  at author time). Generation happens at import time from the local registry — no codegen
  files committed.
- **Accept:** `nodes.slack(channel=..., text=...)` compiles to the correct `NodeInstance`;
  passing an undeclared param raises before compile; works for every node in `packages/nodes`
  (parametrized test over the registry).

### B3 — Python project scaffold + determinism gate
- **Build:** `tamtree new crew --python` → project layout per gap-analysis (src/, `tamtree.yaml`,
  `dist/`, testkit test skeleton); `tamtree compile` writes `dist/`; `tamtree push` pushes
  `dist/` only.
- **Accept:** scaffold compiles out of the box; `tamtree compile && git diff --exit-code dist/`
  passes on the untouched scaffold (the CI recipe from guardrail 4).

### B4 — `managed_by: code`
- **Build:** push from a code project stamps resource metadata `managed_by: code`; studio flow
  editor shows a warning banner + explicit-override confirm before saving hand-edits to such a
  flow; `tamtree pull` emits YAML unchanged (never Python).
- **Accept:** API test — push stamps the field; Playwright test — banner appears and save
  requires confirm; pull of a code-managed flow yields valid §17.10 YAML.

### B5 — Target-pinned compilation
- **Build:** compiled `NodeInstance`s carry `type_version` from the manifests compiled
  against (already in schema); `tamtree validate --against <context>` (stub context handling
  until C1 lands: accepts a URL) checks every pin + `apiVersion` against the target's
  registry/API and reports per-node diagnostics.
- **Accept:** compiling against a local registry with node v2, validating against a target
  exposing only v1 ⇒ named, per-node error; matching target ⇒ clean pass.

### B6 — JSON Schemas for YAML kinds
- **Build:** `make schemas` exports JSON Schema for every §17.10 `kind` to `schemas/`;
  committed, determinism-gated like clients.
- **Accept:** `examples/` YAML validates against the schemas in CI; a deliberately broken
  fixture fails.

**Wave-2 end goal:** the CrewAI parity journey — `tamtree new crew --python` → edit → compile →
run locally → push — works end-to-end with IDE type-checking, and every DP-B guardrail has a
test proving it (local-only compile is structural: grep-test that server/engine never import
`tamtree_sdk.authoring`; add it to import-linter rules).

---

## Wave 3 — DP-C developer loop

### C1 — CLI contexts
- **Build:** `~/.tamtree/config.yaml` with named contexts (url, api key ref, workspace).
  **Extend the existing `tamtree login`** (URL + API key paste — no device flow; do not build
  server-side auth) with `--context <name>`; add `tamtree use <name>` and a global
  `--context` flag on `push/pull/diff/run/validate/eval/template`. Local is just a context;
  keys stored via OS keyring when available (`keyring`, MIT), else file chmod 0600.
- **Accept:** two contexts (local + a second local workspace posing as "cloud") switchable in
  tests; no key material ever printed or written to the project dir.

### C2 — `tamtree dev`
- **Build:** watch a Git-sync-layout directory (and `dist/` of code projects): on change →
  validate → push draft to the context workspace; debounced; failures print the validator's
  plain-language errors and keep watching.
- **Accept:** e2e — edit a flow YAML, see the draft updated in the workspace via API within 2s;
  an invalid edit reports the error and does not push.

### C3 — `tamtree eval run`
- **Build:** run a WS4 eval suite headless against a context; `--json` machine-readable
  output (per-case scores, gate verdict); nonzero exit on gate failure (the CI primitive).
- **Accept:** FakeModel-scripted suite passes/fails deterministically in CI; JSON schema of the
  output documented + asserted.

### C4 — `tamtree replay` + `run --watch`
- **Build:** `replay <run> --from <step>` over WS1 partial execution API; `run --watch`
  streams §17.4 SSE events rendered as think/act/observe lines with per-step token/cost.
- **Accept:** e2e — a failed seeded run replays from the failing node and completes; `--watch`
  output snapshot-tested against a FakeModel run.

### C5 — `tamtree chat`
- **Build:** terminal conversational harness for an agent/crew draft in a context workspace
  (SSE in, messages out; HiL approval prompts inline).
- **Accept:** scripted FakeModel conversation e2e including one approve/reject round-trip.

### C6 — `tamtree-testkit` package
- **Build:** new package `packages/testkit`: pytest fixtures — `tamtree_instance` (dev-loop
  or Compose-backed), `fake_model` (scripted turns incl. tool calls), `run_flow(path|compiled)`
  returning a typed result (outputs, events, cost) for assertions. Reuses `tamtree seed --dev`
  fixtures — one fixture path, not two.
- **Accept:** the B3 scaffold's skeleton test passes using only public testkit API; testkit
  itself ships contract-style docs-tested examples.

### C7 — Debug ergonomics + CI recipe
- **Build:** `--debug` flag on worker entry points (debugpy listen; **dev-only — prod boot
  refuses**, same pattern as `TAMTREE_DEV_PLUGINS_DIR`); `TAMTREE_ENV=dev` stretches activity
  start-to-close timeouts and pins retries to 1; reference GitHub Action
  (`examples/ci/tamtree-ci.yml`): compile → determinism gate → validate --against → push →
  eval gate.
- **Accept:** breakpoint-paused node activity does not get retried out from under the debugger
  in dev mode (integration test with an artificially slow node); prod-mode boot with `--debug`
  refuses with a clear error; the Action runs green in this repo's CI against the dev loop.

**Wave-3 end goal:** clone → gated publish entirely headless: a CI job proves
`new --python → compile → test (testkit) → eval run → push --context` with zero studio
interaction.

---

## Wave 4 — the example package (the definition of done)

The framework is done when this package exists, works, and is exercised by CI forever after.

### E1 — Build `examples/packages/support-triage-suite/`

```
support-triage-suite/
├── suite.yaml                          # informative index only (see note below)
├── plugin/                             # programmatic custom node (Path B)
│   ├── pyproject.toml                  # entry point: tamtree.nodes → sentiment
│   ├── tamtree-plugin.toml             # kinds=["node"], permissions=[], license, publisher
│   └── src/tamtree_nodes_sentiment/    # pure-Python heuristic sentiment node — no
│       ├── manifest.py                 #   network, no deps (runs everywhere, incl. CI)
│       └── node.py
├── mcp-tool/                           # external tool (Path A)
│   └── src/orders_mcp/server.py        # lookup_order(order_id) → fixture data
├── workflow/                           # DP-B code-first project
│   ├── tamtree.yaml
│   ├── src/support_triage/
│   │   ├── crew.py                     # triage Crew: lead agent, knowledge slot
│   │   │                               #   "product-docs", MCP slot "orders",
│   │   │                               #   delegate member "escalations"
│   │   ├── pipeline.py                 # intake Pipeline using nodes.sentiment(...)
│   │   └── skills/triage-policy.md
│   ├── dist/                           # compiled YAML (determinism-gated)
│   └── tests/test_suite.py             # testkit + FakeModel scripts
└── template/
    ├── template.yaml                   # requires: models(chat+tools primary,
    │                                   #   embeddings embedder), plugins(sentiment),
    │                                   #   mcp(orders: tools=[lookup_order]),
    │                                   #   knowledge(product-docs) — NO credentials
    └── (resources = symlink/copy of workflow/dist + skills)
```

Design constraints: **zero external credentials** (FakeModel + fixture MCP ⇒ runs in CI);
exercises every Wave-1–3 deliverable; secret scan clean.

*`suite.yaml` note:* the suite format is **not** a platform contract in this wave (the registry
that would consume it is DP-D). Write it as a plain informative index —
`{name, version, parts: {plugin: plugin/, mcp: mcp-tool/, workflow: workflow/, template:
template/}}` — read by `journey.sh` only. Do not add server or SDK code for it.

### E2 — The journey script (CI, release-blocking)
`examples/packages/support-triage-suite/journey.sh` — headless, against the dev loop:
1. boot + `tamtree seed --dev`; create context `local`.
2. install plugin (editable) → node appears in registry (API assert).
3. start orders MCP server; register in workspace; bind check sees `lookup_order`.
4. `tamtree compile` in workflow/ → determinism gate.
5. `validate --against local` → clean (then: uninstall plugin, validate again → **must fail**
   with the per-slot plugin error; reinstall).
6. push; `managed_by: code` stamped (API assert).
7. testkit tests green (crew delegates, calls MCP tool, searches the KB; pipeline runs the
   sentiment node); `eval run` suite passes its gate.
8. `tamtree template package` → secret scan clean → install into a **second** workspace,
   binding all four slot families → test-run succeeds there.
9. exit 0 only if every step asserted.

- **Accept:** journey green in CI; deliberately breaking any single guardrail (mutate one) is
  caught by at least one step — spot-check three (raw URL in a resource → step 5; secret in
  template → step 8; hand-edit dist/ → step 4).

### E3 — Walkthrough doc
`docs/building-a-package.md`: the suite as a narrative tutorial (the plugin-developer journey
from gap-analysis §7), linking every step to the CLI command the reader runs.

**Overall definition of done (all must hold):**
- [ ] Journey script green in CI and wired as release-blocking.
- [ ] Kernel smoke, import-linter (incl. the new no-`authoring`-in-server rule), license
      audit, secret scan: all green.
- [ ] Every DP-B guardrail has a named test.
- [ ] CrewAI-parity journey reproducible by a human following only `docs/building-a-package.md`.
- [ ] All SDK changes append-only (contract tests from the previous release still pass).
- [ ] Status table below fully updated; planning-repo ROADMAP.md untouched (fold on merge).

---

## Status tracker (executor maintains; the subproject's only tracker)

| Task | Status | Commit | Notes |
|---|---|---|---|
| A1–A5 | pending | | |
| B1–B6 | pending | | |
| C1–C7 | pending | | |
| E1–E3 | pending | | |
