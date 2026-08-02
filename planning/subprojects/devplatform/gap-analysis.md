# Developer Platform — Gap Analysis & Improvement Proposals

**Date:** 2026-07-20 · **Status:** research/evaluation (no phases planned yet)
**Question answered:** Tamtree needs a strong developer-friendly surface in addition to its
low-code capabilities — comparable to the framework CrewAI provides via its CLI. Tamtree Cloud
is ultimately a SaaS platform, so custom plugins and workflows must adhere to that principle.
What are the gaps, and what should change?

**North star (stated by Prasad, 2026-07-20):** the developer framework is not an end in itself —
it is the **supply side of a future marketplace**. The end goal is that developers publish common
workflows and plugins as packages to a marketplace, and users install them into their workspace
easily. Every framework investment below is therefore evaluated by one test: *does it increase
the supply of publishable packages, or make installing them into a workspace safer and easier?*

---

## 1. How the comparators do it

### CrewAI (framework + AMP cloud)

- **Code IS the artifact.** `crewai create crew` scaffolds a full Python project (`pyproject.toml`,
  `@CrewBase`/`@agent`/`@task` decorators + YAML config for agents/tasks; newer versions default to
  a JSON-first `crew.jsonc` scaffold). The developer's repo is the workflow.
- **Rich CLI loop:** `crewai run` (local execution), `crewai test` (multi-iteration eval with a
  judge LLM), `crewai train` (iterative improvement), `crewai replay <task_id>` (re-run from a
  step), `crewai chat` (interactive session), `crewai reset-memories`, `crewai login` (OAuth2
  device flow), `crewai deploy create|push|status|logs|list|remove`.
- **SaaS custom code via per-tenant builds:** CrewAI AMP connects to the customer's **GitHub
  repo**, builds a container image from it (~10–15 min first deploy), and exposes the crew as an
  authenticated HTTPS API. Tenant code never runs inside a shared service — each deployment is
  its own isolated build. A no-code Crew Studio sits on top for the low-code path.
- **Tool Repository:** a package manager for tools — **private to the org by default**,
  `--public` opt-in; `crewai tool create|publish|install`.

### LangGraph Platform

- `langgraph.json` manifest + `langgraph dev` (local dev server with studio UI) +
  `langgraph deploy` (CLI builds the Docker image, provisions Postgres/Redis, single-step deploy —
  CI/CD-friendly), or GitHub-repo import through the LangSmith UI with env-var configuration.
  Same model as CrewAI: **bring your repo, get an isolated deployment + API**.

### Dify (closest low-code comp with a solved SaaS plugin story)

- Plugins run **out-of-process**: locally as a daemon-managed subprocess (stdio pipes); on the
  SaaS as **serverless functions (AWS Lambda)** — one isolation boundary per plugin, elastic,
  no tenant code in shared services.
- **Marketplace** with mandatory code review, isolation, and explicit permission/data-handling
  declarations; community plugins distributed via GitHub.

### n8n Cloud (the §21 behavioral benchmark)

- Community nodes are npm packages, **self-host only** by default. n8n Cloud offers only
  **verified community nodes**: manually vetted, MIT-licensed, **zero runtime dependencies**,
  and (from May 2026) must be published via GitHub Actions with a **provenance statement**.
  I.e. n8n's SaaS answer is *curation into the shared image*, not tenant isolation.

**Pattern across all four:** nobody runs arbitrary tenant Python/JS inside shared multi-tenant
services. The three viable SaaS custom-code strategies are (a) **per-tenant builds/deployments**
(CrewAI, LangGraph), (b) **out-of-process/serverless plugin runtime** (Dify), (c) **curated
verified registry baked into the shared image** (n8n). A strong platform eventually offers more
than one.

---

## 2. What Tamtree already has (and where it's ahead)

The §3 deep-customization ladder: visual editor → `{{ }}` expressions → code nodes → Python SDK
(custom nodes/tools) → Git sync + CLI → REST API. Against the comparators, the **plugin
framework tier is genuinely strong** — arguably ahead of CrewAI:

| Capability | Tamtree (spec) | Note |
|---|---|---|
| Plugin SDK | `tamtree-plugin-sdk` (§20.5) — Protocols + manifest schema + **contract-test bases**, no monorepo checkout | CrewAI has no conformance suite for tools |
| Manifest & capability declarations | `tamtree-plugin.toml` — kinds, semver contract pin, permissions, egress allowlist (§17.8) | Dify-grade rigor; n8n has nothing comparable |
| Conformance gate | `tamtree plugin test` green/red against SDK contract tests | unique among comparators |
| Registry discipline | one `PluginRegistry`, fail-fast semver mismatch, first-party code uses the same path (§17.8) | microkernel enforced in CI (§20) |
| Config-as-code | Git-sync YAML, K8s-style envelope, round-trip identity guaranteed (§17.10) | CrewAI's YAML is config *inside* a code project; Tamtree's is the full artifact |
| Templates | secret-scanned, draft-install, slot-mapped packages (§17.9) | formats frozen v1.0 |
| Local dev | product loop + builder loop (D15), plugin live-dev via `TAMTREE_DEV_PLUGINS_DIR` | release-tested |
| CLI | `new` / `validate` / `run` / `login pull push diff` / `plugin test` / `template install|package` (§18.2) | see G4 for what's missing |

The gaps are therefore **not** in the plugin framework. They are in (a) code-first *workflow/agent
authoring*, (b) the *SaaS execution path for tenant code*, and (c) the *developer loop around a
running workspace*.

---

## 3. Gaps

### G1 — No code-first authoring framework (HIGH; the CrewAI headline gap)
D13 locks v1 to UI-first; the Python DSL is post-v1 (§16, "revisit alongside Composer").
A developer can `tamtree new flow` (scaffold YAML) and hand-edit `spec:` blocks, but hand-writing
`nodes_in_order`, connection lists, and `{{ }}` strings in YAML is assembly language compared to
`@CrewBase` classes: no composition, no type-checked params, no IDE completion, no loops/factories.
CrewAI's entire developer pull comes from this tier. **Key design constraint if pulled forward:**
the DSL must be a *builder that emits canonical §17.10 YAML* (never a parallel format or a
runtime) — same round-trip suite, same validation function, same promotion gate. That keeps D13's
rationale (one canonical artifact) while closing the authoring gap.

### G2 — Tenant custom code cannot run on Tamtree Cloud at all (CRITICAL for SaaS)
SEC-G1 is honest: in-process Python plugins can't be sandboxed, so plugins load only from
packages installed in the image at boot, no runtime install/upload. Correct for self-host — but
on the shared-image SaaS it means **the top rungs of the customization ladder (custom
nodes/tools, all nine entry-point families) are self-host-only, forever, by construction**.
No comparator strategy (per-tenant build / out-of-process runtime / verified registry) is specced
anywhere, and §16 only mentions a "hosted marketplace" as an additive service. The architecture
*already owns the right seam* — `ToolRuntime` (§17.6) with subprocess → per-tool-pod (+gVisor)
graduation — but nothing connects tenant-authored code to it.

### G3 — No "deploy my code as an API" path (HIGH)
CrewAI AMP / LangGraph Platform's flagship flow: push repo → connect → env vars → build →
authenticated API endpoint. Tamtree can expose *flows built from registered nodes* via `/v1` and
as MCP tools, but there is no bring-your-own-agent-code deployment target. (Partially the same
fix as G2 tier D below; listed separately because it's a *product* offering, not just a runtime.)

### G4 — CLI developer-loop parity (MEDIUM)
Present: `run <flow.yaml>`, `new`, `validate`, `pull/push/diff`, `plugin test`. Missing vs
`crewai`/`langgraph`:
- `tamtree dev` — watch a Git-sync workspace directory, validate on save, live-push to a dev
  workspace (the builder-loop equivalent of `langgraph dev`);
- `tamtree eval run <suite>` — run WS4 eval suites headlessly (CrewAI: `crewai test`); evals are
  the moat, yet they have no CLI/CI surface;
- `tamtree replay <run> --from <step>` — WS1 partial re-execution exists in the engine, no CLI;
- `tamtree chat <agent|crew>` — conversational test harness in the terminal (CrewAI: `crewai chat`;
  the Playground is post-v1, this is its cheap precursor);
- `tamtree deploy status`-style feedback around push→publish→gate (today the promotion gate is
  UI-visible only).

### G5 — No org-private registry tier (MEDIUM)
The roadmap jumps from "no marketplace (v1)" to "public hosted marketplace (post-v1)". CrewAI's
Tool Repository shows the natural intermediate: **private-by-default org registry** for tools/
templates/plugins shared across an org's workspaces. Lower trust burden than a public
marketplace, and it's the tier enterprise SaaS customers actually need first. Formats (§17.8/
§17.9) already accommodate it.

### G6 — No typed client SDKs (LOW/cheap)
`/v1` REST + SSE is specced with OpenAPI implied (FastAPI), but no committed
`tamtree-client` (Python/TS) packages for kickoff/status/stream/HiL-resume. Every comparator
ships these; generated clients are nearly free and are the first thing an integrating developer
looks for.

### G7 — CI/CD story is implicit (LOW)
Git-sync branches give dev→staging→prod promotion, but there's no reference GitHub Action
(validate → push → publish-through-gate), no headless gate/deploy status output contract. Cheap
doc/recipe work once G4's commands exist.

### G8 — No package lifecycle: publish → install → update (HIGH under the marketplace lens)
The formats are distribution-ready (deliberately, §16/§20.4), but a marketplace is a *lifecycle*,
not a format, and none of it is specced:
- **Publisher side:** no `tamtree template publish` / `tamtree plugin publish` verbs, no publisher
  identity/namespace, no signing/provenance at publish time, no license field in either manifest.
- **Install side:** template import is one-shot — there is no install record ("this workspace
  installed `healthcare-call-center-assistant` v1.2 from source X"), so **no update path**
  (v1.3 available → diff → upgrade preserving the importer's credential/model bindings), no
  uninstall closure, no dependency resolution between packages.
- **Workspace-scoped plugin install is impossible on SaaS by construction:** SEC-G1 makes plugin
  install an *operator/instance* action (pip into the image, boot-time). The marketplace promise —
  "user installs a plugin into *their workspace* easily" — requires per-workspace, runtime-granted
  plugins, which only the out-of-process path (G2/R3) or the verified-image path (R7) can deliver
  on Cloud. This is the single strongest argument for prioritizing R3.

---

## 4. The marketplace end-goal — what it demands of the framework

Working backwards from "developer publishes a package, user installs it into their workspace":

| Marketplace need | Supply-side (developer framework) | Demand-side (platform) | Status |
|---|---|---|---|
| Things worth publishing exist | Code-first authoring (R4), tool/plugin SDK, scaffolds (R2) | — | SDK strong; authoring gap G1 |
| Packaging | `template package` export closure; `tamtree-plugin.toml` | — | ✅ formats frozen v1.0 |
| Publishing | `publish` CLI verbs, publisher identity, signing/provenance, license metadata | registry service | ❌ G8 |
| Trust at install | contract tests (`plugin test`), secret scan, capability manifest | review pipeline, skill quarantine, verified program (R7) | building blocks ✅, program ❌ |
| Workspace install | — | template import pipeline (v1.1 ✅ planned); **workspace-scoped plugin install** | plugins ❌ on SaaS (G8) |
| Updates | semver in both manifests ✅ | install records, upgrade diff, binding preservation | ❌ G8 |
| Runs safely on Cloud | — | out-of-process tool runtime (R3) / verified image (R7) / per-tenant pools (R8) | ❌ G2 |

Two structural conclusions:

1. **Content packages (templates) are much closer to marketplace-ready than code packages
   (plugins).** Templates already have secret-scan, draft-install, slot mapping, and quarantine;
   they need only the publish/install-record/update lifecycle. Plugins additionally need a Cloud
   execution model (G2). So the marketplace can launch **content-first** (workflow/agent/skill
   templates), with code plugins following once R3/R7 land — same gallery, two trust tiers.
2. **The customization ladder is also the publishing ladder.** A user's workflow becomes a
   template package; a developer's tool becomes a plugin package. Every rung R2–R5 strengthens
   the same supply pipeline — which is why the framework investments and the marketplace are one
   roadmap, not two.

---

## 5. Recommendations

Ordered; each names its seam to show **no core/kernel changes are required** — everything lands
as plugins, CLI verbs, or `ee/`/SaaS services on existing contracts (D10 preserved).

| # | Recommendation | Seam it stands on | Suggested slot |
|---|---|---|---|
| R1 | **Cloud extensibility matrix** — an architecture amendment stating, per customization-ladder rung, what runs on self-host vs Tamtree Cloud, and naming the official Cloud custom-code surfaces (today: code nodes, MCP tools, REST; later: R3/R4). Makes the SaaS principle explicit instead of implicit in SEC-G1. | doc only (§3 ladder, §7, SEC-G1) | v1.0 doc amendment |
| R2 | **MCP as the blessed Cloud extension path, marketed as such** — "custom tools on Cloud = your MCP server" with a `tamtree new tool --mcp` scaffold (SDK-shaped MCP server template + manifest). Zero new runtime — MCP-first is already D-level positioning; this is packaging + docs + scaffold. | WS2 MCP-first, §18.2 CLI | v1.0/v1.1 |
| R3 | **Managed custom tools (out-of-process)** — tenant uploads/points to a tool package; it executes only through `ToolRuntime` in the K8s per-tool-pod profile (own pod, default-deny NetworkPolicy, per-tool egress allowlist, own scoped secret, gVisor optional — all already specced §17.6/WS8). This converts SEC-G1's "can't sandbox in-process" into "tenant code never runs in-process." Dify's Lambda model, on Tamtree's existing seam. | `ToolRuntime` §17.6, `K8sPodToolRuntime` (post-v1 item, pulled forward for SaaS) | v1.1–v1.2 (`ee/`/SaaS) |
| R4 | **Python authoring SDK (revisit D13 at v1.1 with evidence)** — `tamtree_sdk.authoring`: typed builders (`Pipeline()`, `Crew()`, `Agent()`, node factories generated from NodeManifests) that **emit canonical §17.10 YAML**, validated by the same single validation function, round-trip-tested like the editor. Ship with `tamtree new crew --python` scaffolding a CrewAI-style project layout (code + `tamtree.yaml` → `tamtree push`). Explicitly *not* a runtime: `run` still means the engine runs the compiled definition. | §17.10 formats, `tamtree validate`, Git sync | v1.1 (the already-dated D13/Composer revisit) |
| R5 | **CLI parity batch** — `tamtree dev` (watch+validate+live-push), `tamtree eval run` (headless WS4 suites; also the CI gate primitive), `tamtree replay`, `tamtree chat`, deploy-status output for push→gate→publish. | WS1 partial execution, WS4 evals, WS7 Git sync | v1.1 |
| R6 | **Org-private registry** for tools/templates (CrewAI Tool Repository model: private by default, public opt-in later) — no longer just an intermediate tier: it is the **marketplace service itself, launched at org scope first**. Same registry, same publish/install lifecycle (R10); "public" is a visibility flag flipped later, not a second system. | §17.8/§17.9 formats ("marketplace is additive") | v1.2 (`ee/`/SaaS) |
| R7 | **Verified plugin program** (n8n model) for getting community plugins into the shared Cloud image: review + no-runtime-deps-style constraints + GitHub-Actions provenance + SBOM/cosign (already in the WS8 CI plan). Freeze the *requirements* early (like the D12 format freeze), run the program post-v1. | §17.8 manifest, WS8 supply-chain gates | requirements v1.1, program post-v1 |
| R8 | **Per-tenant deployments** ("bring your repo" à la CrewAI AMP/LangGraph Platform): build a tenant image (their plugins pip-installed) and run dedicated `engine-workers`/`ai-workers` pools for that tenant on their own task queues. D14 makes this shockingly cheap architecturally: *a service = packages + a queue set + a grant set* — a tenant deployment is the same equation with tenant-scoped queues. This is simultaneously the G3 product ("deploy my crew as an API") and the enterprise isolation tier. | D14 service equation, §17.8 plugins, Temporal task queues | post-v1 (`ee/`/SaaS flagship) |
| R9 | **Generated client SDKs** — `tamtree-client` (Python/TS) from the FastAPI OpenAPI schema, covering kickoff/status/SSE/HiL-resume; publish alongside `tamtree-plugin-sdk`. | §11 API surface | v1.0/v1.1, near-free |
| R10 | **Package lifecycle spec (the marketplace foundation, G8)** — freeze early like D12 froze the formats: (a) `license` + publisher fields in both manifests (append-only additions); (b) an `installed_packages` install-record table (workspace, package name/version/source, binding map) so imports become upgradeable; (c) `tamtree template publish` / `tamtree plugin publish` CLI verbs targeting the R6 registry; (d) upgrade path = re-import diff preserving credential/model bindings, through the normal draft→gate lifecycle; (e) publish-time provenance (GitHub-Actions build + signature — n8n's 2026 requirement, matching the WS8 cosign/SBOM plan). | §17.8/§17.9 manifests, WS7 import pipeline, R6 registry | schema/format pieces v1.1 (freeze), service v1.2 |

### The SaaS principle, restated as an invariant (proposed for R1)

> **Tenant-authored code never executes in-process in a shared service.** On Tamtree Cloud,
> custom code reaches execution only through (a) the sandboxed Code node, (b) MCP servers the
> tenant hosts, (c) `ToolRuntime`-isolated managed tools (R3), or (d) the tenant's own dedicated
> worker pools (R8). In-process plugins (§17.8) remain a self-host/verified-image (R7) mechanism.

This keeps D10's microkernel intact — Cloud extensibility becomes a *deployment posture* question
(which `ToolRuntime`/worker shape), never a new plugin architecture.

---

### Marketplace-first sequencing (the through-line)

1. **v1.0–v1.1 — grow the supply side:** R1/R2 (clarity + MCP path), R4 (authoring SDK → more
   publishable workflows), R5 (CLI loop), R9 (client SDKs), and **freeze the R10 lifecycle
   schema** (license/publisher fields, install records) so nothing shipped now blocks the
   marketplace later.
2. **v1.2 — content marketplace at org scope:** R6 registry + R10 publish/install/update
   lifecycle for **template packages** (trust machinery already exists: secret scan, draft
   install, quarantine, promotion gate).
3. **v1.2+ — code packages join:** R3 (out-of-process managed tools → workspace-installable
   plugins on Cloud) and R7 (verified program → curated in-image plugins); public visibility
   flag flips when review capacity exists.
4. **Enterprise tier:** R8 per-tenant deployments.

## 6. High-level plan — how to achieve the developer-friendly framework

Six phases, DP-A → DP-F, in dependency order. Each phase is additive on existing seams (no
kernel edits — the §20 smoke test stays green throughout); each has a crisp definition of done.
If approved, each phase gets its own detailed spec following the normal `changes/` subproject
pattern; this is the shape, not the task list.

### DP-A — Foundations & positioning (v1.0 cycle; days, not weeks)
Make the SaaS principle explicit and freeze what later phases stand on.
- **R1 amendment** to UNIFIED-ARCHITECTURE.md: the cloud extensibility matrix (per
  customization-ladder rung: self-host vs Cloud) + the invariant *"tenant-authored code never
  executes in-process in a shared service"* folded into SEC-G1/§16.
- **R10 schema freeze, part 1:** add `license` + `publisher` fields to `tamtree-plugin.toml`
  and `template.yaml` (append-only, costless now, unblocks the registry later).
- **R2:** `tamtree new tool --mcp` scaffold + docs that position MCP servers as the official
  Cloud custom-tool path from day one.
- **R9:** CI job generating + publishing `tamtree-client` (Python/TS) from the OpenAPI schema.
- *Done when:* the architecture doc answers "what runs where" per rung; a developer can scaffold
  an MCP tool and call a flow from a typed client without reading REST docs.

### DP-B — Code-first authoring SDK (v1.1; the D13 revisit, decision 1)
The package-supply engine: author flows/crews/agents in Python, compile to the canonical format.
- `tamtree_sdk.authoring`: typed builders (`Pipeline()`, `Crew()`, `Agent()`) plus **node
  factories generated from installed NodeManifests** (IDE completion for every node's params);
  `.compile()` emits §17.10 YAML — same single validation function, same round-trip suite,
  never a parallel format or runtime (preserves D13's rationale).
- `tamtree new crew --python`: CrewAI-style project scaffold (`pyproject.toml`, agents/tasks in
  code, `tamtree push` deploys the compiled YAML through the normal draft→gate→publish path).
- Publish JSON Schemas for every YAML `kind` (free editor completion for the YAML-only path too).
- *Done when:* the CrewAI quickstart journey — scaffold → edit code → run locally → deploy — is
  reproducible end-to-end on Tamtree with equivalent ergonomics.

**DP-B implementation guardrails (normative — carry into the phase spec verbatim):**

1. **Compile is local-only.** Authoring code executes exclusively in the developer's own
   environment (CLI or CI). No Tamtree service ever imports or executes authoring Python — the
   only thing that crosses the API is compiled §17.10 YAML. This is what keeps the SaaS
   principle intact: gates, secret scan, and marketplace review always analyze a static
   artifact, never run author code.
2. **No runtime compilation.** The engine executes only published `FlowDefinition` snapshots
   (`load_execution_plan` unchanged); a run is reproducible from its stored definition alone.
   The authoring SDK is a compiler front-end, never a runtime — no code path may make execution
   depend on the presence of the Python source.
3. **One canonical artifact — no DSL-only features.** Anything the builders can express must be
   representable in the §17.10 schema and renderable on the canvas. Builder output passes the
   *same single validation function* and the §13 round-trip suite as editor saves, Git-sync
   pulls, and template imports. If a proposed builder feature needs a schema extension, the
   schema (and editor) grow first, through §20.3 versioning — the DSL never forks the format.
4. **Deterministic compilation.** Same source + same installed NodeManifests ⇒ byte-identical
   YAML (stable node IDs, stable ordering) — so compiled artifacts diff cleanly in review and
   in Git-sync, and CI can assert `compile && git diff --exit-code`.
5. **One-way compile discipline (`managed_by: code`).** `tamtree push` from a code project
   stamps the resource `managed_by: code`; the studio warns (and requires explicit override)
   before hand-edits to such a flow, and `tamtree pull` returns YAML, never regenerated Python.
   The repo is the source of truth for code-authored flows — the Terraform/IaC discipline; CI
   is the expected push path.
6. **Target-pinned compilation.** The compiled artifact records `apiVersion` and every node's
   `type_version` from the manifests it compiled against; `validate --against <context>` (§7.3)
   checks those pins before push, so "compiles here, unknown node version there" is caught
   pre-deploy, not at publish.

### DP-C — Developer loop CLI (v1.1; parallel with DP-B)
Close G4: the inner loop against a live workspace.
- `tamtree dev` (watch Git-sync dir → validate on save → live-push to a dev workspace),
  `tamtree eval run <suite>` (headless WS4 evals — also the CI gate primitive), `tamtree replay
  <run> --from <step>` (CLI over WS1 partial execution), `tamtree chat <agent|crew>` (terminal
  conversational harness; cheap precursor to the Playground), machine-readable status output for
  push→gate→publish.
- Reference **GitHub Action**: validate → push → eval gate → publish (closes G7).
- *Done when:* a developer can go from `git clone` of a workspace repo to a gated production
  publish without opening the studio UI.

### DP-D — Registry & package lifecycle (v1.2; the marketplace, org scope, content-first)
R6 + R10: the marketplace service itself, launched private.
- `installed_packages` install records (workspace, package, version, source, binding map) —
  imports become **upgradeable** (re-import diff preserving credential/model bindings, through
  the normal draft→gate lifecycle) and uninstallable.
- `tamtree template publish` / `tamtree plugin publish` + publisher identity/namespacing +
  provenance-signed builds (GitHub Actions + cosign, matching the WS8 supply-chain plan).
- Registry service (`ee/`/SaaS) serving **template packages** first (their trust machinery —
  secret scan, draft install, quarantine, gate — already exists); gallery "install from
  registry" joins upload/URL/GitHub as a template source.
- Freeze the R7 verified-plugin **requirements** here (review criteria, no-heavy-deps rules,
  provenance mandate) even though the program runs later.
- **External dependency slots (`requires` v2).** A package must have one declared place for
  *everything external it depends on*, following the slot-binding pattern `template.yaml`
  already uses for credentials and models — declare the requirement, bind it at install,
  never embed an endpoint, key, or dataset:

  ```yaml
  spec:
    requires:
      credentials:                       # existing (§17.9)
        - {type: slack_api, slot: notifications}
      models:                            # existing (§17.9)
        - {capability: chat+tools, slot: primary}
        - {capability: embeddings, slot: embedder}
      plugins:                           # existing (§17.9)
        - {name: tamtree-nodes-jira, contracts: {sdk: "^1.0"}}
      mcp:                               # NEW — external MCP servers as slots
        - slot: crm
          description: "CRM lookup/update"
          tools: [lookup_customer, update_ticket]   # verified present at bind time
      knowledge:                         # NEW — RAG dependencies as slots
        - slot: product-docs
          description: "Product documentation KB"
          embedder: embedder             # references the model slot above
  ```

  Binding rules (extend the WS7 import mapping step): an `mcp` slot binds to an MCP server
  already registered in the importer's workspace (or one they register during install — URL +
  credential, verified reachable and exposing the listed tools, fail-fast); a `knowledge` slot
  binds to an existing KB or creates a **config-only empty one** (the WS7 rule stands — the
  importer ingests their own documents; data never ships in a package). Flow/agent resources
  reference these dependencies **only by slot name**, so the R10 install record's binding map
  covers them and upgrades re-bind automatically. `tamtree validate --against <context>`
  (§7.3) checks slot satisfiability for all five families before push. `requires` remains the
  single authoritative inventory of a package's external surface — which is also what the
  marketplace listing and the install-time consent screen render.
- *Done when:* a developer publishes a workflow package to the org registry and a teammate
  installs, binds, upgrades, and uninstalls it entirely self-serve.

### DP-E — Cloud custom code (v1.2+; plugins join the marketplace)
Close G2/G8's hard half: workspace-installable code on the SaaS.
- **R3 managed tools:** tenant tool packages execute only through `ToolRuntime` in the per-tool
  pod profile (own pod, default-deny NetworkPolicy, per-tool egress allowlist, own scoped
  secret, optional gVisor — all already specced §17.6/WS8). Registry install of a *code* package
  on Cloud provisions this runtime instead of touching the shared image.
- **R7 verified program:** curated community plugins reviewed + baked into the shared Cloud
  image (n8n model) for the in-process families that need it (vector stores, credential
  providers).
- *Done when:* "install plugin into my workspace" works on Tamtree Cloud with tenant code never
  in-process in a shared service.

### DP-F — Per-tenant deployments (post-v1; enterprise tier)
**R8:** connect a repo → build a tenant image (their plugins pip-installed) → dedicated
`engine-workers`/`ai-workers` pools on tenant-scoped task queues → authenticated API. Cheap
under D14's equation (*a service = packages + a queue set + a grant set*); it is both the
CrewAI-AMP-style "deploy my code" product (G3) and the strongest isolation tier.

**Dependency spine:** DP-A → (DP-B ∥ DP-C) → DP-D → DP-E → DP-F. The marketplace (DP-D) needs
supply (DP-B/DP-C make packages worth publishing) and the frozen lifecycle schema (DP-A);
plugins-on-Cloud (DP-E) needs the registry to distribute them; DP-F reuses DP-E's packaging.

---

## 7. Local development model — develop, debug, test locally; publish to Cloud

The requirement: a developer must be able to **develop, debug, and test entirely locally**, then
publish to Tamtree Cloud (or any remote instance) without rework. The architecture is unusually
well-positioned for this because of one property the comparators mostly lack:

> **Local-first parity.** The Compose quickstart (D3) is not a demo — it is the *same engine,
> same validation, same gates* as Tamtree Cloud. A developer's laptop instance is a full,
> free, unlimited dev environment. The local→cloud move is therefore a *re-bind* (credentials,
> model profiles), never a rewrite — exactly the property the template `requires` mechanism
> (§17.9) already encodes.

### 7.1 The three loops (by what's being built)

**Workflow/agent author (YAML or DP-B Python):**
1. `docker compose up` (<5 min) + `tamtree seed --dev` → local studio, FakeModel + optional
   Ollama profiles, examples corpus.
2. Author: studio canvas *or* `tamtree new crew --python` project; `tamtree dev` (DP-C) watches
   the working dir, validates on save, live-pushes drafts to the local workspace — edits appear
   in the local studio in seconds (the LangGraph-`dev`-style loop, but against a real engine).
3. Debug: draft test-runs with **pinned data** (WS1), partial re-execution from any node,
   `tamtree replay <run> --from <step>`, `tamtree chat` for crews, `tamtree run flow.yaml
   --watch` streaming the §17.4 event feed (think/act/observe, token/cost per step) to the
   terminal. Local LLMs (Ollama) or real API keys — developer's choice per model profile.
4. Test: `tamtree eval run <suite>` against the local instance (FakeModel makes suites
   deterministic and free in CI); **`tamtree-testkit`** (new, DP-C — reviving the proven
   NodeTestKit design from D2): pytest fixtures that execute a flow/agent against the local
   engine with FakeModel scripts and assert on outputs/events/cost.
5. Publish: `tamtree push --context cloud` → resources land as drafts → eval gate → publish.

**Tool/plugin author:**
1. Scaffold (`tamtree new tool --mcp` or plugin via `tamtree-plugin-sdk`); develop against the
   local stack — `uv pip install -e` in the product loop, or `TAMTREE_DEV_PLUGINS_DIR` mount
   against a Compose instance (both already specced, D15). MCP tools run as a local process and
   register against the local workspace directly.
2. Debug natively: plugins and MCP servers are ordinary Python processes — breakpoints,
   debuggers, and print-debugging all work because the code runs *outside* the engine on the
   dev machine, the same out-of-process shape it will have on Cloud (R3) — dev/prod isolation
   parity, not just behavior parity.
3. Test: `tamtree plugin test` (SDK contract tests, already specced) + testkit integration runs.
4. Publish: `tamtree plugin publish` → registry (DP-D); Cloud execution via R3/R7.

**Template publisher:** build + test the setup in the local workspace → `tamtree template
package` (export closure, secret-scanned) → **install it back into a second local workspace**
as the acceptance test (the same loop CI runs on `examples/`) → `tamtree template publish`.

### 7.2 Named contexts (new — the small piece of glue that makes this coherent)
Like `kubectl`/`gh`, the CLI keeps named **contexts** (`local`, `staging`, `cloud`): instance
URL + API key + default workspace. `tamtree login --context cloud` (device flow), `tamtree use
<context>`, and every verb (`push`, `pull`, `run`, `eval run`, `template install`) takes
`--context`. Local is just another context — no special casing. Add to the DP-C scope.

### 7.3 Target-aware validation (new)
`tamtree validate --against <context>`: beyond schema checks, verify the *target* workspace can
satisfy the artifact's requirements before pushing — required plugins present (registry query),
model capability slots satisfiable, credential types available, node `type_version`s known.
Same check the template import pipeline runs, exposed pre-push — "works locally, fails on
Cloud" becomes a lint error, not a deploy surprise. Add to DP-C/DP-D scope.

### 7.4 What stays true everywhere (the invariants that make local dev trustworthy)
- **Secrets never travel.** Local credentials stay local; push moves `secretRef` names only
  (WS7). Publishing to Cloud means binding slots to Cloud-held credentials — never copying keys.
- **One artifact.** The thing tested locally (compiled YAML / plugin wheel / template zip) is
  byte-identical to the thing published — no "export for cloud" transform exists.
- **Gates are portable.** The promotion gate, skill quarantine, and secret scan run identically
  on the laptop and on Cloud, so passing locally is predictive, and CI (the DP-C GitHub Action)
  is just the local loop headless.

*Spec deltas this section implies:* CLI contexts (§18.2 addition), `tamtree-testkit` package,
`validate --against`, `run --watch` event streaming — all DP-C scope except the registry query
in 7.3 (DP-D). Everything else above is already specced (D15, WS1, WS7, §17.9, §18.2) and only
needed assembling into one story.

## 8. Open decisions (for Prasad)

1. **Timing of R4 (Python authoring SDK):** D13 deferred it with a dated revisit at v1.1. The
   CrewAI evidence says the code-first tier is the developer-acquisition surface — and under the
   marketplace lens it is also the package-supply engine. Confirm v1.1, or pull scaffold-level
   pieces (typed builders, `--python` project layout) earlier.
2. **Which SaaS custom-code strategy leads:** R3 (managed tools, Dify-style) vs R8 (per-tenant
   deployments, CrewAI-style). R3 serves the low-code+one-custom-tool majority **and is the
   prerequisite for workspace-installable marketplace plugins on Cloud (G8)**; R8 serves teams
   who live in code. Recommendation: R2 now (free), R3 first, R8 as the enterprise tier.
3. **Whether R1 (cloud extensibility matrix) should amend UNIFIED-ARCHITECTURE.md now** — it's a
   doc-only change but touches the SEC-G1 wording and §16 post-v1 list.
4. **Content-first marketplace launch:** confirm the two-tier launch (templates first, plugins
   after R3/R7) and whether the R10 schema freeze (manifests + install records) should join the
   v1.1 format-freeze bucket alongside D12's template formats.

## Sources

- CrewAI CLI: https://docs.crewai.com/en/concepts/cli · deploy flow: https://help.crewai.com/deploying-your-crew-to-crewai · AMP: https://docs.crewai.com/en/enterprise/introduction · Tool Repository: https://docs.crewai.com/en/enterprise/guides/tool-repository
- LangGraph Platform: https://docs.langchain.com/langsmith/cli · deploy CLI: https://www.langchain.com/blog/introducing-deploy-cli
- Dify plugin system: https://dify.ai/blog/dify-plugin-system-design-and-implementation · Lambda case study: https://aws.amazon.com/solutions/case-studies/dify-lambda-case-study/ · plugin daemon: https://github.com/langgenius/dify-plugin-daemon
- n8n Cloud verified nodes: https://blog.n8n.io/community-nodes-available-on-n8n-cloud/ · verification guidelines: https://docs.n8n.io/integrations/creating-nodes/build/reference/verification-guidelines/
