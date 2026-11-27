# Tamtree — Unified Architecture (v1.7)

**Agent-first workflow orchestrator · free to self-host · multi-tenant-ready core**

> Name: **Tamtree** (decided — supersedes the earlier "Loom" placeholder, which had a fatal trademark collision). Trademark/domain/PyPI/npm/GitHub availability checks remain a pre-release gate, tracked at P0.2.
>
> **v1.3 changes:** product renamed to Tamtree; extensibility architecture hardened against the "Big Ball of Mud" trajectory (named kernel, unified plugin system, expanded protocol surface, DI at the activity boundary — new §20); **template packages** (portable, publishable workflow bundles, §9 WS7 + §17.9) and **non-negotiable governance policies** (§9 WS3/WS4) added.
>
> **v1.4 changes:** document made fully **self-contained** (BYO dependency table §4, conversation lifetime & determinism rules §6.12, chat SSE mapping WS5, Git-sync layout WS7, resumability protocol §14, post-v1 roadmap §16, n8n behavioral benchmark §21).
>
> **v1.5 changes (applies `changes/ARCHITECTURE-REVIEW.md` in full — amendments A1–A22):** ① P0 correctness fixes before migration 0001 — tenant-isolated thread store (§10.3), Postgres-backed idempotency & quota accounting (§17.6, §7), data lifecycle & partitioning (§10.4), `file://` object store restricted to single-node (§18.1); ② **six-service decomposition** on Temporal task queues (D14; §4, §6.11, §10.1) — Compose quickstart preserved via `tamtree all`; ③ event pipeline split — Redis Streams for lifecycle events, best-effort token deltas (§6.10); ④ decision-complete **security hardening specification** (§7.1, controls SEC-A…SEC-H); ⑤ dual-checkpoint contract + chaos suite (§6.4.1); ⑥ **v1.0/v1.1 cut line** (§14.1); ⑦ authoring model (WS9), canonical definition & resource schemas (§17.10), decision D13; ⑧ executor mission, goals & end-to-end verification protocol for the implementing agent (§19.0, §19.5).
>
> **v1.7 changes:** **App Runtime** (new decision D16) — tenant code execution moves out of process *and* out of repo: a per-workspace runtime pod reached over mTLS gRPC (edge ⑦ in §4, with the named exception to the no-service-RPC invariant that edge requires), a second `ToolRuntime` driver `GrpcWorkspaceRuntime` (§17.6 driver model — the name supersedes `K8sPodToolRuntime`, since Kubernetes is a substrate detail the client never sees), and **SEC-D3 restated as a per-workspace lift condition** rather than a blanket hosted prohibition. Nothing above the driver changes: `ToolRuntime.execute()`, the Code node's config, and the engine are untouched. Execution plan and open decisions: `changes/2026-08-21-external-runtime/` in the planning repo.
>
> **v1.6 changes:** developer-experience hardening — **two named local development loops** (new decision D15, spec in §9 WS8 *Local development shapes*): the **product loop** (infra-in-Docker + app-from-source with reload — `make bootstrap` / `make dev`) and the **builder loop** (the existing D3 Compose quickstart + WS9 first-run + §18.2 CLI, unchanged). New: `tamtree seed --dev` dev-fixture verb (§18.2), dev-only `TAMTREE_DEV_PLUGINS_DIR` plugin live-dev mechanism (§18.1, WS8), `Makefile` + `CONTRIBUTING.md` in the repo tree (§12), contributor-loop verification step (§19.5 step 10).
>
> **This is a fresh, greenfield build in a NEW dedicated repository** (see §12). This document and `ROADMAP.md` are copied into that repo at P0.1 and become its authoritative docs.
>
> **Audience note:** this document is written to be executed by an implementing agent (**Claude Opus**) without further architectural decisions. Normative contracts are in §17, configuration in §18, the executor protocol (mission & goals §19.0, per-task loop §19.1, Definition of Done §19.2, decision defaults §19.3, prohibitions §19.4, end-to-end verification §19.5) in §19, and the architectural-extensibility rules (kernel, plugins, OCP enforcement) in §20. The security controls in §7.1 are decision-complete: if one is ambiguous, **stop and ask — never improvise a security choice** (the §19.3 default ladder does not apply inside §7.1). Where this document and `ROADMAP.md` differ in task detail, `ROADMAP.md` wins for *sequencing*, this document wins for *behavior*.

---

## Reader's map

This document is normative and self-contained by design (v1.4), which is
also why it runs to 21 sections — it was written for an implementing agent
reading start to end, not for a Core developer looking up one thing.
[`docs/contributing/`](contributing/find-your-way/repo-map.md) is the orientation layer built on
top of it: shorter, task-shaped pages that link back into the section below
they need rather than restating it. Start there; come here for the
column-level, contract-level detail those pages don't repeat.

| If you're changing… | Start at | Orientation page |
|---|---|---|
| how a flow or crew actually runs | §6 Execution Model | [Engine internals](contributing/deep-dives/engine.md) |
| a table, a migration, an RLS policy | §10 Data Model | [Data model](contributing/deep-dives/data-model.md) |
| which package owns what | §12 Repository Layout | [Repository map](contributing/find-your-way/repo-map.md) |
| a Studio page | — (not specified here) | [Frontend](contributing/deep-dives/frontend.md) |
| what CI actually enforces | §13 Testing Strategy, §20 | [Gates and boundaries](contributing/ship-it/gates.md) |
| a node, tool, or plugin | §17 Normative Contracts, §20 | [Extension contracts](developer-guide/package/extension-contracts.md) |
| how to cut a version | — (not specified here) | [Releasing](contributing/ship-it/releasing.md) |

If you're driving Tamtree from outside it rather than changing it, this
document is probably the wrong starting point — see
[Building on Tamtree](developer-guide/index.md) or [Packaging](developer-guide/package/index.md)
instead, both of which link back here only where the normative detail
actually lives here.

---

## 1. Decision Record (locked)

| # | Decision | Choice | Rationale |
|---|----------|--------|-----------|
| D1 | Backend stack | **Python 3.12 core + Temporal (Python SDK)** | Best AI ecosystem: LiteLLM is Python-only, LangGraph-Python leads LangGraph-JS; Temporal provides the durable-execution spine that agent workloads demand |
| D2 | Prior code | **Fresh start** | Earlier prototypes are inputs/reference only; proven designs (expression sandbox, NodeTestKit, declarative connectors) are re-implemented, not ported wholesale |
| D3 | Deployment posture | **Compose-first, Helm for production/SaaS** | `docker compose up` in <5 min is the self-hosted adoption wedge; Kubernetes is the scale & SaaS path, never a prerequisite |
| D4 | Licensing | **FSL-1.1-ALv2 core, Apache-2.0 perimeter; the core complete and self-hostable on its own** *(license changed from Apache-2.0 on 2026-11-13, [ADR 0030](adr/0030-fsl-core-apache-perimeter.md))* | Apache-2.0 alone let anyone take the whole product and sell it; FSL stops competing offerings while every release still becomes Apache-2.0 after two years. Extensions fill the core's hooks (§17.7) from a separate package and repository; the core never names them and builds, tests and ships without them (§8) |
| D5 | Multi-tenancy | **Provisions in core from the first migration** | `workspace_id` everywhere, RLS, quotas, envelope encryption — core single-workspace runs the same code path; SaaS activates without rewrite |
| D6 | Skills | **In v1** | Versioned SKILL.md prompt modules attachable to agents, quarantine-until-scanned lifecycle (spec §9 WS3, tasks in P4/P7) |
| D7 | Telemetry | **None in v0.1** | No phone-home of any kind; an opt-in mechanism may be added post-v1 without architectural change |
| D8 | Build location | **Fresh dedicated repo** | Core repo history is part of the product; this planning repo remains an archive. P0.1 = `git init` the new repo and copy this doc + ROADMAP into it |
| D9 | Agent harness | **Adopt `deepagents` (MIT) selectively on top of LangGraph** | Planning todos, filesystem context-offloading, sub-agent delegation, summarization, and HiL tool-approval middleware are battle-tested commodity plumbing — rebuilding them is overkill. The adoption matrix (§5.1) is normative; Tamtree's differentiators (Temporal durability, `ToolRuntime`, guardrails, evals, tenant-safe RAG) stay custom |
| D10 | Extensibility architecture | **Microkernel + unified plugin system** | Kernel = `packages/engine` + `packages/kernel`; every swappable capability is an SDK Protocol; plugins load via manifest-validated entry points through one `PluginRegistry`; Open/Closed enforced in CI (§20). Prevents the "Big Ball of Mud" trajectory — v0.2 capabilities arrive as plugins, never as core edits |
| D11 | Product name | **Tamtree** | "Loom" placeholder rejected (major SaaS trademark collision — Minimax verdict C10). Availability checks (trademark, domain, PyPI, npm, GitHub) are a pre-release gate at P0.2 |
| D12 | Templates & governance policies | **Formats freeze in v1.0; pipelines land in v1.1 (§14.1)** | Portable **template packages** (§9 WS7 + §17.9) and **enforceable workspace policies** (§9 WS3/WS4) compose from existing seams. v1.0 ships the frozen formats (Git-sync YAML §17.10, `template.yaml` §17.9) and policies as versioned prompt modules (slot ① only, OC2); the import/export pipeline, gallery, and policy→guardrail/eval compilation are v1.1 — deferral on frozen formats costs no rework |
| D13 | Authoring model | **UI-first; no code-first DSL in v1** | Visual editor + templates + portable YAML (§17.10, WS9) are the content-tier authoring story — matching the n8n benchmark (§21, which ships no workflow DSL either); CLI scaffolding (`tamtree new` / `tamtree validate`, §18.2) closes the local dev loop; a Python DSL is explicitly post-v1 (§16) |
| D14 | Deployment decomposition | **Six services, one monorepo, per-service images, Temporal task queues as the transport** (supersedes the v1.4 "modular monolith with role-based startup" deployment shape) | Day-one microservices without new infrastructure: a service = a subset of `packages/` + an entry point + a queue set + a DB grant set (§4, §6.11, §10.1). No sync inter-service RPC, no service mesh — Temporal activity dispatch is the only east–west transport, and it already solves retries, timeouts, and exactly-once composition. Compose still runs one image (`tamtree all` supervisor), preserving the <5-min quickstart (D3) |
| D15 | Local development loops | **Two supported, release-tested shapes: the product loop (infra-in-Docker + app-from-source with reload — `make bootstrap` / `make dev`) and the builder loop (full Compose stack + CLI/Git-sync round-trip)** | Contributor onboarding is a self-hosted adoption surface equal to the user quickstart (D3); an unspecified dev loop gets improvised by the executor — the same AX1 risk WS9 closes for authoring. Normative spec: §9 WS8 *Local development shapes*; verified at §19.5 steps 1 and 10 |
| D16 | Tenant code execution (**App Runtime**) | **Per-workspace external runtime — out of process, out of repo.** Tenant Python/Node executes in a per-workspace pod (gVisor, default-deny network, scoped secret) reached over mTLS gRPC; the pod ships from an independent product repo (`tamtree-runtime`) and is consumed as **versioned artifacts** — the proto package and a signed agent image — never as a source import. Tamtree keeps the control plane, the `App` resource, the nodes, and the client driver `GrpcWorkspaceRuntime` (§17.6) | The subprocess sandbox is a boundary *within* a workspace, never between hostile tenants (SEC-D1/SEC-D3), so hosted multi-tenant Code nodes need a kernel boundary and a network boundary — that is an execution *substrate*, not a Tamtree service, which is why edge ⑦ is a named exception to the §4 no-service-RPC invariant rather than a hole in it. The repo boundary makes the trust boundary structural: the runtime *cannot* import `tamtree_server` and grow a dependency on platform state, and a sandbox-escape fix ships on its own release train instead of a product one. **Licence posture (D-RT7, closed 2026-08-24, option C):** the agent, its charts and its escape suite are **proprietary** and their repository is private; the contract package `tamtree-runtime-proto` that Tamtree pins is **Apache-2.0**. D4's open-core rule is unaffected — the runtime is neither `packages/` nor an application extension, it is a separate product reached over a socket (see §18.3). Plan, risk register and open decisions: `changes/2026-08-21-external-runtime/` (planning repo) |

---

## 2. Rejected Architectural Alternatives

Alternatives that were seriously considered and rejected — recorded so they are not re-litigated later:

| Rejected alternative | Why |
|----------------------|-----|
| Hand-rolled durability: Redis Streams queue, custom SKIP-LOCKED scheduler, in-process Wait node | Exactly the undifferentiated heavy lifting Temporal eliminates — crash recovery, durable retries, cron Schedules, zero-cost multi-day human waits come free. (The Wait node survives as a **durable Temporal timer**, §6.6) |
| Connector-count parity chase (20+ launch connectors) | n8n is years ahead on integrations; that race is unwinnable and irrelevant to agent-first positioning. MCP-first + a curated native set instead |
| Thin trust layer (no evals, guardrails, drift detection) | "Does the agent stay right?" is the post-demo pain incumbents can't answer — it becomes the moat (WS4) |
| K8s-only posture (Provisioner, per-tool pods, KEDA, gVisor as core requirements) | Kills self-hosted evaluation and community adoption. Demoted to K8s-profile features behind a `ToolRuntime` interface |
| TypeScript backend | Loses LiteLLM (100+ providers normalized); LangGraph-JS trails LangGraph-Python; the AI ecosystem is Python |
| 9-service **sync-RPC** microservice sprawl for v1 | The rejection stands for what was actually rejected: hand-rolled REST/gRPC between services, service discovery, a mesh, a second broker. v1.5 instead adopts a **six-service decomposition with Temporal task queues as the only east–west transport** (D14, §4) — no new infrastructure, no sync inter-service RPC; the Compose quickstart still runs everything from one image (`tamtree all`). Queue-transport decomposition is a different animal from the sprawl that was rejected |
| Widgets/channels deferred to post-v1 | Embeddable widgets are a v1 differentiator and the funnel from "workflow tool" to "customer-facing agent" — kept in v1 (WS6) |

---

## 3. Positioning & Differentiation

**An agent-first workflow orchestrator**: n8n's approachable visual surface + the agent-reliability core that automation tools structurally lack.

Two composable primitives on one engine — *deterministic where you can, autonomous where you must, freely composable*:

| | **Pipeline** (deterministic DAG) | **Crew** (ReAct multi-agent) |
|---|---|---|
| Control flow | Fixed, author-defined | Lead agent decides each turn |
| Best for | Auditable repeatable procedures (sync, ETL, billing) | Open-ended/adaptive work (research, triage, support) |
| Cost/latency | Low, predictable | Higher, variable |
| Nesting | A pipeline node can *be* a crew (**crew-as-node**) | A crew can call a pipeline as a tool (**pipeline-as-tool**) |

**Deep-customization ladder** (visual editing first, no ceiling):
visual editor → `{{ }}` expressions → code nodes (sandboxed Python/JS) → Python SDK (custom nodes & tools) → Git sync + CLI → full REST API.

**Differentiators vs n8n-class products:**

1. **Durable agent conversations** — Temporal-backed: crash-safe runs, multi-day human-in-the-loop waits at zero compute, resume-where-you-left-off threads
2. **Native knowledge/RAG** — knowledge bases + `knowledge.search` managed tool; agents grounded on the customer's own data
3. **Enforced runtime guardrails** — PII/injection/moderation/groundedness filtering on every LLM call, with `block/redact/regenerate/escalate` — not prompt-text hopes
4. **Evals as CI for agents** — suites, LLM-as-judge, promotion gates, simulation/dry-run, online evals + feedback + drift alerts
5. **Memory beyond the thread** — per-end-user identity + long-term semantic memory across conversations
6. **Cost governance** — token/cost per step → ledger → budgets → kill-switch; model routing & cascades
7. **MCP-native** — consume any MCP server as tools; expose workflows as MCP tools; register n8n/Zapier *as tools* rather than rebuilding their connector libraries
8. **Free to self-host, opening on a schedule** — the core is FSL-1.1-ALv2: free to install, modify and run in production, including commercially, with nothing capped or locked; each release becomes Apache-2.0 two years after publication. The SDKs, clients and widget are Apache-2.0 from day one (§8). Tamtree does not call its core open source

**Clean-room constraint:** n8n is referenced strictly as a *behavioral benchmark* (summarized in §21). Nothing from n8n is used directly: no n8n source code (its Sustainable Use License is incompatible with Tamtree's own licensing, §8), no `@n8n/*` or `n8n-*` packages (e.g., not `@n8n/chat` — the widget is written from scratch), no forked schemas, UI assets, or node definitions. Wherever this document says "n8n-style" or "n8n parity", it means independently implemented equivalent behavior. Every dependency must be permissively licensed (allowlist in §18.3), enforced by a license-audit CI gate that fails the build on SUL/fair-code/copyleft-incompatible dependencies.

---

## 4. Architecture Overview

**Six services (D14), one monorepo, one microkernel.** A *service* is a subset of `packages/` + an entry point + a Temporal queue set + a Postgres grant set (§10.1) — code stays in the existing package layout with the existing import-linter rules.

**As built (R10, decided 2026-11-19): four roles, no separate orchestrator.** What ships is `api`, `webhook`, and worker pools started as `tamtree worker --queues … [--namespace …]`: Helm's `default` (`tq-default,tq-io`), `crew` (`tq-crew,tq-heavy,tq-tool`) and `system` (`tamtree-system`) pools, Compose `scale`'s `worker-runs` and `worker-system`, and `tamtree all` for everything in one container. **Every worker registers both the workflows and the activities of the queues it polls** (`create_worker`, `tamtree_engine/temporal.py`). There is no `orchestrator` process: the `orchestrator` row, box and edges ②/③ below describe a logical role, not a deployable unit. The decision was to make the spec match the code rather than build the split. What that gives up: an activity pile-up shares a process (CPU, event loop, memory) with the workflow tasks that would drain it, and workflow code cannot be deployed or rolled back separately from activity code. What bounds it: Temporal keeps workflow-task slots separate from activity slots, so a pile-up cannot take a workflow task's slot; R2 caps activities per queue per worker (`TAMTREE_WORKER_MAX_CONCURRENT_ACTIVITIES`, default 2 × the DB pool); and workflow changes are gated by `workflow.patched` (§6.12). **Build the split** when workflow-task schedule-to-start latency rises with activity load, or when a workflow-only rollback is needed. It is configuration, not architecture: workflow-only workers and activity-only workers can poll the same task queue names.

| Service | Contents (packages) | Polls / serves | Scaling profile |
|---|---|---|---|
| `api` | server, frontend (static) | REST + SSE + studio | CPU-light; replicas ∝ traffic |
| `webhook-ingress` | server (thin subset) | `POST /webhook/*` | burst-tolerant; small |
| `orchestrator` | engine (workflow defs only) | workflow task queues | tiny — workflow tasks are milliseconds of pure decision logic; 2 replicas for HA. **As built: runs inside every worker pool, not as its own process (R10, above).** |
| `engine-workers` | engine activities, nodes, runner | `tq-default`, `tq-io` | KEDA on queue backlog |
| `ai-workers` | ai, guardrails (inline tier), runner | `tq-crew`, `tq-heavy` | memory-heavy; KEDA; the **only** service holding LLM provider keys and `threads.*` grants (§10.3) |
| `batch-workers` | knowledge, evals, guardrails (async tier) | `tamtree-system` ns: ingestion, eval fan-out, online evals, async guardrails, scans, purge jobs | scale-to-zero |

### Layer stack

Five layers; each layer only initiates communication with the layer below it. Circled numbers ①–⑦ are the interconnect edges, detailed in the table that follows.

```
 L0 · CLIENTS
 Studio SPA (browser)    Embedded widgets (customer sites)    API clients (tk_…)    External systems
      │ /api REST+SSE         │ /v1 SSE (vt_… tokens)             │ /v1 REST+SSE        │ POST /webhook/{path}
      ▼                       ▼                                   ▼                     ▼
 ══════════════════════════════════════════════════════════════════════════════════════════════════
 L1 · INGRESS — stateless HTTP; terminates ALL client traffic; never executes work, never calls models
 ┌───────────────────────────────────────────────────────────┐   ┌───────────────────────────────┐
 │ api — auth (SEC-A) · REST control plane · SSE fan-out ·   │   │ webhook-ingress — path lookup │
 │ studio static assets                                      │   │ · limits · signatures         │
 │                                                           │   │ (SEC-E1–E3) · responds 202    │
 └─────┬───────────────────────────────────▲─────────────────┘   └──────────────┬────────────────┘
       │ ① start / signal / query / cancel │ ⑥ XREAD → SSE                      │ ① start
       │   (Temporal gRPC)                 │                                    │   (Temporal gRPC)
       ▼                                   │                                    ▼
 ══════════════════════════════════════════════════════════════════════════════════════════════════
 L2 · ORCHESTRATION — decides what runs next; never does the work itself
 ┌───────────────────────────────┐         ┌───────────────────────────┐
 │ Temporal Server (infra)       │         │ Redis Streams             │◄── ⑤ XADD lifecycle events
 │ ns: tamtree-runs ·            │         │ (+ pub/sub channel for    │      from every L3 worker
 │     tamtree-system            │         │  token deltas — §6.10)    │
 └────┬────────────────▲─────────┘         └───────────────────────────┘
      │ ② workflow     │ ③ activity dispatch,
      │    task queues │    results, heartbeats
 ┌────▼────────────────┴──────────────────────────────┐
 │ orchestrator — workflow workers (as built: inside  │
 │ each worker pool, R10 — see "As built" above):     │
 │ PipelineWorkflow · CrewWorkflow · durable timers · │
 │ signals · Continue-As-New. Pure decision logic,    │
 │ no I/O (§6.12) — milliseconds per task             │
 └────────────────────────────────────────────────────┘
      ③ …scheduled activities land on named task queues — the ENTIRE inter-service transport
      ├────────────────────────────────┬───────────────────────────────────┐
      ▼ tq-default · tq-io             ▼ tq-crew · tq-heavy                ▼ ns tamtree-system
 ══════════════════════════════════════════════════════════════════════════════════════════════════
 L3 · EXECUTION — activity workers; crash-only; each pool scales on its own queue backlog
 ┌────────────────────────────┐  ┌────────────────────────────┐  ┌────────────────────────────┐
 │ engine-workers             │  │ ai-workers                 │  │ batch-workers              │
 │ run_node · connectors ·    │  │ run_agent_step ·           │  │ KB ingestion · eval        │
 │ code sandbox (SEC-D1)      │  │ run_crew_segment ·         │  │ fan-out · online evals ·   │
 │                            │  │ inline guardrails (≤50 ms) │  │ async guardrails · scans · │
 │                            │  │                            │  │ retention purge            │
 └─────────────┬──────────────┘  └─────────────┬──────────────┘  └─────────────┬──────────────┘
               │ ④                             │ ④                             │ ④
 ══════════════▼═══════════════════════════════▼═══════════════════════════════▼═══════════════════
 L4 · DATA & EXTERNAL — the only stateful layer
 Postgres     per-service schemas + write-scoped roles (§10.1) · threads.* granted to ai-workers
              ONLY (§10.3) · Temporal DB kept separate (§5)
 Object store S3-compatible; all payload/binary/prompt refs (§6.2); shared, key-prefixed ws/{id}/…
 Redis        streams · cache · rate-limit buckets — never system-of-record (§19.4)
 External     egress is service-scoped: LLM providers ← ai-workers only (LiteLLM) · customer SaaS
              APIs ← engine-workers via SafeHttpClient (SEC-C) · MCP servers ← ai-workers (SEC-F4)
 Runtime      workspace runtime pods (App Runtime, D16) ← engine-workers ONLY, mTLS gRPC (⑦) — a
              per-tenant execution substrate, not a Tamtree service (named exception, below)
```

### Interconnect edges & communication invariants

| Edge | From → to | Transport | Mode | Failure semantics |
|---|---|---|---|---|
| ① | `api` / `webhook-ingress` → Temporal | gRPC: start / signal / query / cancel | sync (ms) | client-retried; workflow start idempotent by workflow id (`conv-{cid}-{run}`, §6.9) |
| ② | Temporal → `orchestrator` | workflow task queue (long-poll) | async | any replica may pick up; crash ⇒ another replica replays from history |
| ③ | `orchestrator` → L3 workers | activity task queues (`tq-*`, `tamtree-system`) | async, durable | at-least-once + checkpoint-resume + idempotency keys (§6.4); backlog is the KEDA scaling signal |
| ④ | L3 workers → Postgres / object store | SQL / S3 API | sync | per-service grants (§10.1); writes idempotent, keyed by `run_id`/`step_id` (§6.5) |
| ⑤ | L3 workers → Redis Streams | `XADD` (lifecycle) / pub-sub (token deltas) | async, fire-and-forget for tokens | lifecycle replayable via stream IDs (§6.10); loss never affects state of record |
| ⑥ | Redis Streams → `api` → clients | `XREAD` → SSE | async | `Last-Event-ID` replay; finished runs fall back to `GET /v1/runs/{id}/steps` |
| ⑦ | `engine-workers` → **workspace runtime pod** (App Runtime, D16) | mTLS gRPC: unary `Execute`; `Submit`/`Watch`/`Cancel` for long jobs (post-v1) | sync, deadline = the node's `timeout_s` + a 2 s grace, plus a wake budget on App steps (§17.6) | the call is the *body of an activity*, so failure is activity failure — Temporal retries, the idempotency key (§17.6) absorbs the duplicate; unreachable or unhealthy runtime ⇒ node error, **never** a silent fallback to the subprocess runtime (SEC-D3) |

Five invariants make this a microservice architecture rather than a distributed monolith:

1. **North–south HTTP terminates at L1.** No Tamtree service ever calls another Tamtree service over HTTP. All east–west traffic is Temporal activity dispatch (③ — durable, retried, location-transparent) or the event stream (⑤/⑥ — observe-only). The hard problems of service RPC — retries, timeouts, exactly-once composition, backpressure — are Temporal's job, already solved.
   **Named exception — edge ⑦, the workspace runtime (D16).** The runtime pod is not a Tamtree service: it is a per-tenant execution substrate that holds no platform state, no Postgres credentials and no model keys, ships from its own repo, and exists precisely because tenant code must run *outside* every trust boundary this architecture defends. Four conditions keep the exception from becoming a service mesh by increments, and a change that breaks any of them is a change to this invariant: (a) it is reached **only** from `engine-workers`, **only** through the `ToolRuntime` seam (§17.6) — no other service dials it; (b) it is **one-directional and terminal** — the pod never calls back into Tamtree, holds no Tamtree client, and cannot start a run; (c) the gRPC call is the *body* of an activity, not a substitute for one, so retries, timeouts and exactly-once composition stay Temporal's job exactly as invariant 1 requires; (d) it crosses a **tenant** boundary, not a service boundary — nothing on the far side is ours. No Tamtree service has been added, and none may be added this way.
2. **Layers point downward.** L*n* initiates only toward L*n+1*. The single upward flow is the event stream, and it is observe-only: no service reads business state from events — state of record is Postgres + Temporal history, always.
3. **A service = packages + a queue set + a grant set.** Extracting a further service later (say, a dedicated guardrails service) = register its activities on a new queue + issue its DB grants + deploy. No new protocol, no API design meeting.
4. **Every L3 service is crash-only.** Kill or redeploy any worker pool at any moment: Temporal replays in-flight work, idempotency keys absorb the duplicates, and no other service notices. Statefulness lives only in L4 and Temporal.
5. **Egress and secrets are service-scoped** (least privilege): only `ai-workers` hold LLM provider keys and `threads.*` grants; only `engine-workers` perform general user-URL egress (through `SafeHttpClient`, SEC-C1); `api` holds no provider credentials at all. A compromised connector node cannot reach the thread store or the model keys — the blast radius is one service, not the platform. The workspace runtime pod (edge ⑦) is the strict case of the same rule: it receives a **per-workspace scoped Secret and nothing else** — no database DSN, no provider keys, no root key — and its egress is default-deny plus that workspace's allowlist, enforced in the pod's sidecar rather than in `SafeHttpClient`, because code holding raw sockets cannot be mediated by a client library (SEC-C3).

What is deliberately **absent** from this picture: internal REST endpoints between Tamtree services, service discovery, a service mesh, a second message broker, and any shared in-memory state. That absence is the design.

**Compose quickstart preserved:** one image still exists; **`tamtree all`** runs all six services as supervised child processes in one container — the default Compose file stays 4 containers, <5 min (D3). Helm deploys six Deployments from six slim per-service images; every pod runs exactly **one** service. The service boundaries, queue assignments, and DB grants are identical in both shapes — moving between them is configuration, not architecture (WS8, §18.2).

No scheduler role — cron triggers are **Temporal Schedules**. No queue service — Temporal task queues. Redis is streams/pub-sub + cache only — **never system-of-record** (§19.4).

**Microkernel packages (D10):** `engine`, `ai`, `knowledge`, `evals`, `guardrails`, `nodes` are Python packages; boundaries are enforced at the package level (import-linter in CI). Allowed dependency direction: `server → engine|ai|nodes|guardrails|evals → sdk`; nothing imports `server`; nothing in `packages/` imports an application extension (§8). The **kernel** (`engine` + `sdk`) must boot and run with zero extension packages installed; the full import-linter rule set and the Open/Closed enforcement live in §20.

### BYO / local for every dependency

Every backing service, database, model, and API is swappable between a bundled local container and a user-supplied remote endpoint — nothing is hard-wired:

| Dependency | Local (bundled) | Bring-your-own (remote) |
|---|---|---|
| Postgres (app DB) | Compose/Helm bundled container (+pgvector) | any managed PG (RDS, Cloud SQL, Azure DB, Supabase, Neon) via `TAMTREE_DATABASE_URL` |
| Redis | bundled container | ElastiCache / Memorystore / Azure Cache / Upstash via `TAMTREE_REDIS_URL` |
| Temporal | bundled `temporalio/server` container plus a `temporal-schema` init job (own DBs on the shared PG) | any existing Temporal cluster (self-hosted or Temporal Cloud) via `TAMTREE_TEMPORAL_ADDRESS` |
| Knowledge store | **none by default** — every knowledge base names its own (knowledge-plugins ADR: knowledge lives only in the store the customer brings); Qdrant / OpenSearch Compose profiles | a vector-store connection (Qdrant Cloud, managed OpenSearch, any §17.5 adapter) or a `KnowledgeProvider` (core `http` / `mcp`, or a provider plugin) |
| LLMs | Ollama / vLLM / LM Studio profile (OpenAI-compatible) | OpenAI, Anthropic, Google, Azure, Bedrock, any OpenAI-compatible URL — all via LiteLLM model profiles |
| Embeddings | Ollama local models (e.g. `nomic-embed-text`, `bge-m3`) | any API embedding model via LiteLLM |
| Object/binary storage | local filesystem volume (`TAMTREE_OBJECT_STORE=file://…`) | any S3-compatible endpoint (S3, GCS, R2, MinIO) |
| Email (invites/alerts) | none required / MailPit for dev | any SMTP endpoint |
| Secrets | built-in encrypted credential store (envelope encryption, §7) | Vault / AWS Secrets Manager / Doppler via `tamtree.credential_providers` (§17.8; post-v1, §16) |
| Auth | built-in email/password | any OIDC provider |

Rule for all workstreams: services are consumed only through config-driven URLs/adapters (12-factor style, §18) — the same instance can mix local and remote (e.g., local Ollama + remote RDS + Anthropic API). Compose profiles are conveniences, never requirements.

---

## 5. Unified Technology Stack

| Layer | Choice | Why |
|-------|--------|-----|
| API | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async) + Alembic, **asyncpg** driver | Async-first, typed; asyncpg is Apache-2.0 (psycopg is LGPL — excluded by license policy §18.3) |
| Durable execution | **Temporal (Python SDK `temporalio`)**, self-hosted; namespaces `tamtree-runs` + `tamtree-system` | Activity retry, durable replay, **Signals** (HiL), **Schedules** (cron), Continue-As-New; zero hand-rolled checkpoint/queue/scheduler code |
| Agent runtime | **LangGraph (Python)** inside Temporal activities; the crew loop runs on the **`deepagents` middleware stack** (adoption matrix §5.1, D9); `langgraph-checkpoint-postgres` (`PostgresSaver`); `interrupt()` for HiL/approval gates | Purpose-built agent graphs; harness plumbing (todos, filesystem offloading, subagents, summarization) adopted, not rebuilt; thread state survives workflow end |
| LLM providers | **LiteLLM** (SDK + Router), surfaced to the harness via a thin `BaseChatModel` adapter (§5.1) | 100+ providers incl. local models; normalizes payloads/streaming/tool-calls. **Routing, failover and cost are Tamtree's, not LiteLLM's** — see the §5.1 D9 amendment |
| App DB | Postgres 16 + **pgvector** + FTS | One store for config, runs, threads and agent memory. **No knowledge content** — chunks, vectors and originals live only in the KB's own store |
| Temporal DB | Separate database (same PG instance in Compose; dedicated instance in prod Helm) | History is write-heavy; isolate from app OLTP at scale |
| Events | **Redis Streams** for lifecycle events (`XADD`/`XREAD`, `Last-Event-ID` = stream ID) + pub/sub for token deltas (best-effort) → SSE (§6.10) | Any API replica serves any run's stream; durable replay for the events that matter, zero bespoke buffer code |
| Vector stores | Pluggable `VectorStoreAdapter` (§17.5), configured per connection: Qdrant, OpenSearch, …; capability-aware hybrid fallback. Or a `KnowledgeProvider` that owns storage and retrieval | Per-KB backing (`vector_store` or `provider`); conformance suites keep behavior identical |
| Frontend | React 18 + TypeScript + Vite, React Flow, TanStack Query, Zustand, shadcn/ui + Tailwind | React Flow is the standard for node editors |
| Widgets | Preact + inline styles, single `<script>` tag, SSE, <50 kB gz (CI-enforced) | Framework-free embeds on any site |
| Expressions | `{{ }}` sandboxed mini-language (AST-whitelist evaluator, spec §6.7) | Never eval user input unrestricted; exhaustive escape-attempt test suite |
| Tool/code sandbox | **`ToolRuntime` interface** (§17.6): subprocess sandbox on Compose → per-tool pods + NetworkPolicy + optional gVisor on K8s profile | Same contract, graduated isolation |
| Connectors | MCP-first + curated native connectors (declarative manifest or programmatic class); community nodes via `tamtree.nodes` entry points (registry §17.8) | Ecosystem over moat-digging |
| Secrets | Encrypted credential store with **envelope encryption** (root key → per-workspace DEKs, AES-256-GCM); External Secrets/Vault providers post-v1 | SaaS-safe key isolation & rotation from day one |
| Observability | OpenTelemetry (GenAI semconv) + Prometheus; token/cost as first-class span attrs. **No telemetry/phone-home (D7)** | Runs are traces; reliability is observable |
| Monorepo | `uv` workspaces (Python) + `pnpm` workspaces (JS); license per folder (§8) | Single repo; application extensions live in their own repositories (§8) |

**Dependency version policy:** do not hard-pin versions in this document (they go stale). At P0.1 the executor resolves the **latest stable** of: `temporalio`, `langgraph`, `langgraph-checkpoint-postgres`, `langchain` (core), `deepagents`, `litellm`, `fastapi`, `sqlalchemy`, `pydantic`, `alembic`, `asyncpg`, `redis`, `httpx`, and records the chosen versions in ROADMAP session notes; lockfiles (`uv.lock`, `pnpm-lock.yaml`) pin exactly thereafter. Any later upgrade is its own commit.

### 5.1 Agent harness: adopt vs. build (D9, normative)

`deepagents` supplies the commodity layers of the crew agent loop; anything that executes, spends money, or crosses an isolation boundary stays custom. Rule of thumb: **adopt middleware that only manipulates prompts and graph state; build everything that has side effects.**

| Capability | Decision | How |
|------------|----------|-----|
| Planning / task list | **Adopt** — todo-list middleware (`write_todos`) | As shipped; todo state lives in the thread checkpoint; surfaced in the chat panel via think-events |
| Filesystem context offloading | **Adopt** middleware, **build** the backend | Implement an `ObjectStoreBackend` over the object store (`ws/{workspace_id}/runs/{run_id}/fs/…`); large tool results auto-offload to files; ls/read/write/edit/glob/grep agent tools come free |
| Conversation summarization | **Adopt** — summarization middleware for crew threads | Thresholds + cheap-profile choice come from `ContextBudgeter` config (WS3); single-call agent nodes (`run_agent_step`) keep the deterministic WS3 assembly and do not use the harness |
| Sub-agents / delegation | **Adopt** — subagent middleware as the delegation substrate | Crew member agents register as **named, configured** subagents carrying their own tools, skills, persona and policies (materialized through the same `ToolRuntime`/`SkillStore`/`AgentSource` seams as the lead, CW3/CW-MC); every member is **based on a published workspace agent** (`agent_id`, required since lead-agent-authoring, 2026-11-02), which supplies every field the member does not set itself — inheritance decided by *explicitly set keys*, not truthiness, so a deliberately blanked field is never silently re-inherited. `delegate_to_agent` = the harness `task` tool constrained to that list. Members are **depth-1** (no subagent middleware ⇒ cannot re-delegate). Ad-hoc general-purpose subagents are off by default (per-crew opt-in) |
| HiL tool approval | **Adopt** — HiL middleware (approve/edit/reject per side-effecting tool) | Its `interrupt()` surfaces through the existing §6.8 Temporal Signal path — no contract change |
| Dangling-tool-call repair · prompt-cache middleware | **Adopt** | Free wins, no contract impact |
| Model calls | **Build** — LiteLLM stays the only provider layer | Thin `BaseChatModel` adapter over the LiteLLM Router in `packages/ai/providers.py` (`bind_tools`, streaming, usage metadata — ~100 lines). **LiteLLM is provider normalization and transport only** — see the amendment below |
| Tool execution | **Build** — everything routes through `ToolRuntime` (§17.6) | Tamtree tools register as LangChain tool shims whose implementation calls `ToolRuntime.execute()` with the idempotency key; harness built-ins (todos, filesystem) are pure state ops and may run in-process |
| Guardrails | **Build** (WS4) | Implemented as model-call-wrapping middleware so every crew LLM call gets guardrail-in/out — same detectors as `run_agent_step` |
| Dynamic subagents / QuickJS code interpreter | **Reject v1** | The Code node + `ToolRuntime` sandbox already cover code execution under Tamtree's egress policy; revisit post-v1 |
| Durability | **Build** — Temporal stays the spine | The harness runs inside activities; `PostgresSaver` checkpoints every superstep → exactly-once LLM spend across activity retries (§6.4) |

**Behavioral acceptance criteria per adopted middleware (normative — the replacement spec, A13/TD7).** Each **Adopt** row is owned by Tamtree as *behavior*, not as an import; if `deepagents` pivots or is abandoned, the replacement is built against these criteria (FakeModel tests in §13 assert every one of them):

- **Todo middleware:** `write_todos` produces an ordered task list persisted in the thread checkpoint; todo state survives segment retry and Continue-As-New; todo updates surface as `think` events (§17.4) rendered in the chat panel.
- **Filesystem offloading:** tool results above the configured threshold are written to `ws/{workspace_id}/runs/{run_id}/fs/…` and replaced in context by a path reference; `ls/read/write/edit/glob/grep` agent tools operate only within the run's prefix; offloaded content never re-inlines into the prompt beyond the configured read window.
- **Summarization:** when context exceeds the `ContextBudgeter` threshold, older turns are replaced by a summary generated with the configured cheap profile; the most recent N turns stay verbatim; the summary is stored in the thread checkpoint and never recomputed on replay.
- **Subagent delegation:** `delegate_to_agent` accepts only crew-configured member names (unknown name ⇒ structured tool error, no side effects); each delegation emits an `act` event with `act_type="delegate"`; ad-hoc general-purpose subagents are refused unless the crew opts in.
- **Failure isolation (answer delivery R2):** a delegation or runtime tool call that raises, its own retries spent, is answered with an error `ToolMessage` for the lead ("<member or tool> failed: <the §6.14 sentence>. No result came back.", plus `code` and `ref`) when the failure is `transient` or `platform`; its siblings in the same superstep finish instead of being cancelled. A `workflow`/`resource` fault (the tenant's config, e.g. a member's model access denied) still fails the turn, naming the member. LangGraph control flow (`interrupt()`), cancellation and `transient.segment_stalled` are never converted: they still end the segment.
- **HiL middleware:** every approval-gated `side_effecting=True` tool call raises `interrupt()` **before** `ToolRuntime.execute`; approve executes exactly once (idempotency key), edit substitutes arguments then executes once, reject returns a structured refusal observation to the model.
- **Dangling-tool-call repair:** a segment resumed after an interrupt or crash never presents the model with an unanswered tool call — the middleware injects the synthetic error/result observation first.

**D9 amendment — what "the only provider layer" does and does not mean (normative).** D9's original wording said routing, fallback and cost tracking *"stay in LiteLLM"*. They do not, and the drift is worth stating rather than quietly correcting, because the tidy-looking repair is the dangerous one:

- **Provider normalization and transport: LiteLLM.** The Router is a one-deployment-per-profile-name shim that normalizes payloads, streaming and tool-calls across 100+ providers. That is its whole job here.
- **Failover and escalation: Tamtree's cascade** (`packages/ai/tamtree_ai/cascade.py`, `CascadingChatModel` in `providers.py`), driven by **model collections** — the ordered member list *is* the candidate order (§9 WS3). Judge-based escalation cannot live inside LiteLLM, which is why this was built rather than configured.
- **LiteLLM Router `fallbacks` and retries are deliberately unconfigured** (`models.py` passes `model_list` only) and **must not be enabled under the cascade.** Enabling them double-retries every transient provider error — once by LiteLLM, then again by the cascade — turning one blip into latency blowups and duplicate spend. This is the concrete failure mode the amendment exists to prevent (finding LL2), and it is exactly what a future reader "restoring" D9's original sentence would cause.
- **Cost: the `model_pricing` table**, via `tamtree_kernel.pricing.step_cost_usd`. LiteLLM's own cost map is not used — pricing is DB-seeded and editable per workspace.

Harness composition lives in one seam: `packages/ai/harness.py` builds the middleware stack from agent/crew config. **Nothing outside `packages/ai` imports `deepagents` or `langchain` directly** (import-linter rule) — the §15 churn mitigation.

---

## 6. Execution Model

### 6.1 Two checkpoints, two scopes (the core pattern)

| Checkpoint | Owns | Keyed by | Purpose |
|------------|------|----------|---------|
| **LangGraph `PostgresSaver`** (always via `TenantCheckpointer`, §10.3) | Conversation **thread state** — messages, memory, `interrupt()` position | `thread_id = "{workspace_id}:{conversation_id}"` (workspace-derived key, TD1/A1) | Multi-turn memory; resume a conversation days later, from cold start, after the workflow ended |
| **Temporal** | **Execution** — which step/turn ran, activity results, retries, durable human-waits, schedules, idempotency | workflow run id | Crash recovery, orchestration, long-run durability |

A Temporal activity calls `graph.invoke(input, config={"configurable": {"thread_id": ...}})`; LangGraph loads prior thread state, runs the segment (persisting a checkpoint every superstep), and the activity returns the segment result. **The thread outlives any single workflow** — a workflow is one active session burst; the thread is the durable conversation across all bursts.

### 6.2 Run lifecycle & payload discipline

- A **run** = one execution of one flow version. Created (status `queued`) by the API/webhook/schedule, then a Temporal workflow is started with **only** `RunInput{run_id, flow_id, flow_version, workspace_id}`.
- **Item payloads never pass through Temporal history** (2 MB gRPC payload limit; history bloat). Activities persist node outputs to `run_steps` (+ object store for large payloads) and return a small `StepResult{step_id, status, output_ref, items_count, tokens, cost_usd}`. The next activity loads its inputs by ref. Workflow code only branches on `StepResult` fields.
- Run status transitions: `queued → running → (awaiting_human ↔ running) → succeeded | failed | cancelled`. Only the worker writes transitions (single writer); the API reads.
- **A chat run is one turn.** Each message that finds no live workflow starts a run (§6.9), so a conversation is the set of `runs` sharing a `conversation_id`, and the conversation — not the run — is the grouping (§6.12). A run spans several messages only while it is parked on `awaiting_human`, so a turn is a **run**, never a message. The studio exposes a run's `turn` (its 1-based position among **all** its conversation's runs, never among a filtered page), lists runs grouped by conversation (`GET /api/runs/grouped`), and reads one conversation as a transcript (`GET /api/conversations/{id}`).
- **A crew turn's answer is the run's output.** No crew step writes it (delegation, usage and `code_run` steps carry their own docs), so `finalize_run` writes the final answer — `{"main": [{"json": {"answer": …}}]}`, or the CE14 structured object — at `step_output_key(ws, run_id, "crew")` and passes it to `transition_run(output_ref=…)`, where an explicit ref wins over the step-derived one. It outlives trace retention, which the turn's `human_message` / `awaiting_human` events do not.
- Editor "test run" executes the **draft** definition (snapshotted into the run's `input_ref` so the run stays replayable); triggers and the public API always execute the **published** version (`flows.active_version_id`).
- A test run may carry a **trigger payload** (`{"input": {…}}` on `POST /api/flows/{id}/test-run`, the same one-object shape `/v1 …/run` takes), staged under `trigger_input_key(ws, run_id)` and injected as the trigger node's items exactly as a triggered run's payload is — so `{{ $json[…] }}` resolves in the editor. It is **run state**: staged per run, never written into the draft definition, and gone when the editor closes. Sample data that belongs to the flow is `pinned_data` instead (saved with the draft, stripped at publish). With no payload the trigger emits its single empty item, unchanged.

### 6.2.1 Scoped runs, test cases and the side-effect guard (Step Workbench)

An editor run, an eval case run and a `/v1 …/replay` describe what they cover in one **run options document** (`RunOptions`, staged at `run_options_key(ws, run_id)` before the run starts and read once by `load_execution_plan`; it rides the object store, so `RunInput` keeps its four §6.2 fields). Only draft runs (`flow_version = 0`) and eval case runs (`simulate`) read one; a nested child never reads its parent's.

- **Scope.** `flow` is the whole flow. `step` runs the start step and whichever upstream steps have no known output, and nothing downstream. `from` (Continue from here, the old Run from here) runs the start step and everything after it. A document with only `start_node_id` means `from`.
- **Known outputs.** One planner, `scoped_plan` (`tamtree_engine.graph`), decides every step's source for the engine and for `POST /api/flows/{id}/run-plan` alike, highest first: the start step **runs**; a test case's **mock** (one port each, which is how a case picks an If's branch or a Switch's case); the draft's **pin** (`main`, and `true` for an If); a past run's **recorded** output (`source_run_id`, copied with every port intact, never for the start step or anything downstream of it). Two lists in the document override that order (resume-plan, ADR 0020): `rerun` names steps that run although something could stand in for them (they rank just below the start; their own unknown upstream runs with them, and covered steps downstream of one stay covered), and `stop_before` ends the run cleanly before a step after the start (it does not run, nor does a step all of whose wired sources are stopped; the start is never stopped). `$vars` starts from the flow's defaults overlaid with the document's `variables` (a fixture's, or the source run's snapshot before the scope). A run with a source records its lineage on `runs.replay_of_run_id` / `replay_scope` / `replay_step`.
- **The side-effect guard.** A node manifest says what it touches (`side_effecting`, `supports_dry_run`, `safe_when`; HTTP Request is safe for GET/HEAD). In a **test** — an eval case run, or an editor run with `dry_run` set — a side-effecting step that is neither mocked nor in `live` runs as a **dry run** when it can (it builds its request, reports it, skips the call, and outputs its declared shape with `status: "dry_run"`) and is otherwise refused before it executes, non-retryably, naming the step. A published run is never guarded. **Every editor run is guarded**, and **every editor run but Test step shows its plan first** (resume-plan, ADR 0020, superseding ADR 0018's send setting). The toolbar's Plan run (Plan re-run on a run's data), a step's Continue from here and Resume from <step> open one **run panel** docked beside the canvas, differing only in Start at. It reads `POST /api/flows/{id}/run-plan` and lists one row per step with exactly one source: Reuse run #x · Test case data · Run · Send · Preview only · Stop before. `PlanStepOut.options` names each source's availability and the reason for an absent one; `changed` is the field diff against the source run's definition, `input_changed` the wires and `$node` references that changed; `recorded_cost` / `recorded_dry_run` describe the recording; `default` carries the defaults: before the start nothing is the author's to pick and **nothing executes** (continue-gating): a step stands in with the case's data, its pin, or the run's recording, changed or not (to run a changed step again, start there); the start and the steps after it run, and a sending one previews if it can, else stops before (Send is never a default). `needs_choice` is always false. **The gate:** the response's `blocked` says why the asked-for start can't run without executing a step before it, and `starts` lists every step Start at grays out, each a `PlanGateOut` (`reason`, and the `step` it names): `no_saved_output` (a step the plan would execute outside the start's downstream, wired or read through `$node()`; it didn't run, its output expired, or the case has no data for it), `sent_nothing` (every wired source of the start emitted nothing on the port it reads: an If's other branch), `no_data` (no run or case picked). A trigger never counts (it passes the run's input through), nor a step named in `rerun`; a `$node()` read of an empty port doesn't block, since the source run saw the same. The gate reads the planner's own plan and the per-port counts `recorded_steps` already loads, so it adds no IO. A blocked start holds the panel's run button and offers Start at <step> instead; changing Data from never moves the start. The rows before the start fold into one line. Test step is not gated. The server does not refuse a gated start yet: `/api/.../test-run` and MCP callers still get the old behaviour (`/v1` replay already refuses it, 422). Only the panel's button runs: the rows compile to `rerun`, `stop_before`, and `dry_run: true` with `live` (the steps whose row says Send). The panel's footer has two one-click edits of the rows from the start on (run-presets): **Send all** picks Send on every row that can send, and **Safe defaults** clears the author's picks so each row takes its `default` again; rows before the start are untouched. Neither is a mode: they hold no state, the panel opens on the defaults every time, and the run button (`· N send`, danger-toned) stays the one place that says what will send. After Run the rows show the run's live status, then its result (Back to plan, Run again, Resume from here on a failed row, Save as test case). **Test step** shows its plan as one line under the workbench bar and carries its own choice (Preview only · Send for real · Use pinned output); it sends only its own step. A picked test case's `fixture.live` is unioned into `live` by the server on runs, never on Test step. A step changed since the run on screen keeps its recorded output in the step panel's Output pane, dimmed, labelled with its run and the changed fields ("quality final → draft"), with Test step · Revert to run's settings · Resume from here; a step it feeds says "An earlier step changed" (this reverses ADR 0014's withholding, not its rule that validity is never painted with a run's outcome). `PlanStepOut` still carries `mode`, `target` (what a live send reaches, from a node's optional `describe_target(params)`, SDK 2.11.0) and `fed_by_dry_run`. While a run goes, a banner on the canvas states its mode; it is still, in past tense, once the run ends. `supports_dry_run` is enforced, not trusted: in a dry run the step's `SafeHttpClient` refuses any method but GET/HEAD/OPTIONS with `DryRunSendError` unless the call is marked `extensions=AUTH_REQUEST` (a credential exchange), and a contract test drives every node that declares the flag in dry-run mode. The social upload nodes (YouTube, Instagram, Facebook, TikTok) and Cloud Function do not support dry runs, so a dry run that reaches one is refused there. A guarded step's `step_complete` carries `dry_run: true` (stamped from the guard, so a step that failed before reporting a Sent record still has it; `None` from an older worker); the editor marks such a step with a glowing shield chip under its name and tags the run chip "Dry run". A node that reads an input attachment (`binary_property` on HTTP Request and S3 Put Object, S3 sign-from-attachment) fails a missing one as a non-retryable `workflow.step_failed` (`tamtree_nodes.binary.require_binary`), not `platform.unexpected`; when the item is a dry-run placeholder the message says the step before it ran as a dry run.
- **Where a step's output came from** (resume-plan R6, migration `1792700000`). A stand-in's row (`run_steps.origin = 'pinned'`) records `source` (`recorded` · `case` · `pinned`), `source_run_id` (for `recorded`; no FK, like `runs.replay_of_run_id`) and `stale` (the server's plan marked it changed, or its input did, and the author reused it anyway; `RunOptions.stale`). An executed row leaves `source` null; whether it sent or previewed is `sent.dry_run`. Older rows read as unknown. The run page says "reused from run #e8f61d (changed since)" on such a step, and the run's cost counts reused steps apart from pins.
- **What a step sent.** A node reports its request with `ctx.report_sent` (HTTP method, URL, query, headers, body; for model steps the model, params and final message list). The engine redacts every value of every credential the step read and every secret-shaped key, and stores the record on `run_steps.sent`, never in the output items.
- **Test step.** `POST /api/flows/{id}/nodes/{node}/test-step` runs one step of the draft as edited and answers in the request. It is **not a run**: no run row, no step record, no event (D11). It runs on the worker (`StepTestWorkflow` → `PipelineActivities.test_step`) through the same step machinery a run uses, in an ephemeral mode that captures what the step record would have said; upstream steps with no known output run first, under the guard. Its spend goes on the usage ledger (`steptest:` rows with no run id). A step that waits for a callback answers `needs_run`.
- **Test cases** are eval cases (D3). A flow owns one `flow_tests` suite (`eval_suites.flow_id`, created with its first case, deleted with the flow); a workflow case carries a `FlowFixture` (`eval_cases.fixture`: trigger items, mocks, variables, step `overrides`, live, `basis`). A case tests the **whole flow** from its trigger (scope `flow` only; ADR 0013): its configuration is `variables` plus `overrides` (`{step: {setting: value}}`, applied to the definition by `apply_step_overrides` before the plan is built, so the plan, every step and `$node()` agree), and its `basis` is the flow version and `definition_hash` it was written against (node positions, notes and pinned data excluded), read back as `basis_changed` beside `stale` steps and `stale_variables`; a case still runs against the draft or, for a gate, the published version. Saving a run as a case (`POST /api/flows/{id}/test-cases/from-run/{run}`) takes the run's trigger items, stubs its side-effecting steps with their recorded outputs, stamps the basis and suggests field-by-field checks; when the step that produced the output is stubbed, the suggestions read the nearest step before it that really runs (`checked_step`), so a check never only reads a stub back. A suite's cases travel as an `EvalSuite` YAML file whose schema types the fixture and every check: `GET /api/eval-suites/{id}/export` (secret-scanned), `POST /api/eval-suites/{id}/import` (the whole file validated first, every problem naming its case and field; matched by case name, an existing one replaced; `dry_run` previews) and `GET /api/flows/{id}/test-cases/template` (a commented skeleton naming the flow's steps and variables). Assertions may target a step (`step`, `port`, `items`, and `source: "sent"`) and gain `item_count`, `step_status`, `branch_taken`, `error_matches` and `variable_equals`; a case's run loads only the steps its assertions name. An eval run may target the draft (`flow_version = 0`, a snapshot at `eval_runs.definition_ref`) and a subset of cases (`case_ids`). With nothing chosen in the editor's Test with, the flow's **Default** case is the data source; its mocks are the step pins it absorbed, and its trigger items the trigger's pin. The trigger's test data has **one** home, the Test with selection: the trigger card shows and edits the selected case's trigger items (else the Default case's, created by the first data entered), and a past run's payload is read-only, so editing it saves a new case. A test run started from the editor sends the selected case (else the Default case), or a selected run's recorded trigger payload. The engine still reads `pinned_data` for one release.
- **What a case keeps, and when it no longer fits** (test-case-configuration). Saving a run as a case can keep its step settings in `overrides`: every setting as it ran (`keep_config: "all"`), only those that differ from the draft (`"differences"`), none (the default since send-plan S10, below), or a per-step choice. A setting the case doesn't keep is the workflow's at run time. `basis.steps` records each named step's node type. `case_issues` (server) checks a case against the definition it runs against (removed step, changed step type, unknown or invalid kept setting via the engine's `check_step_params`, stub on a missing port, undeclared variable), each with a fix; `EvalCaseOut.issues` carries them. **Any issue refuses the run**: editor runs answer 409 `case_incompatible`, and an eval run fails the case with the reason before any run is made (`EvalGateway.create_case_run` → `CaseRunRefused`). `basis_changed` is information, not an issue.
- **A case saved from a run pins its outputs** (send-plan S10–S14). `fixture_from_run` pins every step that succeeded (`mock: "all"`, the default; the trigger's items are the case's `trigger`, a failed or unreached step runs). Each `FixtureMock` carries `recorded: {params, at_run, definition_hash}`, the step's effective settings as it ran: a record, never run. A step the saved run reused (`source = 'recorded'`) is recorded as made by its source run, with that run's settings and definition hash. `replay: false` unpins a step without forgetting it (the editor's Compare and Pin again read it); `in_evals: true` is Keep in Evals. Editor test runs replay every pin that replays (`replayed_mocks`). An Evals run replays a recorded pin only on a side-effecting step or one kept in Evals, and a stub with no record always (`case_seeding.replayed_in_evals`, used by `EvalGateway.create_case_run` and by the suggested checks' `checked_step`). With the case picked, a pinned step's panel shows the record read-only; drift is the record against the draft's effective settings, derived each render. Edit unpins the step and the pinned steps reading its output (data edges and `$node` references), or restores the record to the draft.

### 6.3 `PipelineWorkflow` (normative pseudocode)

```python
@workflow.defn
class PipelineWorkflow:
    @workflow.run
    async def run(self, inp: RunInput) -> RunOutput:
        plan: ExecutionPlan = await workflow.execute_activity(
            load_execution_plan, inp, start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=5))
        results: dict[str, StepResult] = {}
        for node in plan.nodes_in_order:                      # explicit, stored order — deterministic
            if not plan.should_run(node, results):            # branch pruning from If/Switch port routing
                continue
            if node.type == "wait":
                await workflow.sleep(node.wait_seconds)       # Wait node = durable Temporal timer
                continue
            if node.type == "crew":                           # crew-as-node
                results[node.id] = await workflow.execute_child_workflow(
                    CrewWorkflow.run, child_input(inp, node), task_queue=plan.task_queue)
                continue
            activity = run_agent_step if node.type == "agent" else run_node
            try:
                results[node.id] = await workflow.execute_activity(
                    activity, NodeStepInput(run=inp, node_id=node.id),
                    start_to_close_timeout=timedelta(seconds=node.timeout_s or 120),
                    heartbeat_timeout=timedelta(seconds=30),
                    retry_policy=retry_policy_for(node))      # from node settings, §6.6
            except ActivityError as e:
                nxt = plan.on_error(node)                     # stop | continue | error_output
                if nxt == "stop":
                    await workflow.execute_activity(finalize_run, Failed(inp, node.id, e), ...)
                    raise
                results[node.id] = error_step_result(node, e) # routes to "error" port or continues
        return await workflow.execute_activity(finalize_run, Succeeded(inp), ...)
```

### 6.4 `CrewWorkflow` (normative pseudocode)

```python
@workflow.defn
class CrewWorkflow:
    def __init__(self) -> None:
        self._inbox: list[HumanMessage] = []

    @workflow.signal
    def human_input(self, msg: HumanMessage) -> None:
        self._inbox.append(msg)

    @workflow.run
    async def run(self, inp: CrewRunInput) -> RunOutput:
        crew = await workflow.execute_activity(load_crew, inp, ...)
        turns, resume = inp.start_turns, inp.resume_value            # set on Continue-As-New
        while turns < crew.max_iterations:
            seg: SegmentResult = await workflow.execute_activity(
                run_crew_segment,
                CrewSegmentInput(run=inp, thread_id=inp.conversation_id,
                                 resume_value=resume,
                                 turn_budget=min(crew.segment_max_turns,       # default 10
                                                 crew.max_iterations - turns)),
                start_to_close_timeout=timedelta(minutes=30),
                heartbeat_timeout=timedelta(seconds=90),
                retry_policy=RetryPolicy(maximum_attempts=3))   # safe: checkpoint-resume (§5.1)
            turns += seg.turns_used
            resume = None
            if seg.kind == "final_answer":
                break
            if seg.kind == "awaiting_human":
                got = await workflow.wait_condition(
                    lambda: bool(self._inbox), timeout=crew.human_input_timeout)  # parked: zero compute
                resume = self._inbox.pop(0).content if got else crew.timeout_default
            # seg.kind == "turn_budget": loop continues with a fresh segment
            if turns >= 40:                                      # Continue-As-New threshold (fixed: 40 turns)
                workflow.continue_as_new(inp.next_segment(turns, resume))
        return await workflow.execute_activity(finalize_run, Succeeded(inp), ...)
```

Inside `run_crew_segment` (activity): the **deepagents harness** (§5.1) runs the lead agent's Think→Act→Observe loop — planning todos, filesystem offloading to the object store, summarization, member delegation as named subagents — for up to `turn_budget` turns. Attached tools execute through `ToolRuntime` shims (idempotency key `"{run_id}:{turn}:{tool_call_id}"`); every model call passes the guardrail middleware (WS4). The activity streams §17.4 events and heartbeats per superstep. A segment returns when the lead produces `final_answer`, an `interrupt()` fires (HiL middleware tool-approval or `request_human_input` — the graph position is checkpointed and `invoke` **returns**; no compute is held during the human wait), or the turn budget is spent. Resume = new activity invoking `graph.invoke(Command(resume=value), thread_id)`.

**Several calls parked at once (Phase H S1).** When the lead pauses on more than one call in a turn, the segment returns kind `tool_calls`, listing each call with its interrupt id. The workflow resolves them all and resumes with `{interrupt_id: result}` in one step. A wait for a person parks first, and their reply answers only that wait. **Step mode** (every crew run since 2026-11-09; the in-process path and its `CrewRunInput.step_mode` flag are removed, ADR 0025) parks every lead tool call this way, as kind `tool`. The workflow runs a step's tools at once as `run_tool` activities on `tq-tool`. A tool that still fails after its retries resumes as the error the model reads (R2). A `workflow`/`resource` fault still fails the turn. Members' tools stay in process until members are child workflows. **A step-mode segment is one model call** plus the tools it made: the graph stops at a breakpoint before the lead's `model` node, and a segment that reaches it before any call goes on once. A step's activity has a 660 s start-to-close (G2's 600 s call deadline + 60 s) and a 60 s heartbeat. LiteLLM makes one try (`num_retries=0`) because Temporal's 3 attempts own retries. The run rolls over (`continue_as_new`) when Temporal suggests it as well as at 40 turns, always between steps. Event `seq` is unaffected, because it is stamped per run by the event store, not by the publisher.

**Exactly-once LLM spend across retries (mandatory):** the checkpointer (`TenantCheckpointer` over `PostgresSaver`, §10.3) checkpoints the graph after every superstep under the workspace-derived thread key. When `run_crew_segment` retries, the harness resumes from the last durable checkpoint instead of restarting the segment — completed model and tool calls are never re-executed, and side-effecting tools are additionally deduplicated by their `ToolRuntime` idempotency keys (Postgres-backed, §17.6). Token spend stays exactly-once even though activities are at-least-once; the FakeModel call-count test (§13) is the regression net, and §6.4.1 is the full contract.

### 6.4.1 Dual-checkpoint contract (normative — release-blocking)

The Temporal ⇄ checkpointer seam is the single most dangerous code path in the product; the exactly-once claim above is a **contract with a failure matrix**, not one happy-path retry test. Guaranteed outcomes per failure cell (the chaos suite asserts each row):

| # | Failure injected | Guaranteed outcome |
|---|---|---|
| C1 | Worker crash **before** the first LLM call of a superstep | Retry resumes from the last checkpoint; **zero** duplicate LLM spend |
| C2 | Crash **after** an LLM call returned, **before** its checkpoint write | The one in-flight superstep re-executes (bounded single-superstep re-spend is the accepted cost — document it, don't hide it); side-effecting tools are absorbed by idempotency keys; no state corruption |
| C3 | Checkpoint write **fails** (fault injection) and the activity retries | Same as C2: at most one superstep of re-spend; `run_steps` writes stay idempotent (keyed `run_id`/`step_id`) |
| C4 | Activity heartbeat/`start_to_close` timeout fires mid-superstep with the LLM call in flight | Temporal schedules a new attempt; the zombie attempt's late checkpoint writes lose (writes are versioned per `(thread_id, checkpoint_id)`); the new attempt's lineage wins |
| C5 | Two activity attempts race after a heartbeat-timeout zombie | Exactly one attempt's checkpoint lineage survives; the loser's side-effecting `ToolRuntime` calls return `deduplicated=True`; the ledger records each LLM/tool call once |
| C6 | `Continue-As-New` fires while an `interrupt()` is pending | The pending interrupt survives: the new workflow run resumes via `Command(resume)` against the same thread checkpoint; the approval is neither lost nor double-executed |
| C7 | `langgraph`/checkpointer schema migration lands mid-flight (upgrade drill) | In-flight threads resume after the upgrade, or boot is refused with a clear migration error — never silent corruption |

**Chaos test suite (`tests/chaos/test_dual_checkpoint.py` — release-blocking alongside `tamtree-kernel-smoke`, §20.1):** one test per cell. Implementation directives: kill the worker with SIGKILL mid-superstep (not graceful shutdown); inject checkpoint-write failures via a fault-injecting checkpointer wrapper; run duplicate activity attempts concurrently against one thread; script a pending interrupt across a forced Continue-As-New; assert the FakeModel call count and the idempotency ledger in every cell. CI runs this suite on every PR touching `packages/engine` or `packages/ai`; a red cell blocks release exactly like the kernel smoke test.

### 6.5 Activity catalog (signatures, timeouts, retries)

| Activity | Purpose | start_to_close | heartbeat | Retry |
|----------|---------|----------------|-----------|-------|
| `load_execution_plan(RunInput) -> ExecutionPlan` | Load + validate flow snapshot, compute order | 30 s | — | 5×, exp backoff |
| `load_crew(CrewRunInput) -> CrewSpec` | Load crew/agents/tools config | 30 s | — | 5× |
| `run_node(NodeStepInput) -> StepResult` | Execute one standard/declarative/code node | node `timeout_s` (default 120 s) | 30 s | per node settings (§6.6) |
| `run_agent_step(NodeStepInput) -> StepResult` | One LLM node call: guardrail-in → prompt assembly → LiteLLM → guardrail-out | 300 s | 60 s | 3× |
| `run_crew_segment(CrewSegmentInput) -> SegmentResult` | Crew loop on the deepagents harness (§5.1) until final answer, interrupt, or turn budget | 30 min | 90 s | 3× (checkpoint-resume) |
| `run_tool(RunToolInput) -> dict` | Crew step mode (Phase H S3): one parked lead tool call through the `ToolRuntime`, on `tq-tool` with `fairness_key` = the workspace. The idempotency key comes minted in the input. A result over 32 KB goes to the object store and only its key returns | tool `timeout_s` + 30 s | 30 s (beats every 10 s in the background) | `ToolSpec.retry`: `idempotent` 5×, `side_effect` once |
| `run_async_guardrails(AsyncGuardrailInput) -> None` | Post-response LLM-judge guardrail tier (WS4 async tier; runs on batch-workers) | 300 s | 60 s | 3× |
| `emit_output(OutputInput) -> None` | Deliver one run edge (`run.completed` / `run.awaiting_human`) to the flow's callback, signed, deduped on `X-Tamtree-Delivery` (engine API E1–E3). Runs in its own `CallbackDeliveryWorkflow`, abandoned by the run, and only for a flow whose plan says it has a callback | 60 s | — | 5× |
| `record_usage / finalize_run / finalize_conversation` | Ledger rollup, terminal status, clear `current_workflow_id` | 30 s | — | 5× |

All activities are `async def`, live in `packages/engine/tamtree_engine/activities/`, take/return Pydantic models, and must be safe under at-least-once execution (idempotent writes keyed by `run_id`/`step_id`).

**Every activity is wrapped by the `run_error_boundary` (§6.14, normative).** The retry counts above therefore mean *"how many times to repeat a `transient.*` failure"*: a deterministic tenant or platform fault is raised non-retryable and fails its activity **once**, because retrying a wrong expression or an unapplied migration only multiplies the same failure. Policies carry temporalio's default 1 s initial interval and 2.0 backoff coefficient plus a 30 s `maximum_interval` ceiling.

**Dependency injection at the activity boundary (normative):** a `RuntimeContext` — the `PluginRegistry` lookups (§17.8), object store client, settings — is constructed **once at worker boot** and injected into activities (class-based activities receive it in the constructor). Activities resolve every extension-family implementation (guardrail detectors, eval judges, memory stores, knowledge sources, vector-store adapters, credential providers, tool runtimes) exclusively through `RuntimeContext.registry`; they **never import concrete extension classes**. This is enforced by import-linter (§20), not by convention — it is the seam that keeps protocols and registries from rotting into decorative abstractions.

**Per-workspace dispatch fairness (MS4, normative):** `RuntimeContext` holds a per-workspace concurrency semaphore for heavy activities (`run_crew_segment`, `run_agent_step` on `tq-crew`/`tq-heavy`; cap from `TAMTREE_WS_MAX_CONCURRENT_HEAVY`, default 4 per worker). An over-cap activity fails fast with a retryable `WorkspaceBusyError` and lands back on the queue — one workspace's burst of 40-turn crews can never monopolize a shared pool while other tenants' two-second pipelines wait (see also §6.11 queue routing and the paid `isolation: dedicated` tier).
*Validation:* saturate one workspace with N > cap concurrent crew segments and assert a second workspace's pipeline completes within its normal latency envelope.

### 6.6 Node execution semantics (normative)

- **Ports & items.** A node receives `inputs: dict[port_name, list[Item]]` and returns `outputs: dict[port_name, list[Item]]`. Default data port is `"main"`. Routing nodes (If/Switch) return items on named ports (`"true"/"false"`, `"0".."3"`); downstream nodes connected to an un-emitted port are pruned (`plan.should_run`).
- **Parameter resolution.** Parameters are stored with raw `{{ }}` expressions. The SDK resolves them: `ctx.param(name)` resolves against the **first** input item; `ctx.param(name, item=i)` per-item. Declarative HTTP connectors execute their operation **once per input item** with per-item resolution; programmatic nodes choose their own iteration.
- **Error handling per node** (settings on the node instance): `retry_on_fail` (bool, `max_retries` ≤ 5, exponential backoff base 2 s) → maps to the activity's RetryPolicy; then `on_error: stop | continue | error_output`. `continue` emits `{json: {"error": {...}}}` on `"main"`; `error_output` routes the same item to the node's `"error"` port. A node that reported findings before it failed (2.8.0) adds them beside the error as `{"error": {...}, "findings": [...]}`, capped as on the step row; the key is absent otherwise. Default: `stop`.
- **Wait node** = `workflow.sleep()` durable timer. Two modes: `seconds` (duration) and `until` (an absolute timestamp — an already-past `until` elapses immediately rather than erroring). Never an in-process sleep.
- **Loop node** (`main`, `failed`) runs a **body sub-flow** by `flow_id`, in one of two modes. `for_each` batches the input items by `batch_size` and runs the body once per batch; `while` re-runs the body until `condition` (a §6.7 boolean) goes false. Both are bounded by `max_iterations` with an explicit `on_max_iterations` outcome, because an unbounded do-while inside a durable workflow is an unbounded history. Per-item failures route by `on_item_error`. **A loop body gets its own `$vars` scope** and neither inherits nor writes back (§6.7), which is why a stop signal must travel on the loop-carried item rather than in a variable.
- **A sub-workflow is a flow that says it is one.** `Run Sub-workflow`'s target and a `Loop`'s body are both a **pipeline flow rooted in a Sub-workflow Trigger**; the staging activity refuses any other child (`flow … has no Sub-workflow Trigger`) before it starts, so the reference is only ever valid against that set. The studio's picker offers **exactly** that set — `StudioFlowOut.has_subworkflow_trigger`, computed from the flow's *published* definition (what a parent actually loads) or its draft while it is unpublished, so a body still being built is listed as "publish first" rather than hidden. An ordinary pipeline is not an unpublished sub-workflow: it is a different kind of flow, and no state it can reach makes it selectable. A stored reference that stops qualifying is kept and shown disabled — never silently cleared.
- **Approval node** (`approved`, `rejected`) parks the run on the §6.8 HiL inbox with a `title`/`message`, resuming on the reviewer's decision. `timeout_s` with an explicit `on_timeout` outcome keeps an unanswered gate from parking a run forever.
- **Check node** (`main`, `failed`) runs one WS4 detector over a field in a chosen `direction`, routing items that fail to the **`failed` port — a normal port, not `error`**. The distinction is deliberate: an item carrying PII is a business outcome someone wants to *handle* (redact it, send it to review), not a node failure, and putting it on `error` would entangle it with `on_error` and `retry_on_fail`.
- **Data-shaping nodes.** `Split Out` explodes a list-valued field into one item per element; `Aggregate` collapses items into one (optionally grouped by a field); `Sort` orders items by a key list under a total order that ranks missing/null, bool, numeric, string, then everything else — so a mixed-type column sorts deterministically instead of raising.
- **Set Variable** writes the run's `$vars` (§6.7). A write is visible to the **next** node, never to the node that wrote it; a step that fails writes nothing.
- **Respond to Webhook** supplies the response body, status and headers for a `when_finished` webhook trigger (§18.2). **The reply is served on the studio's own origin, so it is sandboxed (normative, added 2026-11-18, security sweep S1).** The ingress drops any authored `Set-Cookie`, `Set-Cookie2`, `Clear-Site-Data`, `Refresh`, `Service-Worker-Allowed`, `X-Content-Type-Options`, `Content-Security-Policy*` and `Access-Control-*` header (with the hop-by-hop set and CR/LF headers, as before), then forces `Content-Security-Policy: sandbox; default-src 'none'` and `X-Content-Type-Options: nosniff` on every authored reply. An HTML body still renders, but in an opaque origin: its script cannot read the studio's cookies or call its API. JSON, XML and text bodies are byte-identical. Relaxing this requires serving webhooks from a separate origin first (sweep decision D4). Code: `webhook.py` `DENIED_RESPONSE_HEADERS` / `FORCED_RESPONSE_HEADERS`.
- **Code node** runs user Python/JS through `ToolRuntime` (subprocess sandbox v1): CPU/mem/time-limited, no network unless enabled, receives `items` JSON on stdin, returns items JSON on stdout. Non-zero exit or invalid JSON = node error. Exact rlimit/namespace/isolation spec: **SEC-D1** (§17.6); trust-boundary rule for hosted multi-tenant deployments: **SEC-D3** (§7.1). On a workspace with the App Runtime provisioned, the same node dispatches through `GrpcWorkspaceRuntime` instead (D16, §17.6 driver model) — the node's config, the item contract, and the engine are identical either way; only the driver differs.
- **Binary data.** Items carry named `BinaryRef`s (§17.1); bytes live in the object store under `ws/{workspace_id}/binary/{id}`; nodes use `ctx.get_binary/put_binary`. Nothing binary ever inlines into `run_steps` JSON.

### 6.7 Expression language (normative spec)

- **Syntax:** `{{ expr }}` inside any string parameter. If the entire parameter is a single expression, the result keeps its native type (list/dict/number/bool); otherwise results are stringified and interpolated.
- **Variables:** `$json` (current item's json), `$binary` (current item's binary refs), `$item` (0-based index), `$node("Name"[, "port"])` → object with `.json` (first output item of that node's port) and `.items` (all); the port defaults to `main` and names one of the outputs the node's manifest declares, so an If is read as `$node("Check", "true")` and a Switch as `$node("Route", "0")`. A declared port that received nothing is `[]`; a node with no `main` output addressed without a port, or a port the manifest does not declare, is an error naming the ports that exist, `$now` (timezone-aware UTC datetime), `$today` (date), `$env("KEY")` (only keys allowlisted via `TAMTREE_EXPR_ENV_ALLOWLIST`), `$workflow` (`.id`, `.name`), `$execution` (`.id`, and §17.13's `.resume_url` / `.resume_url_for("wait")`), `$params` (this node's already-resolved params), `$vars` (the run's workflow variables — declared on `FlowDefinition.variables`, seeded from their defaults at run start, updated by `Set Variable`).
- **`$vars` access is subscript**, like every other mapping in this language: `{{ $vars["draft_ready"] }}`, never `{{ $vars.draft_ready }}` (attribute access on a wrapped mapping reaches only its whitelisted methods, so the dotted form raises).
- **`$vars` scope and lifetime (normative):** one pipeline run. The snapshot an activity resolves against is fixed when that activity is **dispatched**, so a retried attempt sees exactly what the first attempt saw and `{{ $vars['n'] + 1 }}` is idempotent. A write becomes visible to the **next** node — never to the node that wrote it, nor to any node already run. A step that fails writes nothing. Children (`Run Sub-workflow`, `Crew`, and every pass of a `Loop` body) get their **own** scope from their own declarations, and neither inherit nor write back — which is why a loop's stop signal must travel on the loop-carried item, not in a variable. `$vars` is read-only in expressions by construction: the allowlist has no assignment form.
- **Allowed AST nodes:** constants, names (whitelist above), attribute access **on wrapper objects only**, subscripts, unary/binary arithmetic (`+ - * / // % **`), comparisons, boolean ops, conditional expressions (`a if c else b`), calls to whitelisted functions/methods.
- **Whitelisted functions:** `len min max sum abs round sorted str int float bool list dict`. **Whitelisted methods:** str: `upper lower strip split join replace startswith endswith title`; dict: `get keys values items`; list: `index count`.
- **Forbidden (must raise `ExpressionError`):** any dunder access, `import`, lambdas, comprehensions, assignment/walrus, f-strings inside expressions, attribute access reaching Python internals, names outside the whitelist. Implementation: parse with `ast.parse(mode="eval")`, walk and reject unknown node types **by allowlist** (never blocklist), evaluate over wrapper objects that expose only safe views.
- **Errors:** evaluation failure → node error `{code: "EXPR_ERROR", expression, field, message, hint}`; missing keys resolve to `None` (not an error) to keep authoring forgiving.
- **Error messages are addressed to the flow author, not to a Python programmer (normative).** The forgiving missing-key rule above is exactly what makes this necessary: an absent field resolves to `None` quietly and surfaces one step *later* in the path, as an operation on nothing. The evaluator therefore never lets an interpreter message through — `'NoneType' object is not subscriptable` names no parameter, no expression and no next move. Every message instead names the **sub-expression that was empty** (not the one that raised), rendered back in the author's own `$` syntax: `$json['data'] is empty (null), so ['items'] cannot be read from it`. `field` is the parameter that held it, pathed into container params (`fields.oops`, `headers.0`); `hint` is the next move when there is an obvious one. Applies to subscripts, attribute access, arithmetic, comparisons and calls alike.
- **An expression failure is `workflow.invalid_expression` (§6 taxonomy), never `platform.unexpected`.** The node executor attaches the classified `RunError` itself rather than leaving the activity boundary to guess, because an unclassified fault is sanitized as *ours* — which would tell the author "your workflow is not the cause" about a mistake in their own parameter, and replace the one sentence that says which one with a support reference. It is also **non-retryable**: re-evaluating the same inputs is deterministic, so retries only delay the failure and bury it under `RETRY_STATE_MAXIMUM_ATTEMPTS_REACHED`.

### 6.8 Human-in-the-loop

LangGraph `interrupt()` = the in-graph suspend point (mid-reasoning questions, tool-approval gates before side-effecting calls, edit-state). Temporal Signal + parked workflow = the durable wait. Guardrail `escalate_to_human` reuses the same path. Approval payloads carry `kind: "input" | "approval"`, the pending tool call (if any), and are rendered by the chat panel / API as `awaiting_human`.

**Channel trust levels gate side effects (SEC-F3, normative):** a run is **untrusted-channel** unless its `trigger_type` is `schedule`, `eval` or `api` with no end user (`untrusted_trigger`, an allow-list: `webhook`, `polling`, `digest`, `chat`, `error`, an end user's `/v1` run and any new type are untrusted). Conversations decide it from the end user and preview flag; a pipeline's crew step reads it off the run row (SEC5, patch `crew-node-trigger-trust`), because the trigger's data is the crew's opening message. Default: side-effecting tools on untrusted-channel runs require HiL approval (this section's path) unless the flow author sets `allow_autonomous: true` on that specific agent-tool attachment — an explicit, audit-logged opt-out per tool, never global. Editor test-runs and API-key-authenticated runs are trusted-channel and execute directly.
*Validation:* widget-originated crew calling a `side_effecting` tool parks on `awaiting_human`; the same flow from an editor test-run executes directly; flipping the opt-out flag changes the behavior and writes an audit entry.

**A pipeline Agent step has no parking seam (normative).** `tamtree.agent_step` is one activity inside a step envelope, not a graph that can suspend, so it cannot reach the approval path above on *any* channel. A side-effecting tool therefore runs in an Agent step only when its attachment carries `allow_autonomous`; without it the step fails before its first model call, non-retryably, naming the tool. This is stricter than channel trust on purpose — a trusted-channel crew executes a gated tool directly, but an Agent step cannot fall back to asking if the author later attaches it to an untrusted-channel flow, so the opt-out is required up front rather than inferred from where the run came from. The engine mints the §17.6 idempotency key for these calls (`{run_id}:{node_id}:{ordinal}:{input digest}`), so an activity retry that re-runs the tool loop dedups an identical call instead of acting twice, while a call that diverges on the retry still executes.
*Validation:* an Agent step whose agent carries a gated side-effecting tool fails before any model call; the same agent with `allow_autonomous` on that tool runs it; a retried step re-issuing the same call dedups, and one re-issuing a different call does not.

### 6.9 Conversation routing (normative algorithm)

```
POST /v1/conversations/{cid}/message:
  1. BEGIN; SELECT * FROM conversations WHERE id=:cid FOR UPDATE;   -- serializes racing messages
  2. if current_workflow_id is not NULL:
       try: temporal.get_workflow_handle(current_workflow_id).signal(human_input, msg)
       except (NotFound, AlreadyCompleted):
           current_workflow_id = NULL                                -- stale pointer; fall through
  3. if current_workflow_id is NULL:
       run = create_run(flow, conversation_id=cid, trigger="chat")
       wf  = temporal.start_workflow(CrewWorkflow.run, CrewRunInput(..., conversation_id=cid),
                                     id=f"conv-{cid}-{run.id}", task_queue=flow.task_queue)
       UPDATE conversations SET current_workflow_id = wf.id;
  4. COMMIT; return 202 {run_id}
```
`finalize_conversation` (activity, runs at workflow end) clears `current_workflow_id`. The row lock plus the stale-pointer fallback covers both races (message-vs-message and message-vs-completion).

**Retry from where it failed (answer delivery R1).** `POST /v1/conversations/{cid}/turns/{run_id}/retry` (and the studio twin) admits a new `chat` run on the same conversation and thread, under the same row lock, when `run_id` is the conversation's **latest** turn, it **failed**, its error is retryable or `platform.*` (a `workflow.*` or `resource.*` fault is the tenant's config and would fail again: `409`), and no turn is running or queued. The run is pinned to the failed run's version (a draft chat's snapshot is copied), records `replay_of_run_id` / `replay_scope = 'from'` / `replay_step` (the failed error's `node_id`), and starts `CrewWorkflow` with the failed turn's message as `resume_value` and its id as `retry_message_id`. That id is the thread message's id, so the message is added only if the failed turn never did. Otherwise the segment's input is `None`, and LangGraph resumes the last checkpoint: what the turn finished is kept (its writes), and only its unfinished tasks run again. The message is never claimed: it was delivered to the failed run.

### 6.10 Streaming (two channels: lifecycle vs. tokens)

Events (schema §17.4) split by delivery guarantee (TD3 — one shared channel and a 512-event list buffer would wrap within seconds of a real agent run and break the resumability story):

- **Lifecycle/step events** (`step_start`, `step_complete`, `think`, `act`, `observe`, `awaiting_human`, `human_message`, `guardrail`, `usage`, `run_complete`, `run_failed` — low volume, **must replay**): workers `XADD` to Redis Stream `run:{run_id}:events` (`MAXLEN ~ 4096`; key expires 24 h after the terminal event). API replicas serve SSE via `XREAD`; the stream entry ID is the SSE `id:` field, so `Last-Event-ID` reconnects replay from exactly that position natively — per-consumer position, capped retention, and replay come built-in, and the bespoke buffer code disappears. (§2's rejection of Redis Streams *as the run queue* stands — this is event fan-out, a different job.)
- **Token deltas** (`token` — high volume, cosmetic; the full text always lands in `raw_completion_ref`): Redis pub/sub channel `run:{run_id}:tokens`, best-effort, **explicitly excluded from replay guarantees**. A reconnecting client re-renders completed text from the lifecycle stream / `run_steps`, never from token replay.

Sync `POST /run` subscribes to the stream **then** checks terminal run status in Postgres — closing the subscribe race where a fast run finishes before the API replica subscribes (the answer is served from the DB); it waits up to `sync_timeout_ms` (default 60 000) then returns `202`. Finished runs fall back to `GET /v1/runs/{id}/steps`.

*Validation:* stream 5 000 token deltas through a crew turn, disconnect and reconnect mid-run with `Last-Event-ID` — every lifecycle event is replayed with no gap; a sub-100 ms run requested via sync `POST /run` returns its result (no hang until timeout).

### 6.11 Worker pools & scaling (six services, D14; as built: four roles, R10)

As built, the workflow role below runs inside each worker pool rather than as an `orchestrator` service; §4 "As built" says what that gives up, what bounds it, and when to build the split.

Queue → service map (normative): `tq-default`, `tq-io` → **engine-workers** · `tq-crew` (crew segments — the default routing for crews, so segments holding a slot for up to 30 min never sit in front of two-second pipelines), `tq-heavy` → **ai-workers** · `tamtree-system` namespace (ingestion, eval fan-out, online evals, async guardrails, scans, retention purge) → **batch-workers** · workflow task queues → **orchestrator** (workflow workers *only* — separating replay/decision logic from activity execution means an activity pile-up can never starve workflow progress: timers, signals, and HiL resumes keep firing; the deterministic workflow code also gets its own deploy cadence and rollback, which matters because it is the most upgrade-sensitive code in the system, §6.12 Patching).

A flow declares its queue (default `tq-default`); crews default to `tq-crew`; opt-in `isolation: dedicated` gets `tq-flow-{id}` — the paid isolation tier for the SaaS (§7). Dispatch fairness inside shared queues is worker-side per-workspace concurrency caps (§6.5).

Compose: one process (`tamtree all`) polls all queues. K8s: one Deployment per service + KEDA on Temporal queue backlog (`minReplicas ≥ 1` for latency-sensitive queues; batch-workers scale to zero). Adding the 500th flow (or the 50th tenant) = rows in Postgres, zero new infrastructure.

### 6.12 Conversation lifetime & resume (rationale)

**The thread outlives the workflow.** A `CrewWorkflow` covers **one user turn** — one run (§6.2) — plus any `awaiting_human` pauses inside it: it `break`s on `final_answer` and finalizes, and `finalize_conversation` clears `conversations.current_workflow_id`. The next message finds no live workflow, so §6.9 starts a fresh run and workflow on the same thread. The LangGraph thread is the durable conversation across all of them:

```
conversation_id = "conv_42"        (stable for the conversation's whole lifetime)
        │
        │  PostgresSaver thread "conv_42": [msg, msg, msg, …]   ← durable memory
        │
   ┌────┴──────────────┬───────────────────┬───────────────────┬──────────────────────┐
   │ Turn 1 · run A    │ Turn 2 · run B    │ (idle days)       │ Turn 3 · run C       │
   │ CrewWorkflow A    │ CrewWorkflow B    │ no workflow; the  │ CrewWorkflow C — NEW │
   │ answers, ends     │ parks on          │ thread holds the  │ workflow, SAME       │
   │                   │ awaiting_human,   │ conversation      │ thread_id; rehydrates│
   │                   │ resumes on the    │                   │ turns 1–2, answers   │
   │                   │ reply, answers    │                   │                      │
   └───────────────────┴───────────────────┴───────────────────┴──────────────────────┘
```

Each turn keeps its own status, trace, cost, replay and error; the studio groups them by `conversation_id` (§6.2). One long-lived workflow per conversation was rejected: its run would read "running" for days, hold a `check_concurrency` slot while idle, fail the whole chat on one bad turn, and grow its trace and cost without bound.

| Layer | Lifetime | Holds compute while idle? | Durable? |
|-------|----------|---------------------------|----------|
| **Workflow** (`CrewWorkflow`) | One turn — seconds, or days while parked on `awaiting_human` | **No** — parked on a Signal costs nothing | Yes (Temporal history) |
| **Activity** (`run_crew_segment`) | One segment — seconds to minutes | n/a (runs, then returns) | Result persisted by Temporal |

The human-wait always lives in the **parked workflow**, never in an activity: an activity held open through human think-time would burn a worker slot, hit its `start_to_close` timeout, and block on a crash. Instead the activity *returns* the moment the agent yields (§6.4, §6.8) and the workflow parks on `wait_condition` — no pod, no thread, no cost; the worker pool can even scale to zero during the wait.

**Three resume scenarios, all handled:**

1. **Reconnect to a live run** (tab closed, Wi-Fi dropped, pod restarted): the workflow is still alive (or Temporal-recovered); the client re-attaches SSE with `Last-Event-ID` and replays missed lifecycle events from the Redis Stream (§6.10). Memory was never at risk — it's in the thread.
2. **Continue after the workflow ended** (the next message — a minute or days later — after a turn answered): the new message routes through §6.9 — a **new** `CrewWorkflow` starts bound to the same `thread_id`; `PostgresSaver` rehydrates the full prior conversation, and the agent continues with complete memory. The user perceives one continuous chat.
3. **Resume a mid-turn `interrupt()`**: the graph position is checkpointed in the thread. If the parked workflow is alive, the Signal resumes it; if it was torn down, a fresh workflow resumes from the checkpoint via `Command(resume=value)` — picking up at the exact pending question or tool approval.

**Why not classic API-server streaming?** In a plain API-server design the HTTP request *is* the agent run — the loop executes inside the request handler and lives and dies with the socket; durability, pause/resume, re-attach, and idempotency all become hand-rolled code. Here the socket is a disposable view onto a durable workflow:

| Dimension | API-server streaming | Workflow-based (this design) |
|-----------|----------------------|------------------------------|
| Connection ↔ execution | Coupled — drop the socket, lose the run | Decoupled — socket is just a live view |
| Crash mid-turn | In-flight turn lost; client retries | Temporal replays; turn resumes, no loss |
| Awaiting human (minutes–days) | Holds a worker/connection, or DIY save+resume | Parked on a Signal — **zero** compute |
| Resume after disconnect | Hand-rolled reattach + state reload | `Last-Event-ID` replay; memory already in thread |
| Continue a day later | Build your own session reload | New workflow, same `thread_id`; thread rehydrates |
| Retries / idempotency | You write it | Temporal policies + idempotency keys |

**Determinism rules for workflow code** (enforced by replay tests §13; prohibitions §19.4):

- No I/O, no wall-clock/`random`, no direct DB or network calls in workflow code — activities only; use `workflow.now()` where time is needed.
- Node ordering is an explicit, stored `nodes_in_order` (§6.3) — never map/dict iteration order.
- Refs, not payloads, through workflow history (§6.2).
- Version in-flight logic changes with Temporal **Patching** (`workflow.patched()`) so deploys never break replaying runs.

### 6.13 Composer turns (editing a workflow by conversation)

The Composer (WS5 panel, WS9 journey) is an agent that **edits a flow definition** rather than executing one, so it is deliberately the lightest workflow shape in the system — the `TestConnectionWorkflow` pattern, not the `CrewWorkflow` one. *(Shipped 2026-08-01, `changes/03-2026-07-18-workflow-composer-chat/`.)*

**One short-lived `ComposerWorkflow` per message.** There is no HiL parking, no durable thread and no Continue-As-New: a turn either completes or is retried by the user against a fresh snapshot. Turns run on the **`tamtree-system`** namespace (`tq-crew`) alongside KB ingest and the housekeeping ticks — composing writes no run row, so it is system work, and it carries an execution timeout so an unpolled turn expires rather than living forever.

**Coordinates through history, payload through the object store.** The flow snapshot, the transcript and the grounding listings travel as **one `input.json` in the object store** (the `draft_definition_key` precedent, §6.2 payload discipline); Temporal history carries only the key. What the activity returns is counters — `status`, `revision`, `open_items`, tokens, cost — never the composed definition, which reaches the client on `composer_done`.

**No `runs` row.** SSE reuses the §6.10 lifecycle stream keyed by a fresh `turn_id` and guarded by a Redis **workspace claim** (`claim`/`owner`, so a stream id cannot be probed across tenants), leaving the executions list clean and `TERMINAL_EVENTS` unchanged. The transcript is client-side and capped, passed up with each message — the flow draft is the artifact worth persisting, not the scaffolding that produced it.

**Draft-only writes.** No server path writes `flows.draft_definition` on the Composer's behalf. Edits apply **client-side** to the canvas draft as the turn streams, one agent turn being exactly one undo step; the user then saves and publishes through the unchanged §WS1 gates. This is what keeps the AI authoring path inside the same draft → test → gate → publish invariant as every other artifact (WS9), rather than beside it.

**Always-valid definitions.** A blocking-invalid op (unknown type, undeclared param, unknown or incompatible port, duplicate id, main-graph cycle, un-parseable Python) never enters the working copy, so `composer_done.definition` is structurally valid by construction and safe to apply unconditionally. Softer problems — an unresolved credential slot, a missing required param, a crew left lead-less — are **advisory**, landing in `open_items` rather than blocking the edit, because blocking them would make ordinary intermediate states ("replace the agent") impossible to express. The save-time validator remains the real gate.

**Credential boundary unchanged (§7).** Composer turns run on the worker under `PostgresModelResolver`, on the workspace's BYO model profiles; the FastAPI process makes no provider LLM calls and never sees keys. Zero profiles is a `409 no_model_profiles`, which the panel pre-empts with an empty state linking to `/models`. **Which model composes is the `composer` builtin collection's head** (§9 WS3): a turn that names no `model_profile_id` resolves that collection, then the workspace default, then any profile — a workspace with exactly one profile has usually never marked it default, and failing there would be pedantry. The panel's picker offers the collection as its blank option and names the model it currently resolves to, so reordering the collection changes what composes with nothing to re-select.

### 6.14 Failure taxonomy & the error boundary (normative)

*(Shipped 2026-08-03, `changes/2026-08-03-run-error-boundaries/`.)* Every run failure is **classified before it is shown to anyone**, because the first question a failed run has to answer is not "what broke" but **whose problem it is**. The motivating incident: an unapplied migration made every crew run fail with `column at.allow_autonomous does not exist` — retried to exhaustion, surfaced verbatim to the tenant, and indistinguishable in the log from a flow with a typo in it.

**The taxonomy** lives in `tamtree_kernel/errors.py` as a closed, **append-only** code set. Category is derived from the code's prefix, so a code a reader has never heard of still classifies — which is what lets the SDK add one without a frontend release:

| Category | Meaning | Codes (v1) | Retry | Tenant sees |
|---|---|---|---|---|
| `workflow` | tenant-authored definition is wrong, or their step failed on its own terms | `invalid_definition`, `missing_agent_root`, `crew_agent_missing`, `invalid_expression`, `step_failed`, `model_request_rejected` | never (`step_failed`: see below) | the worker's own domain sentence |
| `resource` | a referenced entity does not resolve, or a model provider refuses the workspace's credential or model | `agent_unresolvable`, `flow_unpublished`, `missing`, `model_access_denied`, `model_not_found` | never | the worker's own domain sentence |
| `platform` | **our** bug | `schema_drift`, `worker_misconfigured`, `unexpected` | never | a fixed apology + an `ERR-` reference |
| `transient` | infrastructure hiccup | `database`, `llm_provider`, `network` | yes, bounded | a fixed sentence + "re-running may succeed" |

Unclassified exceptions map to `platform.unexpected`, **non-retryable** — an unknown fault is ours by default, and repeating an operation nobody understands is how one bad deploy becomes an outage.

**Provider errors are translated at the model boundary, not classified here** (added 2026-11-04, `changes/2026-11-04-provider-error-reporting/`). A model provider refusing a call is almost never our fault: a wrong key, an IAM or Marketplace denial, a model the account has not enabled, a prompt past the context window. Left to the classifier it reached `platform.unexpected` (a provider 4xx is an `httpx.HTTPStatusError` that matches no transient marker), so the banner apologised for an outage that never happened and hid the one sentence that named the fix. The kernel cannot do better: it never imports LiteLLM (§20.2). So `tamtree_ai.models.provider_failure` does the translation, and `tamtree_ai.model_types.translating` wraps every model call that can fail a run (and the iteration of a streamed one) to raise it as a `TamtreeRunError`. The classifier already lets one of those win from anywhere in the chain, through LangGraph's and the cascade's wrapping. The HTTP status is read from the **innermost** response, because LiteLLM files a Bedrock 403 under `APIConnectionError` with a constant `status_code` of 500. 401/402/403 → `resource.model_access_denied`; 404 → `resource.model_not_found`; 400/413/422 → `workflow.model_request_rejected`; 408/429/5xx → `transient.llm_provider`. A short list of body markers breaks the tie when no status survives. The message is `"{Provider} refused model profile “{name}”: {sentence}"`, where the sentence is the provider's own, with URLs stripped and AWS account ids masked (LL6, the same reading "Test connection" shows). `transient.llm_provider` is still sanitized like every transient code (D-E3). The same reading tells the Router not to retry a refusal: before this, the incident's 403 went out three times. A guard test fails on any model call in `tamtree_ai` left outside `translating`. Our own refusals (`MissingCredentialError`, `AwsRoleCredentialError`) are left alone. Two consequences for the run: a pipeline step's envelope passes a node's `TamtreeRunError` through as classified, anchored to the step, and makes it non-retryable unless the code is `transient.*`. Before this, the envelope read it as an anonymous node error, retried it, and ended it `platform.unexpected`, which also hit an Agent step's `workflow.output_schema_mismatch`. A crew segment that fails `transient.llm_provider` takes `_SEGMENT_RETRY`'s three attempts, each resuming from the segment's last checkpoint (§6.4.1), so a retry repeats the failing call, not the turns already paid for. LiteLLM's own retries of a 429 or 5xx sit inside each attempt. That bound is deliberate and left as is. The failure also says where to go next. `RunError.model_profile`, which is optional and additive like `field` (`CONTRACTS_VERSION` unchanged), names the refused profile, and the run banner links to that profile, where Test connection reproduces the refusal and confirms the fix. When the refused call was a crew member's, `MemberEventMiddleware` puts the member's name first (`“Market Researcher” (crew member): …`), because a crew whose members use different profiles can fail partway through.

**`workflow.step_failed` is the one code that is classified without being made non-retryable** (added 2026-08-31, D16). It is what a node raises — as `StepExecutionError`, the mirror of `NodeConfigurationError` — when the step *ran* and went wrong on the tenant's own terms: a `KeyError` in a Code step, a raise inside a published App, an App returning something that is not a list of items. Blame and retryability are separate questions, and this is where they come apart. Blame is the tenant's, so the banner carries the node's sentence verbatim instead of the platform apology. Retryability is unchanged from what such a step has always had: the flow author's `retry_on_fail`/`max_retries` budget still applies, because the step boundary decides that from the exception type (`NodeConfigurationError | ExpressionError`) and `StepExecutionError` is deliberately not in that list. The taxonomy's own `retryable` flag stays `false` — only `transient` is ever true — exactly as it was when these failures classified as `platform.unexpected`.

**Plugin SDK 2.8.0: a node may say a retry won't help.** `StepExecutionError(message, *, retryable=True, code=None)`. Raised with `retryable=False`, the step boundary adds it to the non-retryable list and the step fails on its first attempt. It is still `workflow.step_failed`, with the same banner. The Cloud Function node raises it this way only when the function's envelope `error` **explicitly** sets `"retryable": false`. `EnvelopeError.retryable` defaults to false, but reading an unset field as "never retry" would silently take retries away from functions that relied on them. `code` is the function's own code for the failure. It is named in the sentence (`[check-failed]`), and it lands in the step's error bag as `reported_code`, with `retryable: "false"` when that applies. The run view uses those keys for its "a retry won't help" sentence.

**Step findings (2.8.0).** `ExecutionContext.report_findings(findings)` buffers `EnvelopeFinding`-shaped dicts (`level`, `message`, optional `check`, `path`, `at`). The engine drains them like `logs`, on success and on failure, through `capped_findings` (100, errors first, then a closing `info` count of the ones dropped) into `run_steps.findings` (nullable jsonb: `NULL` is never reported, `[]` is checked and found nothing). `/v1` returns them as `StepOut.findings`. A Cloud Function's envelope reply carries them as `findings`. The node validates each one on its own, and drops one that doesn't fit with a log line rather than failing the reply.

**Step output preview.** A succeeded step's row keeps a few fields of the first item it produced, in `run_steps.output_preview` (nullable jsonb, migration `1794600000`): the first item on `main`, else on the first port with items in name order; its `json` only; at most 8 fields, a string over 120 characters clipped with `…`, a larger value replaced by the truncation marker (`capped_output_preview`). The engine computes it from the output document already in memory, never by reading the store back. `NULL` is a step that produced nothing, a row still `running`, or a run recorded before it shipped. `/v1` returns it as `StepOut.output_preview` (and so `/api/runs/{id}/steps`); the run tree prints it as the step row's second line, in place of the node type's description.

It carries a second consequence, and it is the invariant three bullets below rather than a new rule: **tenant faults complete the workflow; only ours fail it.** These failures were `platform` and therefore re-raised, so every `KeyError` in a tenant's Code step counted toward the failed-workflow metric an operator alerts on. Classified as `workflow`, the workflow completes and says the run failed. The run row, the banner and the retry budget are unchanged; what changes is that the metric goes back to meaning what §6.14 says it means.

It exists because they did classify that way. A code-family node signalled "this ran and failed" with a bare `RuntimeError`, which the boundary cannot tell from a fault of ours, so it sanitized — and the run banner told the author *"An internal error occurred while running this workflow. This is not caused by your workflow configuration"* about a line they had written. The sentence the node wrote for them survived on the step row and nowhere else. A bare `RuntimeError` still means exactly that: a fault with no owner declared, sanitized, with an `ERR-` ref. Declaring the owner is the node's job.

The normative invariants, each with a test that fails if it stops holding:

- **No raw exception crosses an activity edge.** Every `@activity.defn` is wrapped by the `run_error_boundary`, enforced by a reflection test over the worker's own registration list. The boundary classifies, records, sanitizes, then re-raises as an `ApplicationError` carrying the taxonomy code — so `maximum_attempts` on a retry policy now means "how many times to repeat a `transient.*`", which is what those numbers always meant to say (§6.5).
- **Model-supplied identifiers are validated at the adapter, not classified at the boundary.** Any id an agent can author — the `run_pipeline` tool's `flow_id` above all — reaches a store adapter as free text, and a `uuid` column will reject it with a *driver* error (`asyncpg.DataError`) that carries no taxonomy code, so the boundary calls it `platform.unexpected` and fails the run. That is the wrong answer twice over: the condition is a `resource` miss, and the nesting design (§6.4) already specifies handing it back to the agent as a tool error rather than failing the run. Adapters therefore normalize malformed ids into their own "not found" answer — `resolve_published` returns `None`, `load` raises `LookupError` — **before** issuing SQL. The in-memory providers never had the fault (their lookups are dict reads), which is the tell: this is the Postgres adapter meeting the `FlowProvider` protocol, not an extra rule for callers. Regression: `packages/server/tests/test_flowprovider.py`.
- **No run ends non-terminal.** Both workflows carry a catch-all: whatever the failure, the run row reaches `failed` with a structured `{code, category, message, ref, node_id?}`. A dispatch that dies between committing a run row and starting its child terminalizes that row rather than leaving it `queued` forever.
- **Tenant faults complete the workflow; only ours fail it.** A `workflow`/`resource` failure returns a failed `RunOutput` — the workflow *completed*, it just says the run failed. `platform` and exhausted `transient` re-raise. Temporal's failed-workflow metric therefore stops being a mix of "someone typed an expression wrong" and "we are broken", and becomes a pure operator signal worth alerting on.
- **Capture once, then sanitize.** Before it hides anything, the boundary writes an `error_reports` row (D-E7) — exception class, full chain, traceback, run coordinates — keyed by an `ERR-` reference, one row **per attempt**. The tenant gets the reference; the operator gets the row. Nothing is traded away for not leaking it.
- **No internals leak.** For `platform`/`transient`, no tenant-reachable surface — `runs.error`, SSE, API responses, the run UI's DOM, Temporal failure payloads — carries a traceback, SQL text, or exception repr. `error_reports` has **no tenant RLS policy and no runtime-role grant**: the absence of a policy is the access control (§10.1), so the API cannot serve a traceback even by mistake.
- **One line per fault in the log.** A classified failure logs a single WARNING with `code`/`category`/`run_id`/`workspace_id` bound from a contextvar; the per-attempt traceback drops to DEBUG. An *unclassified* escape stays loud — it is the canary that the boundary missed something. `category=platform` is the greppable operator signal.
- **The worker refuses a schema it was not built for.** Boot compares `alembic_version` against the packaged head: fatal for the worker (a run against the wrong schema corrupts state), warning-only for the API (serving reads through a migration is the difference between a rolling deploy and an outage). Anything that prevents *concluding* drift — unreachable DB, multiple heads — warns rather than exits, because a guard that fails closed on its own uncertainty is worse than the drift. That branch is only safe while it stays rare: the check runs on the *runtime* role's connection, so `tamtree_app`/`tamtree_engine` hold `SELECT` on `alembic_version` (§10.1) — without it the guard warns on every boot and stops guarding anything. `TAMTREE_SKIP_SCHEMA_CHECK=1` overrides deliberately, and logs that it did.

**Reading a reference.** `tamtree errors show <ref>` prints the capture behind an `ERR-`; `tamtree errors list --workspace … --category platform --since 2h` triages. CLI rather than an HTTP endpoint: the rows carry tenant data, and shell access to the owner connection *is* the authorization. A deployment where everyone with UI access is an operator (dev box, single-tenant install) may set **`TAMTREE_SHOW_ERROR_DETAILS=1`**, which joins the capture onto the run detail behind a collapsed "Technical details" section. The flag does exactly one thing at boot — hand the request path the owner engine — so with it off, "the API cannot serve a traceback" is a property of the wiring, not of every route remembering not to.

*Validation:* run against a DB missing a migration → one WARNING with `code=platform.schema_drift`, no traceback at default level, **one** attempt; the worker keeps serving a concurrent healthy run; the run reaches `failed`; `runs.error` and the `run_failed` frame carry the same classified record; the run page shows the platform banner with no SQL in the DOM; `tamtree errors show` resolves the ref to the full chain.


### 6.15 Digest: collecting items across runs

A workflow can collect items from many runs and act on them once (one email per burst of comments). Two nodes, joined by a **digest name**: `tamtree.digest_add` (Add to Digest, an action) in the collecting flow, and `tamtree.digest_trigger` (Digest Trigger, `trigger_kind = 'digest'`) at the head of the consuming flow. Two flows, not one: the planner has no run boundary in the middle of a graph, and every trigger node in a flow runs on every run. *(Planning folder `2026-10-07-digest-and-workspace-store`; ADR on merge.)*

**Items are rows, not history.** Add to Digest inserts into `digest_items` (`workspace_id, digest_name, key_hash, key, payload ≤ 64 KB, source_ref, added_at, released_run_id, released_at`), then calls `signal_with_start` on a **`DigestWorkflow`** (`tamtree-runs`, `tq-io`) whose id is `digest-{workspace}-{digest_name}-{key_hash}`; `key_hash` is the sha256 of the key, truncated to 32 hex characters. The signal carries only `added_at`. Rows are keyed by **name, not trigger id**, because `register_flow_triggers` recreates trigger rows on every republish. `source_ref` (`{run}:{step}:{item index}`, unique per workspace) makes a retried step's insert a no-op. The node reaches the store through a first-party `ctx.digests` handle on the engine's node context, deliberately **not** on the plugin-SDK `ExecutionContext` Protocol.

**One workflow per key is the lock.** Temporal handles one workflow id at a time, so concurrent adds to a key cannot race. The loop reads the key's count and first/last times from the database (`digest_status`), then waits until `min(last + quiet, first + max_wait)`, until `count ≥ max_items`, or for a `release_now` signal (the editor's *Release now*); a new `item_added` restarts the wait. Settings are read from the **active** trigger row on every loop, so a republish changes them for the next item. Continue-As-New after 200 signals, carrying only the release counter. When nothing is waiting, the workflow ends; it exists only while items do.

**A release is a trigger fire** (`release_digest`, the `PollFireWorkflow` pattern). The trigger item `{key, items, count, firstAt, lastAt, truncated}` is written to the object store first; then **one transaction** inserts the `trigger_type='digest'` run row(s) and claims the rows with `UPDATE … WHERE released_run_id IS NULL`, raising (and rolling back) if any row was already claimed. Admission gates are `create_polled_run`'s, in the same order (budget, flow active, not a crew, P9.7 quota); a refusal claims nothing and the workflow retries after 60 s. A replayed release finds its runs by idempotency key `digest:{workflow_id}:{run_id}:{seq}:{index}` (the run id, because the next add after a key empties starts a new run under the same workflow id). More than `max_items` waiting takes the oldest `max_items`, sets `truncated`, and the next release starts at once. `fire_mode = per_key_item` starts one run per item, at most 25 per release.

**Lost signals and lifecycle.** An hourly `DigestSweepWorkflow` (`tamtree-system`) re-signals any key of an active digest whose oldest waiting item is older than `max_wait + 10 min`, and deletes released rows after 7 days. Activation refuses a digest name another active trigger holds (409) and caps a workspace at 50 digests; `max_wait ≥ quiet` is checked at save. **Deactivating keeps waiting rows**: the keys' workflows are cancelled after commit, and activation restarts one per waiting key after commit. Deleting the flow deletes its digests' waiting rows. The privacy erase deletes rows keyed by the subject's identities and rows released to the subject's runs.

**Surfaces.** `GET /api/digests` (the Add to Digest picker, viewer), `GET /api/triggers/{id}/digest` (waiting keys with count, first/last and release time, viewer), `POST /api/triggers/{id}/digest/release` (`release_now` to one key or all, editor, audited as `digest.release`).

---

## 7. Multi-Tenant SaaS Provisions (core, day one)

> **Requirement:** the core release is single-workspace by default, but the core must support multi-tenant SaaS later **without rewrite**. These provisions ship in core from the first migration; an application extension (§8) adds management, not mechanics.

| Provision | Implementation (core, v1) | SaaS activation (later) |
|-----------|---------------------------|--------------------------|
| Tenant key | `workspace_id` (FK to `workspaces`) on **every** row from migration 0001; core creates one default workspace at bootstrap | Create N workspaces; nothing changes |
| Row isolation | **Postgres RLS on from day one** (template §10.3); every request/activity DB session runs `SET LOCAL app.workspace_id = :id`; the runtime connects as a non-owner, `NOBYPASSRLS` role (`tamtree_app` for api/webhook, `tamtree_engine` for the worker), while only migrations + first-boot bootstrap use the owner/admin URL — so RLS actually enforces in deployment, not just in tests, and a boot guard refuses a superuser/`BYPASSRLS` runtime URL in prod | Already enforced — the non-owner path is exercised continuously in core |
| Identity | `users` ↔ `workspace_memberships` (many-to-many) + roles from day one; email/password + OIDC hook-point in core | SSO/SAML/SCIM via an application extension's `AuthProvider` (§8) |
| Access control | One permission catalogue; the four fixed roles are permission sets; one evaluator decides every `/api` and `/v1` request (**Access control** below) | Custom roles and per-project grants via an application extension's `AuthorizationPolicy` (§17.7) |
| Request context | `WorkspaceResolver` middleware (§17.7) resolves `{workspace_id, principal, scopes}` from session JWT or API key on every request — never implicit/global. Workers receive `workspace_id` in every activity input and set it on their DB sessions | Same middleware, JWT carries tenant claims |
| Secrets | **Envelope encryption**: instance root key (`TAMTREE_ROOT_KEY`) wraps per-workspace DEKs (`workspace_keys` table); credentials encrypted AES-256-GCM with the workspace DEK — the default `CredentialProvider` (§17.8) | Root key moves to KMS; Vault/External Secrets register via `tamtree.credential_providers`; per-tenant rotation already supported |
| Compute isolation | Shared Temporal task queues with worker-side per-workspace concurrency caps (§6.5); **per-workspace concurrent-run quota** checked at run creation against **Postgres** — `SELECT count(*) FROM runs WHERE workspace_id=:ws AND status IN ('running','awaiting_human')` (already indexed by workspace). An optional Redis counter may cache the hot path, corrected by a scheduled reconciliation sweep (tamtree-system) — a crashed worker must never leak the quota permanently (TD2); Redis is never system-of-record (§19.4). Per-API-key rate limits | Dedicated task-queue/namespace per tenant as a paid isolation tier |
| Vector/RAG isolation | `workspace_id` + RLS on `knowledge_bases`/`kb_documents`, `agent_memories`; every `VectorStoreAdapter` method and every `KnowledgeProvider` request **requires** `workspace_id` + `kb_id` (§17.5); tenant-leakage tests in both conformance suites | External vector stores partitioned per workspace (collection/namespace per tenant) |
| Storage | Object keys prefixed `ws/{workspace_id}/…`; Redis keys prefixed `ws:{workspace_id}:` where workspace-scoped | Per-tenant buckets if required |
| Cost & limits | `usage_ledger`, `budgets`, kill-switch keyed by workspace from day one | Metered billing reads the ledger directly |
| Control-plane seam | `/api/workspaces` provisioning API + **`EntitlementGate`** interface (§17.7; core default: everything allowed) | An application extension's control plane (billing, plans, org hierarchy) implements the gate |
| Privacy | GDPR erase spans runs, thread store, memories, KB chunks, feedback — per subject, per workspace | Same endpoint, per-tenant scope |
| Widgets | Signed visitor tokens + origin allowlists already scoped by workspace | No change |

**Access control (normative; authz-framework, [ADR 0027](adr/0027-authorization-grants.md)).** Every access decision is about a **permission** from one catalogue (`tamtree_server/permissions.py`, 34 names): the 14 `/v1` API-key scopes unchanged, plus finer studio permissions (`write:agents`, `enforce:policies`, `grant:admin`, `delete:workspace`, …). Each permission has a **kind**, `workspace` or `project`; a grant on a project confers only project-kind permissions. The four fixed roles are nested permission sets (viewer ⊆ editor ⊆ admin ⊆ owner); the role `none` holds none.

- **Grants come from one hook.** The `AuthorizationPolicy` hook (§17.7) returns a member's `Grants` (workspace-wide names plus per-project sets). The core's default, `RoleTablePolicy`, returns the role's set and never varies by project. The policy only supplies grants; the core evaluates them (`authz.Authz`), so a policy cannot build its own yes/no or list filter. A policy that raises fails the request with `503 authz_unavailable`.
- **One route table.** `ROUTE_TABLE` maps every `/api` route to a `Rule` (a permission, or `ANY_MEMBER`); every `/v1` route declares one scope. Both go through one `enforce`. A mounted `/api` route missing from the table is refused (default deny) and a CI bijection test keeps the two equal. A trusted extension adds permissions, rows and path parameters through `ApplicationExtension.authorization()` (§17.7), installed with `register_permissions` / `register_routes` before `freeze()`, which `create_app` calls before plugins load.
- **Keys.** A key's grants are its creator's *current* grants narrowed to its declared scopes; `admin` on a key means "everything the creator holds". A legacy key with no creator is not narrowed.
- **Handlers and the studio.** A rule finer than the route row is `authz.can(...)` / `authz.require(...)` in the handler. Outside `permissions.py`, `authz.py` and `key_scopes.py` no code decides from `ctx.role` or `ctx.scopes` (`test_no_role_decisions.py`). The session (`MeOut`) carries `permissions` and `resource_scoped`, and the studio decides its controls with `useCan(permission)`, never by comparing role names (an eslint rule).
- **Denials.** A target the principal cannot read answers 404; one they can read but not act on answers 403 with the permission named. Every denial is audited with the permission (SEC-H1, P9.5 sweep).

**Deliberately deferred (documented seams, no code):** schema-per-tenant / database-per-tenant options, per-tenant Temporal namespaces by default, regional data residency. The pooled-RLS model with opt-in dedicated compute covers the first years of a SaaS.

### 7.1 Security Hardening Specification (SEC controls — implementation-ready)

> **Writing contract for this section:** every control is **decision-complete** — algorithms, parameters, defaults, table changes, and env vars are fixed here so the implementing agent executes without making security decisions. Each control has an ***Accept*** line = the minimum test that proves it, in the same style as ROADMAP Build/Accept tasks; these Accept lines are required tests in §13 and part of the §19.5 verification protocol. The §19.3 decision-default ladder does **not** apply inside this section: if something here is ambiguous, stop and ask — never improvise a security choice. Controls are numbered `SEC-<domain><n>`; the sequencing table at the end maps each to its ROADMAP phase.

#### 7.1.A Identity, sessions, API keys

- **SEC-A1 — Password hashing.** Argon2id via `argon2-cffi` (MIT), parameters: memory 64 MiB, iterations 3, parallelism 4, salt 16 B, hash 32 B. Reject passwords > 1024 chars with `validation_error` (hash-DoS guard); minimum length 10. On successful login with an outdated-parameter hash, re-hash and update.
  *Accept:* stored hash string encodes the exact parameters; a 1 MB password is rejected before hashing (assert via timing).
- **SEC-A2 — Login throttling & enumeration resistance.** Sliding window per `(email, ip)`: after 10 failures in 15 min, respond `429 rate_limited` for that pair for 15 min. Unknown email and wrong password return the identical error body **and** both execute one Argon2id verification (dummy hash for unknown email) so timing is uniform. The counter may live in Redis (loss here is benign — consistent with the "never system-of-record" rule).
  *Accept:* response-body equality test; 11th attempt → 429; median response-time delta between unknown-email and wrong-password < 20 %.
- **SEC-A3 — Session hardening.** The `tamtree_session` JWT (§11.1): pin `alg=HS256`, reject any other `alg` including `none`; `TAMTREE_JWT_SECRET` must be ≥ 32 bytes — **refuse to boot in `TAMTREE_ENV=prod` if it (or `TAMTREE_ROOT_KEY`) is auto-generated or short**. Cookie flags: `HttpOnly; SameSite=Lax; Path=/; Secure` (Secure required in prod). `users.token_version int NOT NULL DEFAULT 1` (§10.2); the JWT carries `tv`; every request rejects `tv != users.token_version`; password change and "log out everywhere" increment it (single-column revocation — no session table needed).
  *Accept:* tampered-alg and stale-`tv` tokens → 401; prod boot with dev secrets exits non-zero with a clear message.
- **SEC-A4 — CSRF.** All state-changing `/api/*` requests require header `X-Tamtree-Client: studio` (any constant value; presence forces a CORS preflight, which SameSite=Lax + a locked CORS origin then protects). CORS on `/api` allows only the `TAMTREE_PUBLIC_URL` origin; `/v1` is header-auth-only (no cookies accepted) so it needs no CSRF defense — enforce that: `/v1` handlers must ignore cookies entirely.
  *Accept:* state-changing `/api` POST without the header → 403; cookie-authenticated request to `/v1` → 401.
- **SEC-A5 — API-key verification & scope default-deny.** Lookup by `prefix`, then compare via `hmac.compare_digest` on the SHA-256 digest. Plaintext key is returned exactly once at creation. Revocation takes effect ≤ 60 s (if a verification cache exists, bust it on revoke). `last_used_at` writes throttled to once/minute per key. Every `/v1` route **must declare** a required scope in its decorator; a route with no declaration fails a CI collection test (default-deny, not default-allow).
  *Accept:* authz-matrix test enumerates all `/v1` routes and asserts each declares a scope; revoked key rejected within the window.

#### 7.1.B Secrets & cryptography

- **SEC-B1 — AEAD discipline.** Credential encryption: AES-256-GCM, fresh random 12-byte nonce per encryption, stored as `version ‖ nonce ‖ ciphertext ‖ tag` (a leading 1-byte version prefixes the blob). **AAD = `"{workspace_id}:{credential_id}"`** — binds ciphertext to its row so a ciphertext copied across rows or tenants fails authentication even with the same DEK. Version `0x02` is AAD-bound; `0x01` is the pre-AAD AAD-less layout, still openable so a `rotate-dek` pass upgrades rows to `0x02` in place with no separate migration. The DEK-wrap seal in `workspace_keys` stays AAD-less (`0x01`) — it is keyed by the root key and has no row identity to bind. Every reader of the `credentials` table passes the AAD, model-provider credentials included (they share that table via `model_profiles.credential_id`).
  *Accept:* decrypting a ciphertext with a different credential's AAD raises; a legacy `0x01` blob still opens; `rotate-dek` upgrades a row to `0x02`; nonce uniqueness property test over 10⁵ encryptions.
- **SEC-B2 — Key rotation (runbook + code).** Root rotation: operator sets new `TAMTREE_ROOT_KEY` + old key in `TAMTREE_ROOT_KEY_PREVIOUS`; `tamtree keys rotate-root` re-wraps every workspace DEK to the new root (bumping `workspace_keys.root_key_version`), then the previous var is removed. DEK rotation: `tamtree keys rotate-dek --workspace <id>` runs a tamtree-system workflow that decrypt-re-encrypts that workspace's credentials in batches of 100 under a new DEK (old DEK row kept `active=false` until completion — crash-safe).
  *Accept:* rotation round-trip test (encrypt → rotate root → rotate DEK → decrypt); kill the DEK-rotation workflow mid-batch, resume, assert no credential is lost or double-encrypted.
- **SEC-B3 — Secret redaction as a mechanism, not a rule.** Each activity's `RuntimeContext` holds a per-invocation `RedactionSet` of every credential value decrypted during that activity; one `redact(text) -> text` function replaces occurrences (and their base64/URL-encoded forms) with `***`. It is applied at the **three choke points**: structured-log formatter, run-event publisher (§6.10), and `run_steps`/object-store persistence. Credentials must never enter expression scope — `$env()` stays the only channel and only via `TAMTREE_EXPR_ENV_ALLOWLIST`.
  *Accept:* plant a credential value in a tool's output and in a raised exception; assert it appears in none of: logs, SSE stream, `run_steps`, object store (extends the §13 redaction test to all three choke points).

#### 7.1.C Server-side request forgery (SSRF) — egress policy

Six features fetch user-supplied URLs from inside the deployment (HTTP Request node, declarative connectors, MCP client, `url` KnowledgeSource, template import-from-URL, webhook test-fire). Without an egress policy any of them can read cloud metadata (`169.254.169.254`), Redis, or Temporal.

- **SEC-C1 — One `SafeHttpClient` for all user-supplied URLs** (lives in `packages/kernel`, replaces raw `httpx` at the `ctx.http()` seam (§17.3) so the OCP rules carry it everywhere). Pipeline per request: scheme must be `http/https` → resolve DNS → reject if any resolved IP is loopback, RFC1918, link-local (`169.254.0.0/16`, `fe80::/10`), CGNAT (`100.64.0.0/10`), ULA (`fc00::/7`), multicast, or unspecified → **connect to the vetted IP directly** (pin the resolution; defeats DNS rebinding) → re-run the full check on every redirect hop (max 5) → enforce per-request timeout (default 30 s) and max response size (default 25 MB, streamed check). Config: `TAMTREE_EGRESS_BLOCK_PRIVATE` — default `true` when `TAMTREE_ENV=prod`, `false` in dev/Compose (self-hosters legitimately call private services; the SaaS must not).
  - **The one user-URL egress that cannot pass through this client is `git`** — a subprocess makes the request, not `httpx` — so the skills `git` source carries the equivalents itself (`tamtree_kernel.git_auth`, `CONTRACTS_VERSION` 1.25.0): `https://` remotes only; a URL carrying its own `token@` refused rather than redacted; a **stored credential sent only to an allowlisted host** (`TAMTREE_SKILL_CREDENTIAL_HOSTS`, defaulting to github.com/gitlab.com/bitbucket.org — without it an editor could read any `basic_auth` secret in the workspace by importing from a host they run, against a credentials API that deliberately never returns `data`); a binding accepted **only for a `basic_auth` credential and only on the `git` source**, checked server-side before the secret is decrypted — git over https *is* basic auth and the env builder types nothing, so any other type carrying `username`/`password` (`postgres`) would otherwise have its plaintext sent to the repository host; the `Authorization` header **scoped to the repository's own origin** (`http.https://host/.extraHeader`) so a cross-host redirect cannot replay it; and the secret reaching git through `GIT_CONFIG_COUNT`/`KEY_n`/`VALUE_n` in the subprocess **environment**, never argv, where `/proc/*/cmdline` is world-readable. Residual and accepted: same-user `/proc/<pid>/environ`, the tradeoff `actions/checkout` makes. Git older than 2.31 ignores those variables instead of erroring, so a credentialed fetch on such an instance is **refused**, never silently degraded to an anonymous one.
  *Accept:* table-driven test: `http://169.254.169.254/`, `http://localhost:6379`, decimal-IP (`http://2130706433/`), and a rebinding double-resolve mock all rejected in prod mode; redirect from public → private host rejected at the hop.
- **SEC-C2 — Tool egress allowlists enforced at the client.** `tools.egress_allowlist` (§10.2) is evaluated inside `SafeHttpClient` as case-insensitive host-suffix match on the **resolved request host per hop** — never as a substring match on the URL string.
  *Accept:* `evil.com/?u=api.slack.com` blocked for an allowlist of `api.slack.com`; redirect from an allowed host to a non-allowed host blocked.
- **SEC-C3 — Honest limits (normative statement).** A Code node with `allow_network=true` on the subprocess runtime has raw sockets — `SafeHttpClient` cannot mediate it. On Compose, `allow_network=true` code is workspace-trust-level; network-restricted hostile code requires the **App Runtime driver** — default-deny NetworkPolicy plus the workspace's egress allowlist enforced in the pod's sidecar, where raw sockets are actually mediated (D16, §17.6; SEC-D3). No fake assurance.

#### 7.1.D Sandbox & container hardening

- **SEC-D1 — `SubprocessToolRuntime` exact spec** (tightens §17.6/§6.6): execute as a dedicated non-root UID; environment cleared to `PATH` plus explicitly passed vars only; CWD = fresh per-invocation temp dir, deleted after; rlimits — `RLIMIT_AS` = `memory_mb`, `RLIMIT_CPU` = `timeout_s`, `RLIMIT_NPROC` = 64, `RLIMIT_FSIZE` = 64 MB, `RLIMIT_NOFILE` = 256; own process group, killed as a group at `timeout_s`+2 s grace; stdin/stdout JSON capped at 10 MB each (over-cap = node error, not truncation); network off via `unshare(CLONE_NEWNET)` where the platform supports it (Linux), with a logged warning where it doesn't (macOS dev) — `lo` brought **up** inside that namespace, so a tool may reach itself over `127.0.0.1` and nothing else; all of it applied **after `exec` by a shim, never in a `preexec_fn`** — the fork one of those forces aborts the child in any process holding gRPC channels (§7.1.D).
  *Accept:* fork-bomb, 2× memory balloon, `socket.connect` with network off, and 100 MB stdout each fail cleanly with the mapped node error; temp dir absent post-run.
- **SEC-D2 — Container posture.** Helm `securityContext` on every Tamtree pod: `runAsNonRoot: true`, `readOnlyRootFilesystem: true` (writable `emptyDir` mounts for `/tmp` and the sandbox work dir), `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`. Compose images: `USER tamtree` non-root. Trivy already gates images (WS8) — add a CI check that the Helm chart renders these fields (schema test, not review).
  *Accept:* `helm template` snapshot test asserts the securityContext on all Deployments; container starts and runs a flow as non-root.
- **SEC-D3 — Trust-boundary gate (normative).** The subprocess sandbox is defense-in-depth *within* a workspace trust boundary, not hostile-tenant isolation. Rule: **a hosted multi-tenant offering must not enable Code nodes or `allow_network` tools on `SubprocessToolRuntime`** — those require the K8s per-tool pod profile (gVisor + default-deny NetworkPolicy, §17.6). Wired into `EntitlementGate` (§17.7) so the SaaS control plane enforces it as config, not memory: `check_compute_entitlements` consults the gate at every admission that reaches the shared runtime — `stage_publish` (covers all published-version runs) and the studio draft test-run (the one path that bypasses publish) — checking `code_node` for any Code node and `network_egress` for a network-enabled one.
  **Lift condition (normative, D16 — added v1.7).** The prohibition binds the **driver**, not the tier: it is a statement about `SubprocessToolRuntime`, and it lifts for a hosted multi-tenant workspace when — and only when — all three hold: (a) the workspace's `app_runtime` entitlement is on; (b) a `GrpcWorkspaceRuntime` is provisioned for it and its health check reports a `contract_version` the client knows (§17.6); (c) that runtime meets the isolation floor — gVisor `runtimeClass`, default-deny ingress **and** egress NetworkPolicy, per-workspace scoped Secret, no platform credentials in the pod. The check is **per workspace and re-evaluated at admission**, never cached per deployment: a workspace whose runtime goes unhealthy loses `code_node`/`network_egress` again and its runs fail closed — **the one outcome that is never permitted is a silent fall back to `SubprocessToolRuntime`**, which is the entire point of the control. Self-host is unchanged: without a provisioned runtime SEC-D1 remains the boundary, and the admin surface must state which tier is active.
  *Accept:* with a stub gate forbidding `code_node`, publishing or test-running a flow with a Code node is refused (`403 entitlement_denied`) and leaves an `entitlement.denied` audit row; the same flow succeeds under the core `AllowAllEntitlementGate`; a network-enabled Code node gates independently on `network_egress`.
  *Accept (lift):* a workspace with `app_runtime` on but no healthy runtime is refused `code_node` and dispatches to no driver at all (assert `SubprocessToolRuntime.execute` is never called); with the runtime healthy the same flow admits and dispatches through `GrpcWorkspaceRuntime`; marking the runtime unhealthy refuses the next admission without touching in-flight work.
  **The floor is an entitlement condition, not a health condition (normative, added 2026-08-30).** A runtime below the floor is *not* unhealthy: on a cluster whose operator has declared it single-tenant it is precisely the runtime they asked for. `TAMTREE_APP_RUNTIME_RUNTIME_CLASS` (default `gvisor`) is installed into **both** the workspace-runtime chart and every App chart, from one value — two settings for one kernel boundary is how the two halves come to disagree about it — and emptying it makes both omit `runtimeClassName`. The consequences are then fixed and automatic: the agents report `runtime_class: ""`, condition (c) fails, and **every** workspace on that deployment is refused `code_node` and `network_egress`, permanently and visibly, with the reason naming the shortfall. What the reconciler still treats as *unhealthy* is a pod reporting a posture **other than the one this deployment installed** — a deployment that asked for `gvisor` and got a pod on the host kernel has had its boundary removed by the cluster, which is the failure this tier exists to notice. Consequently a below-floor deployment may still run **published Apps**: an App is scanned and digest-pinned into a pod installed from that same setting, so it can never have a weaker posture than the workspace runtime beside it. It is **not** admin-deployed — publishing is `_EDITOR` on `/api` and `publish:app` on `/v1` — so on a below-floor deployment "no `code_node`" does not mean "no editor-authored code": the floor gates the Code node, not tenant code in general, and an operator who needs Apps confined too restores the runtime class, which puts both back above the floor (D16-L1, corrected 2026-10-01) — **and that is verified on the hop rather than assumed** (normative, added 2026-08-30): before forwarding an execution the workspace pod reads the App pod's `IsolationReport` and refuses one weaker than its own, so a cluster that dropped the RuntimeClass under a pod costs that App its steps rather than its boundary. The comparison is one-directional — a *more* confined App pod is not a fault — and it does not re-impose a kernel floor on a deployment that has emptied the setting, only the three elements no operator can override. The same deployment already runs Code nodes on the host kernel through `SubprocessToolRuntime` — refusing the App while permitting that would be a boundary drawn in the wrong place. On a genuinely multi-tenant deployment emptying the setting removes the kernel boundary *between tenants' App pods*, which is why it is a deliberate operator declaration with a safe default and never a fallback the platform reaches for on its own.
  *Accept (floor vs health):* with `TAMTREE_APP_RUNTIME_RUNTIME_CLASS=""` a runtime whose agent reports `runtime_class: ""` reaches `ready`, its App steps dispatch, and `evaluate_lift` still refuses `code_node` naming the runtimeClass; with the setting at `gvisor` the same report is `unhealthy` and nothing dispatches; the `app_runtime.code_admitted` audit row is written for neither.

#### 7.1.E Ingress, widgets, and content safety

- **SEC-E1 — Request limits (global defaults).** Body ≤ 10 MB (`413`); JSON nesting depth ≤ 64; `?limit=` pagination cap 200; KB document upload ≤ 100 MB/file; webhook body limit configurable per trigger (default 10 MB). All limits in the §18.1 table as `TAMTREE_MAX_*` vars.
  *Accept:* boundary tests at each limit ± 1.
- **SEC-E2 — Rate limits on unauthenticated surfaces.** `/api/login` 10/min/IP; `POST /v1/widgets/{id}/session` 30/min/IP; `POST /webhook/{path}` default 300/min/path (per-trigger override). Token-bucket in Redis; on Redis unavailability **fail open and log** (availability over strictness for core ingress — consistent with TD2 since nothing is lost but throttling).
  *Accept:* limit trips at N+1 with `429 rate_limited` envelope; Redis-down chaos test still serves requests.
- **SEC-E3 — Webhook path entropy + signatures.** Default generated paths are `whk_` + 24 random base62 chars (≈ 143 bits); custom paths allowed with a UI warning below 16 chars. Optional per-trigger inbound signature verification config `{header, secret_ref, algo: hmac-sha256, timestamp_tolerance_s: 300}` — timing-safe compare, reject stale timestamps (replay window).
  *Accept:* signature mismatch and stale timestamp → 401 without starting a run; valid signature runs.
- **SEC-E4 — Widget token & content hardening.** Visitor JWTs (WS6) add `iss: tamtree`, `aud: widget`, and an `origin` claim; the SSE/message endpoints re-validate the request `Origin` against the claim on every connect, not only at mint. Rotation: when a presented token is past 50 % TTL, the response includes a fresh one (rolling 7-day sessions without long-lived static tokens). Chat markdown rendering: allowlist sanitizer, raw HTML off, `javascript:`/`data:` URLs stripped — in **both** the widget and the studio chat panel (same renderer package).
  *Accept:* token minted for origin A replayed from origin B → 403; `<img onerror>`/`javascript:` payloads render inert in Playwright for widget and studio.
- **SEC-E5 — Object-store content is never rendered inline (stored-XSS).** Any user-supplied binary served back (widget uploads, binary refs) is delivered with `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, and the stored MIME type — never `text/html`, never inline on the app origin.
  *Accept:* upload an `.html` file through the widget; fetching its ref returns attachment disposition and non-HTML content type.
- **SEC-E6 — Security headers.** Studio + API responses: `Strict-Transport-Security` (prod), `X-Content-Type-Options: nosniff`, and CSP for the SPA: `default-src 'self'; connect-src 'self'; frame-ancestors 'none'; object-src 'none'` (no `unsafe-inline` scripts — Vite builds comply). Widget script is exempt (it runs on customer origins by design).
  *Accept:* header snapshot test on `/` and `/api/*`; SPA loads under the CSP in Playwright with zero violations.
- **SEC-E7 — Ingress-filter sandbox (Triggers v1.1 TR10b).** A trigger's optional per-item `filter` is a §6.7 boolean expression run against **untrusted** external items at ingress (webhook request / poll feed item). It evaluates in an **item-only scope** — `$json` is the item and nothing else is bound, so `$node(...)` and any cross-item or cross-tenant reference resolve to nothing — through the same allowlist-walked evaluator every expression uses (no `__import__`, `eval`, `open`, dunder traversal). It **fails open**: an expression error passes the item and records a sanitized message on `trigger_state.last_error`, never silently discarding a tenant's events, and the error text carries no URL, secret or item payload. **Budgets (H1, 2026-09-30):** the evaluator refuses, before computing, an expression over 500 AST nodes and any `**`/`*`/`+`/`round`/`str.replace` whose result would exceed 100,000 bits or 1,000,000 elements; the webhook runs the filter off the event loop under a 2 s deadline, and a filter that **times out fails closed** (the delivery is dropped as filtered) — the one exception to fail-open, because a payload that makes the filter slow must not also get past it.
  *Accept:* a filter referencing `$node` or attempting sandbox escape is refused by the evaluator and recorded, not resolved; a raising filter fires the item (fail-open) with a recorded error; the scope test asserts the item-only binding.

#### 7.1.F AI-surface security (tools, prompts, MCP)

- **SEC-F1 — Tool-argument schema validation.** Every model-emitted tool call is validated against the tool's JSON schema **before** `ToolRuntime.execute()`; failures return a structured tool-error message to the model (it can retry) and never execute.
  *Accept:* FakeModel emits malformed args; assert no `ToolRuntime.execute` call and a schema-error observation in the trace.
- **SEC-F2 — Untrusted-content demarcation in prompt assembly.** WS3's deterministic assembly wraps the three untrusted slots — retrieved chunks (⑥), tool observations, end-user input (⑧) — in fixed sentinel delimiters with one fixed system-prompt line stating content inside is data, not instructions. Documented honestly as *mitigation*; the enforcement backstops are SEC-F3 and the injection guardrail.
  *Accept:* byte-identical-prompt unit test (WS3) updated with delimiters; injection-corpus eval shows the wrapped variant strictly reduces successful instruction-following from chunk content vs. unwrapped baseline.
- **SEC-F3 — Channel trust levels gate side effects.** Specified in §6.8 (untrusted-channel runs default to HiL approval for side-effecting tools; per-tool audited `allow_autonomous` opt-out).
  *Accept:* see §6.8 validation.
- **SEC-F4 — MCP supply-chain controls.** Registering an external MCP server: `write:tools` only (admin and owner by default); HTTPS with certificate verification (no insecure flag exists); the registered tool list is snapshotted, and on re-sync any changed tool name/description/schema is flagged for re-approval before use (rug-pull detection); MCP tools default `side_effecting=true` until an admin marks them read-only. The snapshot also captures the four MCP annotation hints (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`), normalized, with malformed input dropped rather than trusted (`tools.annotations`, migration 0071) — a server flipping `readOnlyHint` between syncs trips the same rug-pull detection as a changed description. These hints are advisory only: they sort and pre-select a human's review of gated tools (the MCP server detail page's bulk-triage action marks the declared-read-only subset, behind a dialog stating the claim is unverified) and **never auto-downgrade** a tool's `side_effecting` flag — there is deliberately no setting that would let them.
  *Accept:* description-drift test — mutate the mock MCP server's tool description, assert the tool is suspended pending re-approval; plaintext `http://` registration rejected; a server that flips `readOnlyHint` on re-sync also suspends the affected tool.
- **SEC-F5 — Scanning covers all imported prompt-bearing content.** The WS3 quarantine scanner runs not only on skills but on **template-imported** agent instructions, policy documents, and flow node parameters of prompt type (the import pipeline §17.9 already flags Code nodes; extend the same pass).
  *Accept:* template with an injection payload in an agent instruction imports with that agent quarantined-equivalent (draft flagged, cannot publish until reviewed).

#### 7.1.G Plugins & supply chain

- **SEC-G1 — Honest plugin trust model + boot allowlist.** In-process Python plugins cannot be sandboxed — the §17.8 capability manifest is a *declaration*, enforceable only at install/boot time, and the doc says so plainly. Real controls: plugins load **only** from packages installed in the image/venv at boot (no runtime install/upload API in v1); optional `TAMTREE_PLUGINS_ALLOWED` (comma-separated names) — when set, the registry refuses anything not listed; the boot-time plugin inventory (name, version, manifest hash) is written to the audit log. **Cloud corollary (R1):** because in-process plugins can't be sandboxed, they are a **self-host / verified-image (R7)** mechanism only — *tenant-authored code never executes in-process in a shared service*. What runs where per customization-ladder rung, and the official Cloud custom-code surfaces (code nodes, tenant-hosted MCP servers, and later `ToolRuntime`-managed tools / per-tenant pools), are set out in [Cloud extensibility: what runs where](developer-guide/package/what-runs-where.md).
  *Accept:* unexpected plugin with allowlist set → refused at boot with a clear error; plugin inventory appears in `audit_log` after boot.
- **SEC-G2 — CI security gates** (extends WS8 CI): `gitleaks` (secret scan, fails on hit), `bandit` + `semgrep` with a curated ruleset (fail on high), `pip-audit` + `pnpm audit` (fail on high/critical **with a known fix**), SBOM via `syft` attached to every release artifact. Image signing (cosign) explicitly deferred to v1.1.
  *Accept:* each gate demonstrably fails on an injected violation in a scratch branch (same pattern as P0.8's license-audit acceptance).

#### 7.1.H Audit & transport

- **SEC-H1 — Audit minimum event set + append-only enforcement.** Beyond WS7's config mutations: login success/failure, logout, password change, API-key create/revoke, credential create/update/delete **and decrypt-access** (keyed by `run_id`, so credential use is traceable to a run), role/membership changes, mandatory-policy changes, publish/rollback, template import, boot plugin inventory (SEC-G1), budget kill-switch trips, GDPR erase. Enforcement: the `tamtree_app` DB role gets `INSERT` + `SELECT` only on `audit_log` — no `UPDATE`/`DELETE` grants (immutability by grant, matching the RLS-by-construction philosophy).
  *Accept:* `UPDATE audit_log` as `tamtree_app` fails at the DB layer; each listed event produces exactly one entry in an integration sweep.
- **SEC-H2 — Error & log hygiene.** Prod (`TAMTREE_ENV=prod`) error envelopes never contain stack traces, SQL, or file paths — `internal 500` carries only a `request_id`, which also appears in every structured log line for correlation.
  *Accept:* forced unhandled exception in prod mode returns the bare envelope; the paired log line carries the trace + matching `request_id`.
- **SEC-H3 — Transport requirements (documented, checked where possible).** Helm: TLS at ingress required (no plaintext example values). BYO endpoints (§4 table): document `sslmode=require` for Postgres, `rediss://` + AUTH for Redis, and Temporal TLS/mTLS options; startup logs a **warning** when any prod-mode backing connection is plaintext (warn, don't refuse — self-hosted private networks are legitimate).
  *Accept:* prod boot against plaintext PG logs the warning; Helm chart lint rejects a values file with TLS disabled at ingress.

#### 7.1.I Sequencing for the executor (implementation steps)

Each control becomes a Build/Accept task in its ROADMAP phase:

| Phase | Controls |
|---|---|
| P0 (contracts/CI) | SEC-G2, SEC-B1, the prod boot-refusal checks from SEC-A3, SEC-H2 |
| P1 (execution core) | SEC-C1, SEC-C2, SEC-D1, SEC-B3, SEC-E1 |
| P2 (editor/auth) | SEC-A1–A5, SEC-E6 |
| P3 (triggers) | SEC-E2, SEC-E3 |
| P4 (AI core) | SEC-F1, SEC-F2, SEC-F3 |
| P5 (connectors/MCP) | SEC-F4 |
| P6–P7 (knowledge/trust) | SEC-F5, SEC-B2 |
| P8 (widgets) | SEC-E4, SEC-E5 |
| P9–P10 (platform/deploy) | SEC-G1, SEC-H1, SEC-H3, SEC-D2, SEC-D3 |

---

## 8. Core Boundary

The core (`packages/`) is a **complete, self-hostable product on its own**: engine, editor, crews/AI, skills, knowledge/RAG, guardrails, eval suites + gates, widgets, connectors + SDK, REST API, roles and permissions, audit log, and the **multi-tenant data model & enforcement** (RLS, quotas, envelope encryption). Nothing it needs to run lives anywhere else.

| | Rule |
|---|---|
| Mechanism | The core defines hook interfaces (§17.7): `AuthProvider`, `WorkspaceResolver`, `EntitlementGate`, `AuditSink`, `AuthorizationPolicy`, each with an open default. Code that ships apart from the core fills them through **at most one application extension**, found through the `tamtree.application` entry-point group (§17.7). |
| Boundary enforcement | The core never imports, names or points at an application extension: import-linter forbids the import, and `scripts/check_edition_boundary.py` fails CI on any name, path or package of one, and on any reference to a particular hosted deployment of Tamtree. An install with no extension is the normal, fully supported build. |
| License | The core is **FSL-1.1-ALv2** ([ADR 0030](adr/0030-fsl-core-apache-perimeter.md)): anyone may install, modify and run it, including commercially; nobody may offer it, or a fork, as a competing product or service; each release becomes Apache-2.0 two years after it is published (release log in `RELEASING.md`). A **perimeter** is Apache-2.0 from the start, each folder with its own `LICENSE` and `NOTICE`: `packages/plugin-sdk`, `packages/widget`, `clients/python`, `clients/typescript`, `examples/`, `plugins/`, `schemas/`. `packages/exec` is core, under FSL, although it ships as a public wheel. `scripts/audit_licenses.py` fails CI on any manifest or `LICENSE` file that does not match its folder. The name and logo are trademarks, independent of any code license. |
| Wording | The core is not open source in the OSI sense and is never called that: say *fair source*, *source-available* or *free to self-host*. The perimeter may be called open source. |

---

## 9. Component Specifications

### WS1 — Engine (`packages/engine`)
Graph model — the canonical **`FlowDefinition`** schema (§17.10; node instances, connections, stored execution order, JSONB) + validation (topology, cycles, port types) · items data model (§17.1) · expression sandbox (§6.7) · `PipelineWorkflow`/`CrewWorkflow` + activity catalog (§6.3–6.5) · partial execution + pinned data (editor "run from node X": pinned upstream outputs stored on the draft, injected as pre-completed `StepResult`s; an upstream step with no pin runs first, walking back until a pin or the trigger; since Step Workbench, scoped runs, mocks, a past run's outputs and the side-effect guard, §6.2.1) · `conversations` index + thread routing (§6.9) · versioning: `flows.draft_definition` is mutable; **publish** copies it into an immutable `flow_versions` row and moves `active_version_id` (promotion gate checked here, WS4); runs pin `{flow_id, flow_version}`.

### WS2 — Connectors & tools (`packages/nodes`, `packages/kernel`)
Two authoring styles: **programmatic** (Python class implementing `execute(ctx) -> outputs`) — the v1.0 path used by all launch connectors — and **declarative** (`HttpOperationSpec` → generic HTTP executor: URL/method/query/body templates with `{param.x}` / `{credential.y}` placeholders, auth injection, pagination, record extraction, per-item execution) — **the spec and its executor now ship (§17.3)**, pulled forward from v1.1 because a declarative extension is the only kind a Cloud tenant can install (§17.8), so OC3 stopped being an authoring convenience and became the Cloud extension path. The ~10 launch connectors remain programmatic; declarative nodes now reach the *palette* too (H6 — a workspace's `Node`-family rows appear there and execute through the same generic runtime), so the tier serves knowledge sources, canvas nodes and polling triggers (H8) rather than only ingest. Manifests (§17.2) drive the editor param panel. Credential types: API key/basic/bearer/**OAuth2** (managed redirect + auto-refresh + mock-IdP tests; a single instance-wide callback path `/api/oauth/callback`, with the credential recovered from the in-flight `state` — vendors like LinkedIn and Google require the redirect URL to be pre-registered, so a per-credential one could not be. `/api/oauth/callback/{credential_id}` stays as an alias for flows authorized before that changed). `NodeTestKit`: in-process harness with recorded request/response cassettes — a connector contract test is ~10 lines. **MCP client** (external MCP servers registered by URL in `mcp_servers`; their tools appear in the agent tool picker; registration controls + rug-pull detection per SEC-F4, §7.1) and **MCP server** at `/v1/mcp` (Tamtree MCP, 2026-10-29: an authoring and workspace-management surface — catalog, drafts, validate, dry-run test, runs, skills, credential setup links, settings, keys — where every tool is the in-process twin of one `/v1` route with the same scope and audit (`surface: mcp`), the tool list is filtered to the key's scopes, `admin` keys and foreign browser `Origin`s are refused, no tool decides an approval or touches a secret; plus the original one-tool-per-published-flow surface for keys with `mcp_flow_tools`). A server's credential link is `ON DELETE SET NULL` **by design** — deleting a credential degrades the server to unauthenticated rather than cascading it away — so `mcp_servers.expects_auth` carries the one bit that distinguishes a genuinely public server from one that *lost* its credential: it flips true when a credential is attached and false only on a deliberate unlink, leaving a deleted credential detectable rather than silently reported as "public" (migration 0070; `changes/2026-08-02-mcp-credential-linking/`). Community nodes as pip packages via `tamtree.nodes` entry points with a `tamtree-plugin.toml` manifest (§17.8).

**The built-in palette (40 nodes, normative catalogue).** Ordered by the nine first-party categories of `CATEGORY_ORDER` (`packages/frontend/src/editor/palette-mode.ts`) — a learner's ladder (*what starts a flow → what does the work → how it branches → how it ships*), deliberately not alphabetical. Categories not named there — plugin and declarative-extension nodes — append afterwards in alphabetical order, so a third-party category can never displace a core section.

| Category | Nodes |
|---|---|
| **Triggers** | Manual Trigger, Webhook Trigger, Schedule Trigger, Poll for new data, Sub-workflow Trigger, Error Trigger |
| **AI** | *(reserved slot — agent composition currently surfaces as `Crew` under Flow plus the `ai_*` sub-node ports of §17.2; no first-party node declares this category yet)* |
| **Knowledge** | Search Knowledge |
| **Logic** | If, Switch, Merge, Filter, Wait, No Operation |
| **Data** | Set Fields, Set Variable, Split Out, Aggregate, Sort |
| **Human** | Approval, Check |
| **Connectors** | Slack — Post message, Gmail — Send email, Google Sheets — Append row, GitHub — Create issue, Postgres — Run query, Telegram — Send message, Notion — Create page, S3 — Get object / Put object / List objects |
| **Files & media** | Save Asset, Load Asset, List Assets, Media |
| **Flow** | Code, HTTP Request, Crew, Loop, Run Sub-workflow, Respond to Webhook |

The launch utility set was completed and the palette re-taxonomised by the **workflow-nodes** subproject (phases 1–7, merged `e64846a`, `archive/05-2026-07-28-workflow-nodes/`), which added **Split Out, Aggregate, Sort** (data shaping), **Loop** (for-each batching and do-while over a body sub-flow), **Approval** (a human gate inside a pipeline), **Check** (the trust layer reachable from a pipeline), **Search Knowledge** (retrieval without a crew), **Set Variable** (`$vars`, §6.7), **Respond to Webhook**, and `Wait` **mode: `until`** — and emptied the former ~20-item `Core` bucket into the nine categories above. **`CONTRACTS_VERSION` 1.13.0 → 1.15.0; no migration at any phase.**

### WS3 — AI & personalization (`packages/ai`)

- **Model layer:** `model_profiles` (LiteLLM Router built from DB; API + local models identical to flows), each carrying a `modality` (`chat | embedding | rerank`) and at most one workspace default, which **must be a chat profile** — the default is what every caller falls back to when it names none, and it carries no modality of its own, so an embedding profile sitting there means embedding models answering chat calls and chat models answering embedding ones. **Model collections** (`model_collections`, migration `1787097106`) are the routing unit: a user-named, ordered list of profiles where **position 0 is the collection's default** and the rest are failover, tried in order — one truth, not a second `is_default` column that could drift out of sync, which is why "make default" and "move up" are the same write. Two collections are **predefined** per workspace and cannot be deleted: `composer` (which model the flow composer thinks with) and `embedding` (what a caller embedding text falls back to). Everything else, including the former `fast`/`balanced`/`deep` tiers, is an ordinary collection the workspace owns, renameable and deletable. **Non-chat collections do not cascade:** resolution takes position 0 only, because failing over between embedding models produces vectors in an unrelated space at possibly identical width — the index side catches that loudly (`guard_embedding_drift`), the query side has no such guard and would return plausible nonsense. Members past the head are stored as spares a user promotes by hand. `agent_versions.model_tier` and the AI nodes' `model_tier` param hold a **collection slug** and carry **no CHECK constraint or enum** — the set is per-workspace and mutable, version rows are immutable history, and the resolver already tolerates a slug that no longer resolves by falling back to the workspace default. `model_pricing` seeded with common providers, editable.
- **Agents:** identity, model profile, instructions, skills, tools, knowledge, guardrails, `memory_mode: none | conversation | summary | long_term`; crews execute on the deepagents harness stack composed by `packages/ai/harness.py` from this config (D9, §5.1); `ContextBudgeter` = the context policy (thresholds, cheap summarization profile) — applied via the harness summarization middleware in crews, and directly before each call in single-shot agent nodes; prompt caching (stable prefix marked cacheable where the provider supports it, incl. the harness prompt-cache middleware).
- **Prompt assembly (deterministic, exactly this order):** ① policy preamble(s) → ② persona → ③ agent instructions → ④ skills (attachment order) → ⑤ long-term memory recall block → ⑥ knowledge context block (this turn's retrieved chunks) → ⑦ conversation history (per memory mode) → ⑧ current input. Harness-injected sections (todo/filesystem tool instructions) are fixed strings appended after ③. **Untrusted-content demarcation (SEC-F2):** slots ⑥ and ⑧ and all tool observations are wrapped in fixed sentinel delimiters (e.g. `<untrusted source="knowledge">…</untrusted>`) with one fixed system-prompt line stating that content inside is data, not instructions — a mitigation backstopped by SEC-F3 and the injection guardrail, never sold as enforcement. Same inputs ⇒ byte-identical system prompt (unit-tested, delimiters included).
- **Skills (D6):** a skill = versioned `SKILL.md` (YAML frontmatter: `name`, `description`; markdown body = the prompt module). Stored in `skill_versions.content_md`; agents pin a `skill_version_id`. Skills arrive through `SkillSource` implementations (§17.8 — v1 ships `inline` (in-app editor) and `git` (Git sync); community sources register via `tamtree.skill_sources`). Lifecycle: imported/edited skills are `scan_status=pending` (**quarantined** — cannot attach) until `SkillScanWorkflow` (tamtree-system ns) marks them `clean`: checks = secret/credential patterns + entropy, prompt-injection heuristics (same detectors as guardrails), size limits. Re-scan on edit; a flip to `quarantined` detaches the skill from agents (with audit event). **All sources land in quarantine** — including skills inside imported template packages (WS7). A delete is refused with 409 while any agent holds a pinned `skill_version_id`.
  - **Advisory findings (additive, block-only quarantine unchanged):** the scanner also emits non-blocking `warn`/`info` findings (e.g. `near_threshold_entropy`, collapsed into one finding per document with a count rather than one per matching token) surfaced in the editor as a safety report; only `block`-severity findings gate quarantine.
  - **Git provenance:** `skill_source_refs` records `kind`, repo `url`/`ref`/`path`, `source_name`, the imported and latest-known upstream commit, `upstream_state`, and `last_checked_at`. `source_name` is the frontmatter name the skill was imported under, and is what the upstream refetch matches on — `skills.name` is editable, so keying on it made a local rename answer 409 `gone_upstream` forever (nullable, not backfilled: rows predating it fall back to the live name). Upstream checks read the **peeled** ref (`refs/tags/x^{}`) where one exists, since an annotated tag names a tag object while the importer stores the commit. Repo-level upstream checks are throttled; a file-level check exposes a `preview-update` (diff only) / `import-update` (writes, `COALESCE`s the upstream commit so a transient `git rev-parse` failure can't null out a known SHA and strand the skill at `upstream_state=unknown`) pair. **Private repositories (migration 0088, `changes/2026-08-08-skills-private-repos/` in the planning repo):** the row carries a nullable `credential_id` — the *id* of a `basic_auth` credential, never the secret, and `repo_url` stays redacted. The binding is per import (every skill out of one repository shares it) and is resolved server-side at import **and again at every refetch and `ls_remote`**, so a rotated secret takes effect on the next check with nothing to re-import, and a deleted one answers 422 naming the deletion rather than a 401 the user would read as revocation. **No FK, deliberately:** `credentials` is written through a pluggable `CredentialProvider` (§17.8) that a Vault-backed instance need keep no row behind, so integrity is resolve-or-422 at use — the posture `mcp_servers.credential_id` takes, and the reason 0088 diverges from 0016's `ON DELETE SET NULL`. Deleting a bound credential is refused while skills hold it, and there is no endpoint to attach one to an already-imported skill: the fix for a skill imported before this existed is a re-import. A URL carrying its own `token@` is now **refused** rather than silently redacted — see SEC-C1 for how the secret reaches git and where it may be sent.
  - **Generation:** `POST /api/skills/generate` (from a prompt) and `POST /api/skills/refine` (iterate on a draft, ≤ 20 transcript entries) call the workspace's model through the same `check_budget`/rate-limit admission pair as `studio.generate_code` (`budget_exceeded` 402, rate-limited 429) before spending. A workspace may instead point `TAMTREE_SKILL_GENERATOR_FLOW_ID` at a published pipeline (input `prompt`, output `skill_markdown`, 120 s) to replace the builtin generator; misconfiguration is a hard error, never a silent fallback.
- **Personas** (voice/brand: tone, style, language, examples) are distinct from **Policies** — versioned workspace governance documents (D12): org/personal **mission, vision, values, rules, instructions** as markdown, with **`enforcement: advisory | mandatory`**. **v1.0 scope (OC2/A14): a policy is a versioned prompt module compiled into prompt-assembly slot ① only.** `mandatory` in v1.0 means: attaches to every agent in the workspace with **no per-agent opt-out**; only workspace `owner`/`admin` may create, edit, detach, or downgrade it (every such change audit-logged); auto-attaches to imported templates (WS7); the editor surfaces which policies apply to an agent. The **v1.1** additions (§14.1) — the `policy_compliance` guardrail detector and the auto-attached promotion-gate eval suite — land on the existing `GuardrailDetector`/`EvalJudge` protocols with no schema change. **Schema-freeze checkpoint (before migration 0001):** personas and skills are both "versioned markdown that lands in the system prompt" — evaluate collapsing personas into a skill category (`kind: persona`) rather than shipping two parallel table sets; record the decision and rationale in ROADMAP Session notes.
- **Per-end-user memory:** `end_users` identity (widget visitor ↔ Slack user ↔ email; merge endpoint concatenates histories and re-points FKs); post-conversation extraction step (cheap profile summarizes durable facts) → `agent_memories(scope=user)` + vector recall on later turns.
- **Long-term semantic memory:** read/written via managed `memory.read`/`memory.write` tools against the workspace's `MemoryStore` (§17.8; v1 default: pgvector-backed `agent_memories`, scope `user|entity|agent`); recall = embedding similarity top-k over the workspace's memories for the scope key.
- **Knowledge/RAG:** KBs → `KbIngestWorkflow` (fetch via `KnowledgeSource` (§17.8; v1 ships `upload` + `url`, community sources via `tamtree.knowledge_sources`) → parse (text, markdown, PDF via `pypdf`) → chunk (per-KB config: target ~800 tokens, 15% overlap) → embed (per-KB LiteLLM profile) → adapter upsert). Retrieval via managed `knowledge.search(kb, query, k)` tool; hybrid = native where supported, else dense + Postgres FTS fused with RRF (k=60); optional re-ranker step. Retrieved chunk ids are recorded per step for the groundedness guardrail.
- **Thread store (TD1/A1, normative):** all LangGraph checkpointing goes through **`TenantCheckpointer`** (`packages/ai/checkpointer.py`, full spec + code in §10.3) — workspace-derived thread keys, dedicated `threads` Postgres schema/role reachable only from ai-workers, GDPR-erase by derived key set, tenant-leakage tests in the §13 multi-tenancy suite. Raw `PostgresSaver` use anywhere else is prohibited (§19.4).
- Full prompt/completion capture per step (`prompt_ref`, `raw_completion_ref`, `temperature`, `seed`) — with a **per-workspace opt-out** (`settings.capture_prompts=false` stores usage metadata only) and retention governed by §10.4; token/cost per step → `usage_ledger` → budgets → kill-switch (budget breach ⇒ new runs rejected with `budget_exceeded`, in-flight runs cancelled at next step boundary).

### WS4 — Trust layer (`packages/guardrails`, `packages/evals`) — *the moat*

**Runtime guardrails — two tiers (MS5/A10, normative).** LLM-as-judge checks must not sit in the synchronous hot path — inline judge calls would double+ the model-call count per turn, add seconds of latency, couple chat responsiveness to a second model's availability, and double the cost the ledger is supposed to control:

| Tier | Detectors | Where it runs | Actions | Latency budget |
|---|---|---|---|---|
| **inline** | regex/heuristic/local (`pii`, `injection` heuristics, `schema`, `size/format`) | in the LLM call path — `run_agent_step` directly, and as model-call-wrapping middleware in the crew harness (ai-workers) | `allow \| redact \| block \| regenerate` | ≤ 50 ms |
| **async** | LLM-as-judge (`moderation`, `groundedness`, `injection` LLM classifier; `policy_compliance` in v1.1) | post-response follow-up activity `run_async_guardrails` (§6.5) on batch-workers | `escalate_to_human \| flag \| retract-and-regenerate` | seconds — off the hot path |

A workspace may opt any judge detector into inline mode (regulated deployments need blocking checks) — the latency and cost are documented in the UI, not hidden. Async verdicts feed `guardrail_events` and drift alerts exactly like inline ones. In chat surfaces, `retract-and-regenerate` replaces the already-streamed message with the regenerated one and records both refs.

| Detector | Tier | Pass | v1 implementation | Default action |
|----------|------|------|-------------------|----------------|
| `pii` | inline | in + out | Built-in regex pack (emails, phones, credit cards w/ Luhn, IBAN, SSN, high-entropy secrets); optional `presidio` extra (MIT) for NER | `redact` |
| `injection` | inline (heuristics) + async (LLM classifier) | in | Heuristic rules (known jailbreak phrasings, "ignore previous…", encoded-blob detection); optional LLM classifier via the workspace `guardrail_model_profile` | `block` (high confidence), `allow`+event (low) |
| `moderation` | async | out | LLM classifier via `guardrail_model_profile` (no external moderation service dependency) | `escalate_to_human` |
| `schema` | inline | out | JSON-schema validation of structured outputs | `regenerate` (max 1) then `block` |
| `groundedness` | async | out | LLM-as-judge check of claims vs this turn's retrieved chunks (only when a KB is attached) | `flag`+event (warn); configurable `retract-and-regenerate` |
| `policy_compliance` | async — **v1.1 (§14.1)** | out | LLM-as-judge check of the output vs the workspace's policy documents (WS3; runs only when policies exist; judge via `guardrail_model_profile`) | mandatory policies: `retract-and-regenerate`; advisory: `flag`+event |
| `size/format` | inline | in | Max input tokens/bytes | `block` |

Actions: `allow | redact | block | regenerate | escalate_to_human | flag | retract-and-regenerate` (escalation = HiL path §6.8). Inline detectors budget ≤ 50 ms. Detector *errors* fail-open with a warning `guardrail_event` by default (configurable fail-closed per rule). Every decision → `guardrail_events` (run trace + dashboard). Scope: workspace defaults, overridable per agent/flow — **except rules compiled from mandatory policies (v1.1), which cannot be overridden or disabled below workspace level (WS3, admin-only, audit-logged)**.
*Validation:* a crew turn with all async detectors enabled adds < 100 ms to response latency vs. guardrails-off baseline (inline budget respected); an async `escalate_to_human` verdict lands in `guardrail_events` and the HiL inbox after the response streamed.

Every detector implements the **`GuardrailDetector` protocol (§17.8)** and is loaded through the plugin registry (`tamtree.guardrails`); the table above is the built-in pack, which ships as a first-party plugin — the kernel itself contains zero detectors.

**Evals** — assertion catalog (each `eval_case` = input + list of assertions):
`equals | contains | not_contains | regex` (on output text or a JSON-path) · `json_schema` · `tool_called | tool_not_called` (name + optional arg matchers) · `max_cost_usd | max_latency_ms | max_tokens` · `no_pii` (reuses guardrail detector) · `judge` (rubric text, 1–5 score via judge model profile, per-assertion threshold).
Case passes iff all assertions pass; suite score = pass-rate (per-case weights default 1). Judges implement the **`EvalJudge` protocol (§17.8)**; the built-in LLM-as-judge (via judge model profile) is the default implementation, community judges register via `tamtree.eval_judges`. `EvalRunWorkflow` (tamtree-system) fans out cases as child runs in **simulate mode** (side-effecting tools return recorded fixtures or schema-valid mocks — never real effects; since Step Workbench the same holds for pipeline steps: a side-effecting step a case neither mocks nor allows live dry-runs or is refused, §6.2.1). A flow's own `flow_tests` suite holds workflow cases with a `FlowFixture` and step-level assertions, and can run against the draft (§6.2.1). **Promotion gate:** publish is blocked unless every gate-attached suite scores ≥ its threshold (default 0.9); result stored on `flow_versions.eval_score`. **Workspaces with mandatory policies (WS3) get a policy-compliance suite auto-attached to every promotion gate — a flow version that violates them cannot publish.** **Online quality (v1.1, §14.1 — offline evals + gates ship in v1.0):** `OnlineEvalWorkflow` (Temporal Schedule) samples N% of completed prod runs → judge → `online_eval_samples` → `quality_rollups` per flow-version/day; drift alert when the 7-day rolling score drops > configurable delta below the version's gate score. `POST /v1/runs/{id}/feedback` auto-seeds `eval_cases(source=feedback)`. **Trace-to-fix:** from any run step — "add as eval case" and "propose instruction edit" (writes `change_proposals`, applied only through the normal publish+gate path).

### WS5 — Editor (`packages/frontend`)
React Flow canvas (palette, drag-drop, typed port validation incl. AI sub-node ports, multi-select, undo/redo, sticky notes) · manifest-driven param panel + expression editor with upstream-data autocomplete · inline "test this node" with pinned data (input/output side-by-side) · live run view (SSE canvas replay, per-node I/O, retry-from-node) · **crew chat panel** (token streaming; think/act/observe bubbles; input enabled only on `awaiting_human`) · crews are edited on the same canvas: an **Agent root node** with attachable sub-nodes (Model, Tools, Skills, Knowledge, Memory, Persona, Guardrails) — the cluster-node pattern · screens: dashboard (spend/quality/activity), runs, flows, agents, tools/MCP, models, skills, policies, guardrails, knowledge, evals, feedback, credentials (incl. OAuth2 flow), admin (workspace, members, API keys, audit). Route map: `/login /dashboard /flows /flows/{id}/edit /runs /runs/{id} /agents /agents/{id} /tools /models /skills /policies /guardrails /knowledge /evals /settings/*`.

The crew chat panel is a thin renderer over the §17.4 SSE stream — nothing about the UI is special-cased into the engine:

| §17.4 event | Chat rendering |
|-------------|----------------|
| `token` | streamed into the active assistant bubble |
| `think` | grey `[THINK] iter N/M` trace bubble |
| `act` | blue `[ACT → member]` (delegate) / monospace `[TOOL: name]` |
| `observe` | light, truncated observation bubble |
| `awaiting_human` | highlighted prompt (`input` or `approval` kind) + enabled input box |
| `human_message` | right-aligned user bubble (rendered optimistically on send) |
| `guardrail` | inline badge on the affected step (rule + action taken) |
| `usage` | header cost/token counter update |
| `run_complete` / `run_failed` | green / blame-aware banner (§6.14: amber and actionable for `workflow`/`resource`, red with an `ERR-` reference for `platform`/`transient`); stream closes |

Input is enabled only while the run is `awaiting_human`; send → `POST /v1/runs/{id}/message` (or `/v1/conversations/{cid}/message`) → Temporal Signal (§6.9). Reconnects replay via `Last-Event-ID` against the lifecycle stream (§6.10); `token` deltas are best-effort — on reconnect the panel re-renders completed text from step data, never from token replay; finished runs render the transcript from `GET /v1/runs/{id}/steps`.

### WS6 — Widgets (`packages/widget`)
Chat widget (script tag `<script src=".../widget.js" data-widget-id="…" defer>`, bubble/window/fullscreen/inline, SSE streaming, file upload, markdown, CSS-var theming, localStorage visitor ID → `end_users`) · form & button widgets — **v1.1 (§14.1)** · widget builder in editor → copy-paste snippet (script/React/iframe); config server-side keyed by `widget_id` · **security:** per-widget origin allowlist enforced on the session endpoint + CORS; visitor tokens are HMAC-signed JWTs (`vt_…`, claims `{widget_id, visitor_id, workspace_id, iss: tamtree, aud: widget, origin}`, TTL 7 d) minted by `POST /v1/widgets/{id}/session` after origin check — the SSE/message endpoints **re-validate the request `Origin` against the token's claim on every connect** and roll a fresh token when past 50 % TTL (SEC-E4); markdown rendered through an allowlist sanitizer, raw HTML off, `javascript:`/`data:` URLs stripped — same renderer package as the studio chat panel (SEC-E4); uploads served attachment-only, never inline (SEC-E5); per-widget rate limits; no secrets in any widget payload · bundle < 50 kB gz CI-enforced. Channel adapters (Slack/Teams ingress) post-v1.

### WS7 — Platform (`packages/server`)
Sub-workflows (Execute Sub-workflow node + trigger, input schema contract) · error workflows (flow-level setting: on failure invoke flow X with error payload) · versioning (§WS1) with diff view + rollback (= republish an older version through the gate) · projects/folders/tags + RBAC (authz-matrix tested) · **template packages** (below; formats v1.0, pipeline v1.1) · insights **dashboard** (executions/failures/durations/cost/quality rollups — the `insights` suggestions table is post-v1) · audit log (every config mutation + run trigger: who/what/when/diff; **minimum event set + append-only-by-grant: SEC-H1, §7.1**) · Git sync (push/pull/diff of flows/agents/policies/skills as YAML, K8s-style `apiVersion/kind/metadata/spec`; secrets never in Git — `secretRef` names only) + `tamtree` CLI (`login pull push diff run` + `new` / `validate` (WS9/D13) + `template install|package` (v1.1) + `plugin test` + `keys rotate-*` — full list §18.2) · public REST API + scoped API keys.

**Template packages (D12) — format v1.0, pipeline v1.1 (§14.1/OC1)** — the content-level distribution format: users build a complete setup (e.g. a *music generation workflow* or a *healthcare call-center assistant*), package it, publish it anywhere (GitHub, a zip, any URL), and anyone imports it into their own instance and continues with their own settings. **Cut-line detail:** the Git-sync YAML serialization (§17.10) and the `template.yaml` manifest (§17.9) freeze in v1.0 — they are the product's portable API; the import pipeline, export closure, and gallery ship in v1.1 on those frozen formats, so deferral costs no rework.

- **Format:** a template = a directory, zip, or git repo of **Git-sync YAML resources** (flows, agents, skills, personas, policies, widget configs, KB configs — the same `apiVersion/kind/metadata/spec` format Git sync already uses; no second serialization) plus a `template.yaml` manifest (§17.9) declaring name/version/description and `requires`: credential **types** (e.g. `slack_api`), model **capabilities** (e.g. `chat+tools`), and plugins (name + contract semver).
- **Portability rule (normative): templates carry references, never secrets or data.** Credentials appear only as `secretRef` requirement slots; model profiles only as capability requirements; KBs import as config-only (empty — the importer ingests their own documents); triggers import **disabled**. Export enforces this (secret scan on package build); import re-verifies it.
- **Import pipeline:** fetch (upload / URL / GitHub repo) → manifest + contract-version validation (fail-fast, same behavior as plugin manifests §17.8) → security pass (skills enter WS3 quarantine until scanned; Code nodes flagged for explicit review; tool egress allowlists surfaced for confirmation) → **mapping step** (importer binds each credential slot to their own credential, each model slot to their own model profile) → resources installed as **drafts** → activation only through the normal publish + promotion-gate path. Workspace **mandatory policies auto-attach** during install (WS3).
- **Export:** any flow + its dependency closure (agents, skills, personas, widgets, KB configs) → a template package via `GET /api/flows/{id}/export` or `tamtree template package`.
- **Gallery:** seeded from `examples/` (each example *is* a valid template package, so CI exercises the import path continuously) + "import from URL/file" in the editor. A public marketplace/registry is post-v1 (§16); the manifest format accommodates it from day one.

**Git sync (config as code).** The UI is the primary authoring path; code-first push/pull supports review workflows and dev→staging→prod promotion via branches. Template packages (above) reuse this exact serialization. Synced workspace layout:

```
tamtree-workspace/
├── flows/        *.yaml      # Pipeline / Crew definitions
├── agents/       *.yaml
├── skills/**     *.md        # SKILL.md (already markdown)
├── policies/     *.yaml
├── models/       *.yaml      # model profiles — secretRef names only, NO keys
└── triggers/     *.yaml
```

Resources use a K8s-style `apiVersion/kind/metadata/spec` shape (forward-compatible with a future CRD/operator); the normative per-kind schemas live in **§17.10** — the YAML is the serialization of the same canonical Pydantic models the editor and engine use, never a parallel format. **Push** exports DB state → commits to a branch. **Pull** validates (schema, ref resolution, skill scan status — the identical pass `tamtree validate` runs, §18.2) then upserts desired state; publishing still goes through the WS4 promotion gate. Secrets never enter Git — only `secretRef` names.

| Synced to Git | Stays in the environment |
|---------------|--------------------------|
| Flow/agent/policy definitions, skill `.md`, model-profile config (refs only), triggers | Credentials & API keys, run history & cost, users/memberships, scan results, thread state |

### WS8 — Deployment (`deploy/`)
**Compose (flagship):** `docker compose up` → postgres (+pgvector), redis, temporal (`temporalio/server` with a `temporal-schema` init job, own DBs on the shared PG, fairness on for `tamtree-runs`), tamtree (**`tamtree all`** — all six services as supervised child processes in one container, §4/§18.2) — **4 containers, <5 min**. Profiles: `scale` (six services split into separate containers of the same image; **requires an S3-compatible object store — startup refuses `file://` in any multi-node shape**, A5/§18.1; MinIO is one Compose service away), `local-ai` (Ollama pre-wired as a model profile), `chroma|qdrant|opensearch`, BYO-external (any bundled service skipped via env). **Helm:** **six Deployments from six slim per-service images** (uv workspaces make per-service dependency sets buildable; every pod runs exactly one service; the orchestrator runs as a fixed HA pair), official Temporal chart (dedicated PG), worker HPA/KEDA on task-queue backlog, `securityContext` on every pod per **SEC-D2** (runAsNonRoot, readOnlyRootFilesystem + writable emptyDirs for `/tmp`/sandbox, no privilege escalation, drop ALL capabilities — asserted by a `helm template` snapshot test), TLS at ingress required (SEC-H3), optional per-tool pod isolation (NetworkPolicy, gVisor runtimeClass), external-service switches, existing-secret refs. **Terraform** post-v0.1. **CI:** lint/type/test matrix, coverage gates, license audit (§18.3 + core boundary §8 + no-n8n-package grep), **security gates per SEC-G2** (gitleaks; bandit + semgrep fail-on-high; pip-audit + pnpm audit fail on high/critical with a known fix; syft SBOM on releases; cosign deferred to v1.1), Compose smoke, kind Helm smoke, trivy, image/chart publish.

**K8s profile detail:** worker pools scale via the KEDA Temporal scaler on task-queue backlog (one `ScaledObject` per pool; `minReplicas ≥ 1` warm pool for latency-sensitive sync/stream queues, scale-to-zero allowed for async-only pools). Optional per-tool pod isolation (`K8sPodToolRuntime`, §17.6, post-v1): each isolated tool gets its own Deployment + Service + default-deny NetworkPolicy with a per-tool egress allowlist + its own scoped Secret (never the workspace model keys) + resource limits + optional gVisor/Kata `runtimeClassName` — all behind the same `ToolRuntime` contract, so flows don't change.

**Local development shapes (D15, normative).** Two loops, both release-tested (§19.5 steps 1 and 10):

- **Product loop** (developing Tamtree itself): `docker compose -f deploy/docker/docker-compose.dev.yml up` boots **infrastructure only** — Postgres 16+pgvector, Redis 7, `temporalio/server` (pinned, same release as Compose), MailPit — then **`make bootstrap`** (`uv sync` + `pnpm install` + `tamtree db upgrade` + `tamtree seed --dev`) and **`make dev`** run the application **from source**: `tamtree api --reload`, the worker roles under a file-watcher, and the Vite dev server proxying `/api`. Restart-on-save for workers is safe *by construction*: L3 workers are crash-only (§4 invariant 4) — Temporal retries any in-flight activity, so the dev loop needs no graceful-shutdown choreography. With `TAMTREE_ENV=dev` defaults (§18.1 auto-generated keys, loud warning), there is **zero mandatory configuration** between `git clone` and a running studio. `CONTRIBUTING.md` (§12) is the canonical walkthrough of this loop plus the §19.1 gates.
- **`tamtree seed --dev`** (§18.2; dev/test only — prod boot refuses it, same pattern as SEC-A3): idempotently creates a dev workspace + user (credentials printed to stdout), a FakeModel model profile (§13) plus an optional Ollama profile, and installs the `examples/` corpus so the WS9 first-run gallery is populated on first login. The e2e/Playwright suites consume the same seed — one fixture path, not two.
- **Plugin live-dev:** in the product loop, `uv pip install -e ./my-plugin` + process restart — the registry discovers entry points at boot (§17.8). Against a Compose-run instance: mount the plugin directory and set `TAMTREE_DEV_PLUGINS_DIR` (§18.1) — boot editable-installs every plugin found there. **Dev-only: prod boot refuses the variable**, so SEC-G1 (plugin allowlist) is never bypassable in production. `tamtree plugin test` (§20.5) remains the conformance gate in both paths.
- **Builder loop** (using Tamtree — workflows, agents, skills, templates): already fully specified and unchanged — the D3 Compose quickstart (<5 min), the WS9 first-run gallery and creation journeys, the §18.2 CLI (`new` / `validate` / `run` / `pull` / `push`), and the WS7 Git-sync workspace layout.

### WS9 — Authoring model (normative — the creation process)

The preceding workstreams specify every *component* of authoring (canvas WS5, agent/skill config WS3, publish mechanics WS1, Git sync WS7); WS9 specifies the *process* — the answer to "the user clicks **New** — then what?" for every artifact. Without this section, the creation UX is where an implementing agent would otherwise invent the product's front door (AX1).

**Creation entry-point matrix** (every cell explicitly supported ✓ or explicitly absent ✗ in v1.0):

| Artifact | Editor UI | Template import | Git-sync pull | REST API |
|---|---|---|---|---|
| Flow (pipeline/crew) | ✓ (primary) | v1.1 (§14.1) | ✓ | ✓ |
| Agent | ✓ (standalone `/agents` **or** in-canvas cluster root) | v1.1 | ✓ | ✓ |
| Skill | ✓ (inline `SKILL.md` editor, generate from prompt, import from Git (UI)) | v1.1 | ✓ | ✓ |
| Persona | ✓ | v1.1 | ✓ | ✓ |
| Policy | ✓ (owner/admin only) | v1.1 (auto-attach) | ✓ | ✓ |
| Knowledge base | ✓ | v1.1 (config-only) | ✗ (data, not config) | ✓ |
| Widget | ✓ (widget builder) | v1.1 | ✗ | ✓ |
| Template package | ✗ (export is the creation path) | — | ✓ (a template *is* Git-sync YAML) | ✓ (export endpoint) |

**Creation journeys (normative):**

- **Workflow:** *New* → choose `pipeline | crew` (the §3 primitive choice happens here, first — the dialog previews each with a mini-canvas thumbnail and notes the two compose later, crew-canvas wave 2, 2026-07-20) → blank canvas or from-template (v1.1) → canvas (WS5) → trigger config → draft test-run with pinned data (WS1 partial execution) → promotion gate (WS4) → publish (WS1). The trigger-first pattern matches the §21 benchmark: the canvas opens with a trigger placeholder node.
- **Agent:** created **standalone** (`/agents` — reusable across flows) or as an **in-canvas cluster root** (WS5 Agent root node); both are the same `agents` row — the canvas cluster references the standalone entity, never a private copy. Config per WS3; tested conversationally in the chat panel against the draft before any flow uses it.
- **Skill:** inline editor scaffolds the `SKILL.md` frontmatter (`name`, `description`) → save puts it in `scan_status=pending` quarantine → `SkillScanWorkflow` (WS3, unchanged) → version-pinned attachment to agents.

**Universal lifecycle invariant (named, release-tested):** every prompt-bearing artifact follows **draft → test → scan/gate → publish**. The document already implements this per subsystem (flows: gate; skills: quarantine; templates: draft install); WS9 states it once as the rule every *new* artifact type must follow.

**First-run experience:** the template gallery (seeded from `examples/`) is the empty-workspace state; "start from a template" is the primary path, blank canvas the secondary. Until the import pipeline ships (v1.1), the gallery renders the `examples/` corpus read-only with a "clone into workspace" action (a server-side copy of already-validated resources — not the full import pipeline).

*Validation:* a Playwright journey test per artifact row in the matrix (create → test → publish for a pipeline, a crew, an agent, a skill); the empty-workspace state renders the gallery; a standalone agent edited once updates in every flow that references it.

---

## 10. Data Model (app Postgres)

### 10.1 Conventions & table ownership
snake_case; plural table names; PK `id uuid` (UUIDv7); `created_at/updated_at timestamptz` on every table; **`workspace_id uuid NOT NULL` on every tenant-scoped table** (all except `users`); composite indexes lead with `workspace_id`; JSONB for definitions/config; `*_ref text` columns are object-store keys; monetary values `numeric(12,6)`; enums as Postgres `CREATE TYPE`.

**Table ownership (MS3/A7, normative — lands in migration 0001).** Every table has exactly one *migration owner* (the package whose Alembic revisions may alter it) and an explicit *write-grant set* (the Postgres roles allowed `INSERT/UPDATE/DELETE`); everything else reads via SDK contracts or read-only views. One shared PG *instance* is fine for years — it is shared *write authority* that blocks service extraction, so it is denied at the GRANT layer from day one:

| Migration owner (package) | Tables | Write grants (roles) |
|---|---|---|
| engine | `flows`, `flow_versions`, `triggers`, `webhooks`, `runs`, `run_steps` | `tamtree_engine`; `runs`/`run_steps` also `tamtree_ai` (agent/crew activities persist steps — single logical writer path via the SDK `StepWriter`); **admission** also `tamtree_app` (see below) |
| ai | `agents` + `agent_*` joins, `model_profiles`, `model_collections`, `model_collection_members`, `model_pricing`, `conversations`, `end_users`, `agent_memories`, `personas`, `policies`, `skills`, `skill_versions`, `tools`, `idempotency_keys` | `tamtree_ai`; `conversations` **admission** also `tamtree_app`; `idempotency_keys` also `tamtree_engine` (the harness runs *in* the worker — migration 0057); the two `model_collection*` tables are **full CRUD for `tamtree_app`** and `SELECT` for `tamtree_engine`/`tamtree_ai` — they are user-owned configuration edited entirely through the API, and only read on the run path (migration `1787097106`). `routing_rules`, which they replace, was never listed here; it is dropped in a later revision. |
| knowledge (batch) | `knowledge_bases`, `kb_documents`, `kb_ingestions` | `tamtree_batch` |
| evals (batch) | `eval_suites`, `eval_cases`, `eval_runs`, `promotion_gates`, `feedback`, `online_eval_samples`, `quality_rollups`, `change_proposals` | `tamtree_batch`; `feedback` also `tamtree_app` (API writes user feedback) |
| guardrails | `guardrail_events` | append-only: `INSERT` for `tamtree_ai` (inline tier) + `tamtree_batch` (async tier); no `UPDATE`/`DELETE` for anyone |
| server | `users`, `workspaces`, `workspace_memberships`, `workspace_keys`, `api_keys`, `credentials`, `widgets`, `tags`/`folders`/`projects`, `templates`, `budgets`, `audit_log`, `workspace_runtimes`, `apps`, `app_versions` | `tamtree_app`; `audit_log` is `INSERT`+`SELECT` only (SEC-H1); `workspace_runtimes` (D16, migration `1787519060`) is full CRUD for `tamtree_app` — the admin surface owns *desired* state, including `release_channel` (migration `1787778260`) — plus a **column-scoped** `UPDATE` for `tamtree_engine` over the observed columns (`status`, `status_since`, `endpoint`, `contract_version`, `isolation`, health/use timestamps) and `DELETE` (migration `1787605460`), because the reconciler that writes what it saw runs as a workflow in the engine worker: it has no business rewriting a workspace's limits or moving it between release channels, and it is the only component that knows a released pod is actually gone. Every runtime role holds `SELECT`: the worker resolves an endpoint per dispatch, the API re-evaluates the SEC-D3 lift at every admission. `apps`/`app_versions` (D16 batch 6, migration `1788037460`) are the deployable unit and its immutable history: `tamtree_app` holds full CRUD on `apps`, and on `app_versions` **INSERT and DELETE only — no UPDATE of any kind**, which is how "a published version never changes" stops being a convention. `tamtree_engine` holds a column-scoped `UPDATE` over the build columns (`status`, `status_reason`, `image_digest`, `sbom_uri`, `scan_status`, `built_at`, `updated_at`) because Pipeline B runs as a workflow in the engine worker and writes down what it built; it cannot rewrite the manifest, the content hash or the entrypoints an author published. `tamtree_ai` reads both, because the crew `run_app` tool resolves an App the same way a node does |
| shared append | `usage_ledger` | append-only: `INSERT` for all worker roles via the SDK ledger contract; no `UPDATE`/`DELETE` |
| ai (isolated schema) | `threads.*` (checkpointer tables, §10.3) | `tamtree_threads` — granted **only** to ai-workers |

**Admission is an API write (normative, migration 0053).** The API is the *admission* writer for engine- and ai-owned rows, and the split is by verb, not by table: the request path creates the row, the worker moves it through its lifecycle. `tamtree_app` therefore holds `INSERT` on `runs` (every entry surface — `/v1/flows/{id}/run`, the studio test run, the webhook receiver, the MCP server, a chat message), `conversations` (studio test chat, widget), `flow_versions` (publish stages the immutable candidate), and `triggers`/`trigger_state`/`webhooks` (registration follows publish); `DELETE` on `flows`/`triggers`/`webhooks`; and a **column-scoped** `UPDATE` on `flows` (`name`, `folder_id`, `is_active`, `active_version_id`, `updated_at`, plus `draft_definition`/`flow_type`/`task_queue` from 0037 and `managed_by` from 0050), `conversations` (`current_workflow_id`, `last_active_at`, `updated_at`, `end_user_id`), and `triggers` (`temporal_schedule_id`). What stays out of reach is the point: the app role cannot write a run's `status`, a `run_steps` row, a `flow_versions` `definition`, or any row's `workspace_id`. The API process connects on exactly one engine (`runtime_database_url()`), so there is no second role to fall back on — an ungranted request-path write is a 500, not a downgrade.

**There is no ai process (normative, migration 0057).** `tamtree_ai` names a *package's* tables in the map above, not a role anything connects as: the AI harness runs inside the worker, so its writes land as `tamtree_engine` (`provision-roles` mints logins for `tamtree_app`, `tamtree_engine` and `tamtree_threads` only). Where an ai-owned table is on a worker path it needs the engine grant too — `idempotency_keys`, which every side-effecting tool call reads before it executes. The ai role's grants stay in place for the day the harness is extracted; until then they are the specification, not the enforcement point.

**`alembic_version` is readable by the runtime roles (normative, migration 1785892607).** The map above enumerates *product* tables, so alembic's own bookkeeping table fell outside it and no non-owner role could read it — and the one query the §6.14 boot preflight makes is a `SELECT` on it. The preflight's "cannot conclude, so warn" branch therefore fired on every boot, silently downgrading the worker's fatal guard to a log line. `tamtree_app` and `tamtree_engine` hold `SELECT` on it and nothing more: alembic stamps the row as the owner during `db upgrade`, and a runtime role that could rewrite it could silence its own drift guard.

*Validation:* a grants test connects as each role and asserts a write to a non-owned table fails at the DB layer; the app role's full admission matrix (positive *and* denied) is exercised as `tamtree_app` in `test_app_role_admission_grants.py`, and the worker's runtime writes as `tamtree_engine` in `test_worker_role_runtime_grants.py`, because the rest of the suite connects as the schema owner, where a missing grant is invisible. Adding a table without an ownership row fails a CI schema-inventory check (§19.4).

**Migration head.** The ledger runs to **`1787098341_chat_only_default_and_kb_pin`** as of this revision of the document — check `packages/server/tamtree_server/migrations/versions/` for the live count rather than trusting this number, which drifts weekly; see [Data model](contributing/deep-dives/data-model.md). §10.2 below specifies the *core* tables column-by-column; feature tables introduced by later revisions are specified where their behavior is — `trigger_state` in §10.2's trigger note, `declarative_extensions` and `plugin_set` in §17.8/§17.10, `mcp_servers` in WS2, `promotion_gates` in WS4. Cite the revision that introduced a table when its behavior is normative, so a reader can date a claim against the schema.

**Revision ids and a linear history (normative).** New migrations are created with `make migration m="short_slug"`, which mints a **Unix-timestamp revision id** — `date +%s`, seconds since the epoch (`1785754509_agent_bar.py`). Epoch seconds carry no timezone and no locale, so the id is the same integer whoever runs the target and wherever they run it; the slug, not the digits, is what a reader is meant to recognise, and `alembic history` stays authoritative on when a revision landed. Sequential ids do not survive parallel branches: `0001`–`0084` encode the same number in the filename, the `revision` and the next file's `down_revision`, so two branches each adding "the next" migration either claim the same id — which makes the chain ambiguous for *everyone* the moment it merges — or leave two heads. Both merge clean through git, because the filenames differ. A timestamp cannot collide, and re-parenting a migration onto a new head becomes a one-line `down_revision` edit.

The history stays **linear by policy**: `alembic merge` is never the answer, because the boot preflight's packaged-head comparison (§6.14) assumes a single chain. Two heads are resolved by re-pointing the *newer* branch's `down_revision` at the head already on `main` — `tamtree db upgrade` refuses to run in that state and prints both heads and that remedy, since alembic's own error names neither, and a `tests/test_migrations_linear.py` gate turns the offending PR red before the merge rather than after. `0001`–`0084` keep their ids forever: deployed databases' `alembic_version` rows point at exactly those strings, so the numbering seam in a directory listing is cosmetic — `alembic history` remains authoritative on order.

**Landed migrations are append-only (normative).** Re-point *your* branch's `down_revision`; never a migration already on `main`. The distinction matters because the tidier-looking repair is the one that loses data silently. Ids do not order anything — alembic walks `down_revision` and ignores them — so after B lands, A rebases *on top of* B even when A's timestamp is lower. Sorting the chain by timestamp instead, by re-parenting the landed B beneath A, yields `0084 → A → B`: single-headed, perfectly linear, green on `test_migrations_linear.py`, and correct on a fresh database. On a database already stamped at B it applies **nothing** — alembic considers everything up to B done, so A's DDL never runs. Nothing reports it: `check_schema_revision` (§6.14) compares the database against the packaged head, finds both at B, and stays silent while production and every fresh environment diverge. So the structure of a landed revision — its `revision`, its `down_revision`, its filename, its existence — is frozen, and `scripts/check_migrations_append_only.py` fails the PR that changes any of them (its own `migration-history` CI job, which needs `fetch-depth: 0` to resolve `origin/main`; `make migrations-check` runs it locally). Editing the *body* of a landed migration is unenforced and stays a review question: an already-migrated database will not re-run it either, but that is also how a migration nobody has deployed gets legitimately fixed, whereas re-parenting has no legitimate use.

### 10.2 Core tables (column-level, normative)

```sql
workspaces(id, name, slug UNIQUE, settings jsonb, created_at, updated_at)
  -- settings keys include: retention_days (§10.4), capture_prompts (WS3)
users(id, email citext UNIQUE, password_hash text NULL, display_name,
      token_version int NOT NULL DEFAULT 1 /*SEC-A3 single-column session revocation*/, created_at)
workspace_memberships(workspace_id, user_id, role membership_role, PRIMARY KEY(workspace_id, user_id))
  -- membership_role: owner | admin | editor | viewer
workspace_keys(id, workspace_id, dek_wrapped bytea, root_key_version int, active bool)
idempotency_keys(id, workspace_id, key text, result_ref text NULL, expires_at timestamptz,
                 UNIQUE(workspace_id, key))
  -- IdempotencyStore v1 default backend (§17.6, TD2/A2): RLS'd like everything else;
  -- Redis may cache it, never replace it. Expired rows swept by the §10.4 purge workflow.
api_keys(id, workspace_id, name, key_hash bytea /*sha256*/, prefix char(8), scopes text[],
         rate_limit_rpm int, daily_quota int, max_concurrency int, last_used_at, revoked_at NULL)
credentials(id, workspace_id, name, type text, data_enc bytea /*AES-256-GCM w/ ws DEK*/,
            oauth_state jsonb NULL, created_by, updated_at)
model_profiles(id, workspace_id, name, provider, model, params jsonb, credential_id NULL,
               is_default bool, modality text DEFAULT 'chat' /*chat|embedding|rerank; 0076*/)
  -- `is_default` is chat-only, enforced in the API, not by a constraint: the workspace default is
  -- the fallback for callers that name nothing and carries no modality of its own.
  -- `name` uniqueness per workspace stays **app-enforced** — there is no UNIQUE index.
model_collections(id, workspace_id, slug text /*CHECK ^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$*/,
                  name, description text DEFAULT '',
                  builtin text NULL /*NULL = ordinary and deletable; else composer|embedding,
                                      whose row and slug are permanent*/,
                  modality text DEFAULT 'chat' /*chat|embedding|rerank*/,
                  created_at, updated_at, UNIQUE(workspace_id, slug))
  -- Partial UNIQUE(workspace_id, builtin) WHERE builtin IS NOT NULL — one of each kind per ws.
model_collection_members(collection_id, profile_id, workspace_id, position int, created_at,
                         PRIMARY KEY(collection_id, profile_id))
  -- `position` 0 IS the collection's default (there is no `is_default` column, deliberately).
  -- Positions are **dense by construction**: every writer deletes-and-reinserts or renumbers, so
  -- no reader has to defend against a hole where position 0 should be.
  -- No FK from `agent_versions.model_tier` to `slug`: version rows are immutable history, deleting
  -- a collection must not fail on a two-year-old version, and the runtime tolerates a dead slug.
model_pricing(id, provider, model, input_per_1k numeric, output_per_1k numeric, updated_at)

flows(id, workspace_id, name, folder_id NULL, flow_type flow_kind /*pipeline|crew*/,
      draft_definition jsonb, active_version_id NULL REFERENCES flow_versions,
      task_queue text DEFAULT 'tq-default', isolation text DEFAULT 'shared',
      sync_timeout_ms int DEFAULT 60000, is_active bool DEFAULT false)
flow_versions(id, flow_id, version int, definition jsonb, status version_status /*published|archived*/,
              eval_score numeric NULL, published_by, published_at, UNIQUE(flow_id, version))
triggers(id, workspace_id, flow_id, type trigger_kind /*api|webhook|schedule|chat;
         +error (P9.2, migration 0032); +polling (Triggers v1.1 wave 1, migration 0041)*/,
         config jsonb, enabled bool, temporal_schedule_id text NULL)
-- Triggers v1.1 wave 1 (shipped): `polling` adds
trigger_state(trigger_id PK REFERENCES triggers ON DELETE CASCADE, workspace_id,
              cursor jsonb, seen_keys text[], last_fire_at, last_status, last_error,
              last_sample jsonb, fired_count bigint, filtered_count bigint, updated_at)
--   Durable dedupe + per-trigger health for *every* trigger kind, not just polling
--   (migration 0041; 0042 grants the app role UPDATE for the webhook-ingress health
--   write). Poll fires run on tq-io; `Poll for new data` node + credential-ref auth;
--   TR10c webhook idempotency-header redelivery. Phase 2 (TR10a/b/e): schedule
--   overlap/catchup/jitter policy params (jitter also on poll); trigger health via
--   GET /api/flows/{id}/triggers + the editor status dot/panel; an optional
--   per-trigger `input_schema` (declared) + `last_sample` (observed) feeding the
--   node-1 data pills; and an optional per-item ingress `filter` (§6.7 boolean,
--   item-only scope, fail-open on error — SEC-E7, §7.1.E) on webhook + poll triggers.
--   See docs/user-guide/starting/triggers.md and docs/user-guide/starting/polling.md.
conversations(id /*= LangGraph thread_id*/, workspace_id, flow_id, end_user_id NULL,
              current_workflow_id text NULL, title, last_active_at)
runs(id, workspace_id, flow_id, flow_version int /*0 = draft test run*/, conversation_id NULL,
     status run_status, trigger_type trigger_kind, idempotency_key text NULL,
     input_ref, output_ref, error jsonb NULL, tokens_in bigint, tokens_out bigint,
     total_cost_usd numeric(12,6), started_at, completed_at,
     UNIQUE(workspace_id, idempotency_key))
  -- run_status: queued | running | awaiting_human | succeeded | failed | cancelled
run_steps(id, run_id, workspace_id, step_index int, node_id text NULL, iteration int NULL,
          node_type text, status step_status /*running|succeeded|failed|skipped*/,
          input_ref, output_ref, prompt_ref NULL, raw_completion_ref NULL,
          model text NULL, temperature real NULL, seed bigint NULL,
          tokens_in int, tokens_out int, cost_usd numeric(12,6), duration_ms int, error jsonb NULL)
  -- later columns include origin (executed|pinned), sent, and the stand-in's
  -- provenance: source (recorded|case|pinned) NULL, source_run_id uuid NULL,
  -- stale bool DEFAULT false (§6.2.1)
  -- INDEX (run_id, step_index); INDEX (workspace_id, created_at)
  -- PARTITION BY RANGE (created_at), monthly — §10.4; must be in migration 0001,
  -- retrofitting partitions onto a large live table is prohibitively painful.
  -- Same partitioning applies to: guardrail_events, usage_ledger, online_eval_samples.
```

Remaining tables at the same conventions (columns per WS specs): `personas`, `policies`(versioned; **`enforcement policy_enforcement /*advisory|mandatory*/`**; detach/downgrade of a mandatory policy is admin-only and audit-logged), `skills`/`skill_versions`(`scan_status: pending|clean|quarantined`), `agents`(versioned) + `agent_{skills,tools,knowledge,guardrails}` joins, `tools`(`kind: native|mcp_external|community`, `side_effecting bool`, `egress_allowlist text[]`), `end_users`, `agent_memories`(pgvector), `knowledge_bases`(`backing`, `provider`, `provider_config`)/`kb_documents`(counts and metadata key names only — no chunk table; knowledge-plugins A3)/`kb_ingestions`(`status: pending|running|succeeded|failed`), `guardrails`/`guardrail_events`, `eval_suites`/`eval_cases`/`eval_runs`/`promotion_gates`, `feedback`/`online_eval_samples`/`quality_rollups`, `usage_ledger`/`budgets`, `webhooks`(path UNIQUE → flow), `widgets`(config, origin allowlist), `tags`/`folders`/`projects`/`templates`(**`manifest jsonb`, `source template_source /*builtin|imported*/`, `source_url text NULL`** — WS7)/`change_proposals`, `audit_log`.

### 10.3 RLS template (applied to every tenant-scoped table)

```sql
ALTER TABLE t ENABLE ROW LEVEL SECURITY;
ALTER TABLE t FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON t
  USING (workspace_id = current_setting('app.workspace_id')::uuid);
-- App connects as role tamtree_app: not table owner, NOBYPASSRLS.
-- Every request/activity session: SET LOCAL app.workspace_id = :ctx.workspace_id
-- (SQLAlchemy: event-listener on connection checkout inside the request/activity scope).
```

**Thread-store carve-out — the one documented RLS exception (TD1/A1, normative).** LangGraph's `PostgresSaver` manages its own tables (`checkpoints`, `checkpoint_writes`, `checkpoint_blobs`) keyed only by `thread_id` — they cannot carry the RLS template, yet they hold the highest-sensitivity data in the system (full conversation content, tool results, agent scratch state). Compensating isolation, all three parts mandatory:

1. **Dedicated schema + role:** the checkpointer tables live in Postgres schema `threads`, owned by role `tamtree_threads` (migration `0046_threads_role`), granted **only** to ai-workers (§10.1) — api/engine/batch physically cannot read a thread. The ai-worker's checkpointer pool connects on `TAMTREE_THREADS_DATABASE_URL` as `tamtree_threads`; no other component holds it.
2. **Derived thread keys — raw `PostgresSaver` is never used directly.** `packages/ai/checkpointer.py`:

```python
class TenantCheckpointer:
    """The ONLY path any Tamtree code takes to the thread store (§19.4).
    Wraps AsyncPostgresSaver configured against the `threads` schema."""

    def __init__(self, saver: AsyncPostgresSaver) -> None:
        self._saver = saver

    @staticmethod
    def thread_key(workspace_id: str, conversation_id: str) -> str:
        # Key is DERIVED from the tenant: a leaked/guessed conversation_id
        # can never address another workspace's thread.
        return f"{workspace_id}:{conversation_id}"

    def config_for(self, workspace_id: str, conversation_id: str) -> dict:
        return {"configurable":
                {"thread_id": self.thread_key(workspace_id, conversation_id)}}

    async def erase_conversation(self, workspace_id: str, conversation_id: str) -> None:
        """GDPR path: delete checkpoints/checkpoint_writes/checkpoint_blobs
        rows for the derived key; called per-thread by the privacy-erase sweep."""

    async def prune(self, thread_key: str, keep_last: int = 20) -> None:
        """§10.4 checkpoint pruning: LangGraph needs only the latest
        checkpoint to resume; older ones are storage, not function."""
```

3. **GDPR erase spans the thread store explicitly:** `POST /api/privacy/erase` resolves the subject's `conversations` rows, derives the thread-key set, and calls `erase_conversation` for each — plus runs/steps/memories/KB/feedback as before. Thread-store tenant-leakage tests ship in the §13 multi-tenancy suite (same standard as the vector-adapter conformance tests).

This carve-out is recorded as the sole exception to the "no table without `workspace_id` + RLS" prohibition (§19.4) — the prohibition stays honest.

`conversations` is the app-side index. Large payloads via `*_ref` to the object store.

*Validation:* with two workspaces sharing a `conversation_id` value, workspace A's `graph.invoke` can never rehydrate workspace B's thread (key derivation test); connecting as `tamtree_app`/`tamtree_engine` and selecting from `threads.checkpoints` fails at the DB layer; erase → subsequent `graph.invoke` on that conversation starts empty.

### 10.4 Data lifecycle (retention, partitioning, pruning — A4/TD5)

- **Partitioning (in migration 0001, non-negotiable):** `run_steps`, `guardrail_events`, `usage_ledger`, `online_eval_samples` are declaratively partitioned by month (`PARTITION BY RANGE (created_at)`). A tamtree-system scheduled workflow pre-creates next month's partitions and detaches/drops expired ones. At 100 runs/min × 20 steps these tables grow ~2.9 M rows/day — partition pruning is what keeps the shared OLTP instance healthy next to pgvector HNSW builds.
- **Retention:** `workspaces.settings.retention_days` (default **365** in core; `null` = keep forever) — `RetentionPurgeWorkflow` (tamtree-system, monthly Temporal Schedule) drops expired partitions and deletes the corresponding object-store prefixes (`ws/{id}/runs/…`). Retention is also the natural first paid lever: the seam (`settings.retention_days` + `EntitlementGate` §17.7) ships now; billing-grade enforcement UI can live in an application extension later.
- **Checkpoint pruning:** keep the last **20** checkpoints per thread (LangGraph needs only the latest to resume); pruning runs inside the same purge workflow via `TenantCheckpointer.prune` (§10.3).
- **Capture opt-out:** `settings.capture_prompts=false` stops writing `prompt_ref`/`raw_completion_ref` (usage metadata still recorded) — the compliance answer for prompt-shy workspaces (WS3).
- **Idempotency-key sweep:** expired `idempotency_keys` rows (§10.2) are deleted by the same workflow.
- **Resume-token sweep (§17.13):** `ResumeTokenSweepWorkflow` (tamtree-system, hourly Schedule `tamtree-resume-token-sweep`) revokes `prepared` resume tokens more than an hour old — their activity died before returning — except a Wait node's, which `$execution.resume_url` may mint long before the Wait is reached; and deletes rows 30 days past `expires_at`, with their `ws/{id}/resume/…` callback bodies. Per workspace under RLS, capped per tick.

*Validation:* insert rows across two calendar months, set `retention_days=30`, run the purge workflow → old partition gone, current intact, matching object-store prefix deleted; prune a thread to last-20 → the conversation still resumes correctly; with `capture_prompts=false` a run writes no `prompt_ref` yet the ledger still records tokens/cost.

---

## 11. API Surface & Conventions

### 11.1 Conventions (normative)

- **Auth:** `/api/*` = session cookie `tamtree_session` (HttpOnly JWT, 24 h, claims `{sub, ws, role, tv}`; `alg` pinned to HS256, `tv` checked against `users.token_version` on every request — SEC-A3; cookie flags and prod boot-refusal per SEC-A3); `/v1/*` = `Authorization: Bearer tk_<key>` (API key: `tk_` + 32 random bytes base62; stored as SHA-256, compared via `hmac.compare_digest`; `prefix` column enables lookup — SEC-A5; `/v1` handlers ignore cookies entirely); widget endpoints = `Authorization: Bearer vt_<visitor JWT>` (claims + origin re-validation per SEC-E4).
- **CSRF (SEC-A4):** state-changing `/api/*` requests require header `X-Tamtree-Client: studio`; CORS on `/api` allows only the `TAMTREE_PUBLIC_URL` origin.
- **API-key scopes:** `run:flow`, `read:runs`, `write:flows`, `read:usage` (opt-in; engine API A5), `read:assets` (opt-in; engine API D1), `read:apps`/`publish:app` (D16), `admin` (superset), and the Tamtree MCP authoring split (2026-10-29): `read:workspace` (flows, drafts, catalog, skills, credential metadata, settings), `draft:flows` (drafts, validate, draft restore, template install as drafts — never publish/delete/activate), `write:skills`, `write:credentials` (setup links, test, delete — never a secret), `write:settings` (budget, default model, plugin switches) and `manage:keys` (list/revoke — never mint). `write:flows` implies `draft:flows` + `read:workspace`, so pre-split keys keep their routes. Every `/v1` route declares its required scope in its decorator; a CI collection test fails on any undeclared route (default-deny, SEC-A5).
- **Key owner and expiry (Tamtree MCP M1):** `api_keys.created_by` (the minting user) and `expires_at` (migration `1792800000`). An expired key is refused (401). A key with a creator is narrowed **on every request** to the creator's *current* grants (§7 **Access control**; viewer: reads; editor: drafting, running, skills, credentials, `write:flows`, `publish:app`; admin: `write:settings`, `manage:keys`, `admin`) — demotion shrinks the key, removal resolves it to 401. Minting refuses a scope the minter does not hold (422). Pre-M1 keys (`created_by` NULL, `expires_at` NULL) are unchanged. `api_keys.mcp_flow_tools` (default true) keeps the per-flow MCP tools for pre-existing integrations.
- **Errors:** always `{"error": {"code": string, "message": string, "detail": object|null}}`. Codes: `validation_error 422 · unauthorized 401 · forbidden 403 · not_found 404 · conflict 409 · rate_limited 429 · quota_exceeded 429 · budget_exceeded 402 · unpriced_spend_blocked 402 · internal 500`.
- **Pagination:** cursor-based — `?limit=50&cursor=…` → `{"items": [...], "next_cursor": string|null}`.
- **Idempotency:** `Idempotency-Key` header honored on `POST /v1/flows/{id}/run` (maps to `runs.idempotency_key`; replay returns the original run).
- **OpenAPI:** FastAPI-generated at `/v1/openapi.json` and `/api/openapi.json`; the `/v1` schema snapshot is committed and diffed in CI (breaking-change detection).

### 11.2 Endpoints (representative)

```
# Execution (/v1, API-key auth)
POST /v1/flows/{id}/run[/stream]      sync≤timeout | 202 | SSE (token+step)
GET  /v1/runs?flow_id&status&since&until&metadata.<k>&end_user_id|end_user_ref   filtered run list (cursor)
GET  /v1/runs/{id}[/steps|/stream]    status/trace/re-attach (Last-Event-ID)
GET  /v1/runs/{id}/{output|events}    assembled output · persisted trace (after_seq/types)
GET  /v1/approvals                    parked runs + what each gate asks (same filters as /v1/runs)
POST /v1/runs/{id}/{message|cancel|retry|feedback}
GET  /v1/usage/summary                 month-to-date spend in three cost bands + budget (read:usage)
GET  /v1/runs/{id}/assets · /v1/assets/{id}/content   files a run saved; attachment-only bytes (read:assets)
PUT|GET|DELETE /v1/flows/{id}/callback · POST …/callback/rotate   signed run.completed / run.awaiting_human POSTs (write:flows)
POST /v1/flows/{id}/conversations     GET/POST /v1/conversations/{cid}[/message|/stream]
POST /v1/conversations/{cid}/turns/{run_id}/retry   Retry from where it failed: a new run resumes the failed latest turn (run:flow, §6.9)
POST /v1/widgets/{id}/session         origin-checked → visitor token (vt_…)
GET  /v1/mcp                          MCP server: authoring + management tools, each the in-process twin of one /v1 route below (same scope, same audit); per-flow run tools for keys with mcp_flow_tools
GET  /v1/node-types[?q] · /v1/node-types/{type} · /v1/credential-types · /v1/templates[?q]   catalog (read:workspace)
GET  /v1/flows/{id}/draft · /v1/flows/{id}/drafts   draft + revision_id · Draft history (read:workspace)
POST /v1/flows/validate · POST /v1/flows {publish:false} · PUT /v1/flows/{id} · PATCH /v1/flows/{id}/nodes/{node_id} · POST /v1/flows/{id}/drafts/{rev}/restore · POST /v1/templates/install   draft-only writes (draft:flows)
POST /v1/flows/{id}/test-run           the draft; dry run by default (side-effecting steps skip unless in allow_side_effects); stop_after · source_run_id · case_id (run:flow)
GET  /v1/assets?tag&kind&q             asset metadata, never bytes (read:assets)
/v1/skills[...import-source] · /v1/credentials[/setup|/{id}/test] · /v1/settings · PUT /v1/budgets · /v1/models[/default] · PATCH /v1/plugins/{name} · /v1/keys   workspace management allow-list (scopes per §11.1)
POST /webhook/{path}                  registered webhook triggers (webhook role)

# Studio (/api, session auth)
/api/{flows,agents,tools,models,skills,policies,personas,credentials,triggers,widgets}
POST /api/flows/{id}/publish          runs promotion gates → new flow_version
POST /api/templates/import            URL or uploaded package → validate → map credentials/models → drafts
GET  /api/flows/{id}/export           flow + dependency closure → template package (secret-scanned)
/api/templates                        gallery (builtin from examples/ + imported)
/api/knowledge-bases[...documents|reindex|search]
/api/guardrails · /api/memories · /api/evals[...run] · /api/promotion-gates
/api/flows/{id}/simulate · /api/runs/{id}/fix · /api/feedback
GET  /api/runs?conversation_id=       the executions list; a conversation's turns, each with its `turn`
GET  /api/runs/grouped                the same list, each conversation folded into one row (any turn matches the filters)
GET  /api/conversations/{id}          one chat as a transcript: totals, 20 turns per page (`before_turn`)
/api/{usage,budgets,keys,audit,source-control/{push,pull,diff},privacy/erase}
/api/workspaces[...members]           # provisioning API — the SaaS control-plane seam
/api/oauth/callback                   # OAuth2 redirect target — one URL per instance
/api/oauth/callback/{credential_id}   # legacy alias, for flows authorized pre-stable-URL
```

---

## 12. Repository Layout (fresh dedicated repo, D8)

P0.1 creates a **new repo** (`tamtree/`); this planning repo stays behind as the archive. This document is copied to `docs/architecture.md` in the new repo; `ROADMAP.md` goes to its root.

> **The Tamtree kernel (D10, normative)** = `packages/engine` + `packages/kernel`. The kernel must compile, boot, and run a trivial pipeline with **zero** extension packages installed — verified at every release by the `tamtree-kernel-smoke` CI test (§13). Everything else — nodes, guardrail detectors, eval judges, memory stores, knowledge sources, the application extension — is an extension loaded through the plugin registry (§17.8). Full extensibility rules in §20.

```
tamtree/
├── packages/            # FSL-1.1-ALv2, except plugin-sdk/ and widget/ (Apache-2.0, §8)
│   ├── engine/          # KERNEL: workflows, activities, graph model, expressions (no HTTP deps)
│   ├── sdk/             # KERNEL: contracts (§17), PluginRegistry, manifest schemas, contract-test bases (tamtree-kernel)
│   ├── plugin-sdk/      # published as tamtree-plugin-sdk: re-exported Protocols + manifest schema +
│   │                    #   contract-test bases + `tamtree plugin test` CLI (plugin authors never need the monorepo)
│   ├── server/          # FastAPI app: REST, auth, webhook role, SSE, template import/export
│   ├── ai/              # LiteLLM layer + adapter, deepagents harness (harness.py), skills, personas, memory, RAG, MCP
│   ├── guardrails/      # built-in detector pack (a first-party plugin: GuardrailDetector impls)
│   ├── evals/           # built-in judges (EvalJudge impls), suites, gates, simulation
│   ├── nodes/           # connector framework + built-in nodes (first-party plugin)
│   ├── runner/          # sandboxed code/tool execution (ToolRuntime impls)
│   ├── frontend/        # React editor SPA
│   └── widget/          # embeddable widgets (Preact)
├── deploy/              # docker/ (Compose), helm/, terraform/ (post-v0.1)
├── docs/                # architecture.md (this file), guides
├── examples/            # sample flows — each is a valid template package (§17.9); doubles as golden-file + import-path corpus
│   └── plugins/         # worked example plugins (tamtree-guardrail-example/) — the community template
├── e2e/                 # Playwright suites
├── Makefile             # bootstrap / dev / test targets — the product loop (WS8 Local development shapes)
├── CONTRIBUTING.md      # contributor quickstart: product loop, §19.1 gates, §13 coverage gates
└── ROADMAP.md           # single source of truth for progress (resumability protocol)
```

---

## 13. Testing Strategy

Tests are part of every task's definition of done; no phase exits without green CI. **Tooling:** pytest(-asyncio/-cov), testcontainers (PG/Redis/Temporal via `temporalio` dev-server or container), **Temporal time-skipping test environment** (`temporalio.testing.WorkflowEnvironment`) for replay/determinism/Signal tests, respx (HTTP mocking), hypothesis, Vitest/RTL, Playwright, Locust; ruff + mypy --strict, eslint + tsc. **Coverage gates:** engine ≥ 90 %, ai/guardrails/evals/sdk ≥ 85 %, server/nodes ≥ 80 %, frontend ≥ 70 % (non-view).

**FakeModel fixture (normative):** `packages/ai/tests/fakes.py` provides a scripted chat-model double implementing the chat-model surface behind the `providers.py` adapter (drop-in for both direct LiteLLM calls and the deepagents harness) — fixed tool-call sequences, streamed chunk timing, token counts — so every agent/crew/guardrail/eval test is deterministic with **no API keys in CI**. Live-provider smoke (one API model + Ollama) runs on demand only: the `live-smoke` workflow, started by hand (no schedule since 2026-10-31, to save Actions minutes and API tokens).

**Kernel & plugin tests (release-blocking, §20):** `tamtree-kernel-smoke` — boot API + worker with **zero plugins registered**, run a `Set → Wait → Set` pipeline, assert success (the regression net against accidental core growth) · per-Protocol **contract-test suites** in `packages/kernel/tests/contracts/` (plugin authors run them via `tamtree plugin test`) · manifest validation tests (contract-semver mismatch → plugin refused with a clear error; undeclared capability use → refused).

**Dual-checkpoint chaos suite (release-blocking, §6.4.1):** one test per failure-matrix cell C1–C7 (`tests/chaos/test_dual_checkpoint.py`) — SIGKILL mid-superstep, fault-injected checkpoint writes, racing duplicate attempts, Continue-As-New with a pending interrupt, upgrade drill — FakeModel call-count and idempotency-ledger assertions in every cell.

**Security acceptance suite:** every SEC-* control's *Accept* line (§7.1) is a required test, tagged `security`, landing in the phase given by the §7.1.I sequencing table; a phase's exit criterion includes its security tests. Highlights: SSRF table-driven suite (metadata IP, localhost ports, decimal-IP, DNS-rebinding mock, redirect-to-private), sandbox drills (fork-bomb/memory/network/stdout), redaction at all three choke points, thread-store tenant-leakage tests (§10.3), DB-grants matrix (§10.1), append-only audit_log.

Per-layer highlights: engine golden-file corpus (`examples/` is the corpus; goldens assert against the canonical `FlowDefinition` schema §17.10; `UPDATE_GOLDENS=1` regenerates) + property-based DAG tests (always terminates, never drops/duplicates items, topological order) + expression escape suite + Temporal replay/patching/idempotent-checkpoint tests · connector cassette contract tests + credential redaction tests (secrets never in run data/logs/API responses — three choke points per SEC-B3) + OAuth2 mock-IdP · RAG retrieval-quality labeled corpus (RRF ≥ dense-only and FTS-only on recall@k) + **adapter conformance suite incl. tenant-leakage tests** · guardrail adversarial cases (injection blocked, PII redacted, ungrounded flagged, escalation fires; inline-tier latency budget asserted) · eval-gate invariants (failing suite blocks publish) · **resource round-trip** (export flow → §17.10 YAML → re-import → resource-identical; editor-saved JSON == YAML→model→JSON; secret scan asserts no secret material in any package; imported skills land quarantined; triggers land disabled) · **policy-enforcement tests** (editor role cannot detach/downgrade a mandatory policy; v1.1: `policy_compliance` failure blocks publish, mandatory guardrail rules cannot be disabled per-agent) · **multi-tenancy tests:** RLS matrix (role × endpoint × workspace), **thread-store leakage (§10.3)**, **DB write-grants matrix (§10.1)**, quota enforcement (incl. worker-crash quota-leak regression, TD2), budget kill-switch · **event-pipeline tests** (lifecycle replay gap-free under 5 000-token load; sync-run subscribe race, §6.10) · widget bundle-budget + cross-origin Playwright embed + security tests · **WS9 authoring journey tests** (Playwright, per artifact) · deploy smokes (Compose clean-machine, kind Helm — incl. securityContext snapshot per SEC-D2, trivy) · load smoke (100 concurrent webhook runs + 50 chat sessions; one-tenant-burst fairness test per §6.5).

---

## 14. Implementation Phases

Tracked in [ROADMAP.md](https://github.com/tamtree/tamtree/blob/main/ROADMAP.md) — the authoritative task list with per-task **Build/Accept** criteria. Summary: **P0** scaffold & contracts (fresh repo, RLS baseline + **table ownership grants (§10.1)** + **partitioning (§10.4)**, ee-seam, **plugin registry + manifest schemas + kernel-smoke test (§20)**, CI incl. SEC-G2 gates) → **P1** durable execution core (incl. `SafeHttpClient`, sandbox spec, dual-checkpoint chaos suite) → **P2** editor MVP (+ WS9 authoring journeys, §17.10 schemas — **both gate P2 work starting**) → **P3** triggers → **P4** AI core (crews, threads via `TenantCheckpointer`, HiL, skills, cost) → **P5** connectors & MCP → **P6** knowledge & memory → **P7** trust layer (two-tier guardrails, offline evals, gates, skill scanning) → **P8** widgets (chat) → **P9** platform completeness → **P10** deployment & v0.1 release. Security controls land per the §7.1.I sequencing table.

> **Scope note (D10):** the extensibility scaffolding (registry, manifests, contract tests, kernel smoke) costs ~1–2 weeks concentrated in P0, while no plugins exist yet. Retrofitting it after community plugins start landing as special cases costs 5–10× — it is deliberately in the v0.1 budget.

Dependencies: P2 needs P1; P4 needs P1/P3; P5–P9 need P1–P3 and are otherwise reorderable (P4/P6/P7 are the differentiators — pull forward if priorities shift).

### 14.1 v1.0 / v1.1 cut line (OC1/A11, normative)

The prior reviews' headline advice was "ship a small, sharp v0.1"; this cut line enforces it **inside** the existing plan — the phases survive, some deliverables move. Everything in the right column lands on a Protocol or format that ships in v1.0, so deferral costs no rework (exactly what the §20 investment bought — spend it):

| Ships in v1.0 (the moat + the wedge) | Moves to v1.1 (the seam that makes it cheap) |
|---|---|
| Kernel, contracts, plugin registry (P0) | Template package import/export pipeline + gallery (formats §17.9/§17.10 freeze in v1.0) |
| Durable execution + editor + triggers (P1–P3) | Policy→guardrail/eval compilation (advisory/mandatory prompt modules stay v1.0, OC2) |
| Crews, threads, HiL, cost ledger (P4) | Online evals + drift alerts (offline evals + promotion gates stay v1.0) |
| MCP client/server + ~10 programmatic connectors (P5) | Chroma + OpenSearch adapters (pgvector + Qdrant stay; §17.5 Protocol unchanged) |
| Knowledge/RAG (P6; since knowledge-plugins, on the customer's own store) | ~~Declarative HTTP connector executor (OC3)~~ — **pulled into v1** (§17.3); only declarative-node *palette* wiring remains |
| Guardrails (two tiers) + offline evals + gates (P7) | Skill `git` source (inline stays; `SkillSource` seam holds) |
| Chat widget (P8) | Form/button widgets |

`ROADMAP.md` mirrors this: v1.1 items carry a `[v1.1]` tag and the executor skips them until v1.0 ships. The frozen-format rule is what makes the deferrals safe — **no format or Protocol in the right column may change when its feature lands.**

**Resumability protocol** (why a session can stop at any point and be resumed by anyone):

- `ROADMAP.md` is the single source of truth for progress; a task's checkbox is ticked **in the same commit** that completes it.
- One commit per completed task (or small coherent group), conventional message carrying the task ID (`feat(engine): P1.4 …`). Never leave uncommitted work at a stopping point.
- **Main is always green**: every task lands with its tests passing; a phase is done only when its exit criterion passes. No task depends on an unfinished sibling.
- `ROADMAP.md` ends with a **Session notes** section: at every stopping point, 3–5 lines on what's in flight, known loose ends, and the exact next action (per-task loop in §19.1).
- **To resume (human or agent):** read `ROADMAP.md` → run the test suite to confirm green → start the first unchecked task.

---

## 15. Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Temporal adds a container + concepts to the self-hosted quickstart | a single `temporalio/server` container sharing the bundled PG (dev-grade, documented as such; `auto-setup` was retired by Temporal after 1.29.7); prod Helm uses the proper Temporal chart with dedicated PG; users never write Temporal code — it's internal |
| LangGraph-inside-activity nondeterminism / double-spend on retries | All LLM/tool I/O strictly in activities; deterministic workflow code enforced by replay tests; checkpoint-resume per superstep (§6.4); idempotency keys on side-effecting tools |
| Temporal payload limits / history bloat | Refs-not-payloads discipline (§6.2); Continue-As-New at 40 turns; large payloads in object store |
| LiteLLM/LangGraph/deepagents API churn | All wrapped behind thin internal seams (`packages/ai/providers.py`, `packages/ai/harness.py`); `deepagents` is the fastest-moving of the three — nothing outside `packages/ai` may import it or `langchain` (import-linter); versions pinned in lockfiles; upgrades are isolated commits with the FakeModel suite as the regression net. Fallback: every adopted middleware sits behind the §5.1 matrix — if one breaks or is abandoned, it is replaced behind `harness.py` without contract changes |
| RLS performance / bypass mistakes | RLS on from day one in core (continuously exercised); `FORCE ROW LEVEL SECURITY`; app role cannot bypass; indexes lead with `workspace_id`; authz-matrix tests |
| Protocol churn breaks community plugins | SDK contracts are semver'd; deprecation policy (§20): old + new Protocol coexist ≥ 1 minor release with `DeprecationWarning`, removal only at a major; contract tests ship in `tamtree-plugin-sdk` so authors catch breaks before users do |
| Malicious or broken template imports | Templates carry references, never secrets/data (scanned at export **and** import); manifest validation fails fast; imported skills quarantined until scanned; Code nodes flagged for review; triggers arrive disabled; everything installs as drafts behind the publish + promotion-gate path |
| Core accretes special cases ("Big Ball of Mud") | Named kernel + `tamtree-kernel-smoke` release gate; every swappable capability behind an SDK Protocol + registry; OCP rule enforced by import-linter, not review (§20) |
| License backlash / ambiguity | Nothing in the core is capped or locked, and it is complete on its own (§8); each release opens to Apache-2.0 after two years; the core is never called open source; license texts get legal review before the first public release |
| Scope creep (ambitious v1 surface) | **v1.0/v1.1 cut line (§14.1)** inside P0–P10: template pipeline, policy compilation, online evals, 2 of 4 vector adapters, declarative executor, form/button widgets all deferred to v1.1 on frozen v1.0 seams. Explicitly **post-v1**: insights auto-mining, channel adapters, canary/shadow rollouts, external secrets providers, Terraform, marketplace, K8s per-tool pod isolation, schema-per-tenant options |
| Solo/small-team bus factor | ROADMAP resumability protocol; every phase leaves a shippable, tested state |

## 16. Explicit Non-Goals (v1) & Post-v1 Roadmap

Connector-count parity with n8n · multi-main HA · SAML/LDAP in core (an application extension, §8) · **plugin/template marketplace & hosted registry** (post-v1 — but both manifest formats (§17.8, §17.9) accommodate distribution from day one, so the marketplace is an additive service, not a format migration) · billing · mobile · voice · auto-insights (post-v1; the Composer shipped 2026-08-01, §6.13) · per-end-user OAuth-on-behalf-of (post-v1) · **any telemetry/phone-home (D7)**. Interfaces are kept open; none of these require core changes later.

**Post-v1 roadmap** (sequenced after v1; nearly all are additive plugins/services on existing seams, not core changes):

- **Channel adapters** — Slack/Teams/WhatsApp/email ingress; each maps a channel event → a run/conversation, reusing the SSE/Signal plumbing (§6.9–6.10) and `end_users` identity (WS3).
- **Human approval inbox** — a cross-run queue of pending `escalate_to_human`/approval items with assignment and SLA, approvable from Slack/email — sits on the existing `interrupt()` + Signal mechanism (§6.8).
- **Canary / shadow / A-B rollout** of flow versions + instant rollback, decision-driven by the `quality_rollups` online-eval readout (WS4; an application extension).
- **Playground** — interactive test harness (arbitrary input → live trace → tweak), pairs with simulate mode.
- **Per-end-user OAuth-on-behalf-of** — credential vault so an agent can act as end-user X (their Google/GitHub token) for user-scoped tool calls.
- **Semantic tool selection (tool RAG)** — for large tool catalogs, retrieve the relevant subset per task instead of prompting with all tools (reuses the pgvector substrate).
- **More crew topologies** — peer handoff (swarm), debate/critic, blackboard — beyond the hierarchical lead→members crew.
- **Rich/generative UI streaming** — structured artifacts (tables, citations, forms) beyond tokens; plus a global run-tree budget/depth guard for nested crews.
- **Insights auto-mining** (ranked cost/latency/quality suggestions from run history, one-click-appliable through eval gates). *(**Composer** — NL→flow/crew generation — was the other half of this item and is no longer post-v1: it **shipped 2026-08-01** as WS5's Composer panel + §6.13, closing the A22 competitive-timing bet against n8n's AI Workflow Builder. Example-pairs→flow was not part of wave 1 and stays here. Wave-1 follow-ups named but not built: rebase-on-conflict instead of the canvas soft freeze, ledgering Composer spend to `usage_ledger`, driving the code-safety scan from WS4 workspace guardrail policies rather than the built-in AST scan, and linting/dry-running JavaScript bodies.)*
- **Chat-trigger node** — a first-class conversational entry node for crews (the long-term answer to CV5: a crew starts from a conversation, not a trigger). Its absence is why v1 keeps `pipeline` and `crew` as two flow types with a forced upfront choice; adding it is the precondition for **revisiting flow-type unification** (a single canvas where "is it a chat app?" is answered by which trigger you use). *Dated bet (crew-canvas gap review §4, 2026-07-20): revisit unification at v1.1. The Composer note it was paired with has since resolved (shipped 2026-08-01) — and the Composer's Build | Test tab strip, which puts crew building and crew testing side by side in one panel, is a first taste of the unified surface this bet is about.*
- **Python authoring DSL** (code-first flow/agent definition) — explicitly deferred by D13; the content tier ships UI + templates + portable YAML (§17.10) in v1, with the code framework existing only at the node/plugin tier (§20.5), matching the n8n benchmark. *(Was "revisit alongside Composer"; the Composer shipped 2026-08-01 and, by authoring through the canvas draft rather than through a text format, weakens rather than strengthens the case for a DSL — the natural-language surface now covers much of what a code-first author wanted. Still deferred, now on its own merits.)*
- **Hosted plugin/template marketplace & registry** — additive service on the §17.8/§17.9 manifest formats.
- **External secrets providers** — Vault / AWS Secrets Manager / Doppler via `tamtree.credential_providers` (§4 BYO table, §17.8).
- **Log streaming / audit export** — webhook/Datadog/SIEM sinks (`AuditSink`, §17.7 — an application extension).
- **Terraform modules** — AWS/GCP/Azure one-`apply` stacks (WS8).
- **K8s per-tool pod isolation profile** — `K8sPodToolRuntime` (§17.6, WS8).

---

## 17. Normative Contracts (`packages/kernel` — implement exactly; extend, don't change)

These are the contracts every package builds against. They are defined once in `packages/kernel` at P0.4, **semver-versioned** (the version plugins compile against in their manifest, §17.8), and **append-only within a major** (new optional fields OK; renames/removals follow the deprecation policy in §20). Every Protocol here ships with a contract-test base class in `packages/kernel/tests/contracts/`.

### 17.1 Items

```python
class BinaryRef(BaseModel):
    id: str                                  # uuid
    file_name: str | None = None
    mime_type: str
    size_bytes: int
    storage_key: str                         # "ws/{workspace_id}/binary/{id}"

class Item(BaseModel):
    json_: dict[str, Any] = Field(default_factory=dict, alias="json")
    binary: dict[str, BinaryRef] | None = None   # named attachments
```

### 17.2 Node manifest

```python
class PortSpec(BaseModel):
    name: str = "main"
    type: Literal["main", "error",
                  "ai_model", "ai_tool", "ai_memory", "ai_knowledge",
                  "ai_persona", "ai_skill", "ai_guardrail"] = "main"
    required: bool = False
    max_connections: int | None = None
    output_schema: dict[str, Any] | None = None   # what this port carries (§17.12)

class ParamOption(BaseModel):
    value: str; label: str

class ParamField(BaseModel):
    name: str; label: str
    type: Literal["string", "number", "boolean", "options", "multi_options",
                  "json", "code", "credential", "notice", "collection"]
    default: Any = None
    required: bool = False
    description: str | None = None
    options: list[ParamOption] | None = None          # for options/multi_options
    display_options: dict[str, dict[str, list[Any]]] | None = None  # {"show": {"resource": ["message"]}}
    load_options_method: str | None = None            # dynamic dropdown hook

class CredentialRequirement(BaseModel):
    type: str                                          # e.g. "slack_api"
    required: bool = True

class NodeManifest(BaseModel):
    name: str                                          # unique: "tamtree-nodes.slack"
    display_name: str; description: str
    category: str; icon: str | None = None
    version: int = 1
    kind: Literal["action", "trigger", "ai_root", "ai_sub"]
    inputs: list[PortSpec]; outputs: list[PortSpec]
    params: list[ParamField]
    credentials: list[CredentialRequirement] = []
    http: HttpOperationSpec | None = None              # declarative connectors (WS2)
    side_effecting: bool = False                       # 2.9.0: sends, charges, writes or posts (§6.2.1)
    supports_dry_run: bool = False                     # 2.9.0: can build its request and skip the call
    safe_when: dict[str, list[Any]] = {}               # 2.9.0: params under which it is not side-effecting
```

**`icon` is a package-relative path to a bundled SVG, not a URL and not inline
markup** — e.g. `icon="icons/myvendor.svg"` for a file shipped inside the
plugin's own package, resolved with `importlib.resources.files(root_package) /
icon` the same way `tamtree-plugin.toml` itself is already located
(`registry.py`'s `_load_manifest`). The backend sanitizes the file once, at
plugin load (declarative tier: at template import — that tier's boot
equivalent), and serves it at `GET /api/extensions/{family}/{name}/icon`
(§17.8's "one route per family" pattern); the studio's palette resolves this
before any built-in brand mark, lucide icon, or category fallback
(`docs/contributing/deep-dives/adding-a-node.md`, `docs/developer-guide/package/manifest-and-capabilities.md#icon`).
Constraints, enforced at load/import time — a violation refuses the plugin at
boot (or the template at import) with a named error, never a silent
render-time fallback: SVG only, 20 KB raw ceiling, a declared square
`viewBox`. There is no runtime dependency on an external host: nothing but a
file the plugin's own package or template carries.

**`CONTRACTS_VERSION` (`tamtree_kernel._version`) is the semver a plugin compiles against** — the `[contracts] sdk` value in its `tamtree-plugin.toml`, and a mismatch is refused at boot with a clear error (§17.8, P0.6). It moves when this section's shapes move: **currently `2.9.0`** (Step Workbench: `side_effecting` / `supports_dry_run` / `safe_when` on the manifest, `dry_run()` / `report_sent()` on the context; numbered after PR #20's 2.7.0). An earlier revision of this note read `1.28.0`, raised from 1.13.0 by the workflow-nodes set (WS2) plus subsequent additive workstreams (see git history on `packages/kernel/tamtree_kernel/_version.py` for the full chain — this note tracks the current value, not every intervening bump), most recently the private-repo skills set, which added the `tamtree_kernel.git_auth` module (new importable surface; no Protocol gained a member, and `SkillSource.fetch` still takes a plain dict), and then the schema pipeline, which added `tamtree_kernel.contract` and `PortSpec.output_schema` (§17.12), and `ContractField.description` — a field's own sentence, carried from JSON Schema `description` to the surfaces that offer it. The latest bump adds `CredentialFieldSpec.default`, applied on create when the submitted field is blank, so a credential type whose URLs the vendor fixes can answer for them instead of every author retyping them. Additive changes take the minor; anything a compiled plugin could observe as a break takes the major.

### 17.3 Execution context (what a programmatic node sees)

```python
class ExecutionContext(Protocol):
    run_id: str; node_id: str; workspace_id: str
    logger: logging.Logger

    def input_items(self, port: str = "main") -> list[Item]: ...
    def param(self, name: str, item: Item | None = None) -> Any: ...      # expression-resolved
    async def credential(self, type_: str) -> dict[str, str]: ...          # decrypted; auto-redacted in logs
    async def refresh_credential(self, type_: str,
                                 rejected: dict[str, str]) -> dict[str, str] | None: ...  # 2.5.0: vendor refused the token; newer one, or None → reconnect
    def http(self) -> httpx.AsyncClient: ...                               # egress-policy-aware client
    async def put_binary(self, data: bytes, mime_type: str,
                         file_name: str | None = None) -> BinaryRef: ...
    async def get_binary(self, ref: BinaryRef) -> bytes: ...
    async def emit_event(self, event: "RunEvent") -> None: ...
    def dry_run(self) -> bool: ...                                          # 2.9.0: the guard asked for a dry run (§6.2.1)
    def report_sent(self, record: dict[str, Any]) -> None: ...             # 2.9.0: what it sent; redacted, stored on run_steps.sent

class Node(Protocol):
    manifest: ClassVar[NodeManifest]
    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]: ...  # port -> items
```

`ctx.http()` returns the **`SafeHttpClient`** (SEC-C1/C2, §7.1) — scheme check, DNS resolution pinning, private-range denial, per-hop redirect re-validation, egress-allowlist enforcement on resolved hosts, timeout and size caps. Because every node reaches the network through this seam, the SSRF policy carries to all six URL-fetching features automatically; raw `httpx` for user-supplied URLs is prohibited anywhere in the tree (§19.4).

#### The declarative operation spec and its runtime (OC3)

The counterpart of the above: what a **declarative** extension ships instead of a class. `HttpOperationSpec` is no longer a placeholder and OC3 is no longer deferred to v1.1 — it is the shared runtime of the declarative tier (§17.8), consumed by declarative knowledge sources today and declarative nodes later. **One spec, one executor:** a second near-identical runtime per family is precisely the duplication the two-tier model exists to prevent.

```python
class HttpOperationSpec(BaseModel):
    url: str                                   # supports {param.x} and {credential.y}
    method: Literal["GET","POST","PUT","PATCH","DELETE"] = "GET"
    headers: dict[str, str] = {}               # names and values templated
    query: dict[str, str] = {}
    body: dict[str, Any] | None = None
    auth: HttpAuthSpec | None = None           # header | query | basic | bearer
    pagination: HttpPaginationSpec = ...       # none | page | offset | cursor
    response: HttpResponseSpec = ...           # format + record_path
    per_item: bool = False                     # §6.6 per-item execution
```

`HttpPaginationSpec` carries the mode's parameter names, `page_size`, `cursor_path` and `max_pages`, **capped at 50** by the schema — a spec asking for more is refused where its author can see it, not silently clamped on a server they cannot inspect. `HttpResponseSpec` selects `json | jsonl | csv | text | bytes` plus a dot-path `record_path`. A `record_path` that does not resolve is an **error**: "the API returned nothing" and "your path is wrong" are different problems, and collapsing them makes a misconfigured source look permanently empty.

**Templating rules (normative — this is the security surface).** Interpolation is **value substitution, never string concatenation into a URL**. The template is split into its components first, then each position is rendered with the encoder that position requires, so a param carrying `../`, `?x=1` or `#frag` lands as an opaque path segment instead of restructuring the request.

- `{param.<name>}` interpolates a validated config param; `{credential.<field>}` a decrypted credential field. `{{` / `}}` are literal braces, and a stray brace is an error rather than literal text — a typo must not reach the wire as something the author believes was substituted.
- An unresolved or unknown placeholder is an **error, never an empty string.** A silently empty credential field means an unauthenticated request the author believes is authenticated, and the 401 that follows points at the wrong thing. The same rule covers a missing `auth` credential field.
- **CR and LF in a substituted value are rejected outright**, wherever they appear.
- `{credential.*}` may appear in `headers`, `query`, `body`, `auth` and a URL's *path* — but **never in a URL's scheme or host**, so a credential cannot be exfiltrated by pointing the request elsewhere. Refused at validation, before anything executes.
- Every request goes through `SafeHttpClient` under the workspace egress policy, and **the declarative tier gets no private-range exception** — that remains a code-tier, explicitly-gated decision.

The spec and the templating rules live in `packages/kernel`, because they must be enforceable at *validation* time; the executor lives in `packages/nodes` alongside the other node implementations, and `packages/engine` reaches it only through the registry. Wiring declarative nodes into the palette — making `NodeManifest.http` executable from the canvas — is a separate follow-on; the spec and its runtime are what land here.

### 17.4 Run events (SSE contract; discriminated on `event`)

```python
class _Base(BaseModel):
    event: str; run_id: str; seq: int; ts: datetime

class TokenEvent(_Base):        event: Literal["token"]; step_id: str; delta: str
class StepStartEvent(_Base):    event: Literal["step_start"]; step_id: str; node_id: str | None; node_type: str; iteration: int | None
class StepCompleteEvent(_Base): event: Literal["step_complete"]; step_id: str; status: str; duration_ms: int; output_ref: str | None; tokens_in: int; tokens_out: int; cost_usd: float
class ThinkEvent(_Base):        event: Literal["think"]; iteration: int; summary: str
class ActEvent(_Base):          event: Literal["act"]; iteration: int; act_type: Literal["tool", "delegate"]; target: str
class ObserveEvent(_Base):      event: Literal["observe"]; iteration: int; summary: str
class AwaitingHumanEvent(_Base):event: Literal["awaiting_human"]; kind: Literal["input", "approval"]; prompt: str; payload: dict | None
class HumanMessageEvent(_Base): event: Literal["human_message"]; content: str
class GuardrailEvent(_Base):    event: Literal["guardrail"]; rule: str; action: str; detail: str | None; member: str | None; delegation_id: str | None; direction: Literal["in", "out"] | None   # last three additive (2026-11-04): the crew member and delegation the decision was made inside, and which side of the model call it checked
class UsageEvent(_Base):        event: Literal["usage"]; tokens_in: int; tokens_out: int; cost_usd: float   # cumulative
class RunCompleteEvent(_Base):  event: Literal["run_complete"]; status: str; output_ref: str | None; duration_ms: int; total_cost_usd: float
class RunFailedEvent(_Base):    event: Literal["run_failed"]; error_code: str; message: str; category: str; ref: str | None; node_id: str | None; attempt: int   # §6.14 taxonomy; `category` is derived from `error_code`, never passed in

# Composer (§6.13) — additive, and the only events that ride a stream with no `runs` row behind it
class FlowEditEvent(_Base):     event: Literal["flow_edit"]; op: Literal["add_node","update_node","remove_node","add_connection","remove_connection","set_flow_settings"]; node_id: str | None; summary: str; detail: dict; revision: int
class ComposerDoneEvent(_Base): event: Literal["composer_done"]; status: Literal["applied","no_changes","failed"]; definition: dict | None; open_items: list[str]; revision: int

RunEvent = TokenEvent | StepStartEvent | ... | RunFailedEvent | FlowEditEvent | ComposerDoneEvent   # Annotated discriminated union
```

**Composer events (shipped 2026-08-01, `changes/03-2026-07-18-workflow-composer-chat/`).** Both are *additive*: no existing event's shape or terminal semantics change. `flow_edit` is advisory UI — one chip per mutation the agent applied to its working copy, `revision` being a 1-based op counter within the turn. `composer_done` carries the turn's authoritative product, the full `FlowDefinition` the client applies as a **single undo step** (`definition` non-null iff `status == "applied"`); `open_items` are advisory issues surfaced as a checklist. `composer_done` is **not terminal** in the §17.4 sense — `run_complete` still closes the stream and `TERMINAL_EVENTS` is untouched. Both ride the replayable Redis Stream, never the token pub/sub: a `Last-Event-ID` reconnect must be able to reconstruct a turn's whole edit sequence, and a dropped edit would leave the canvas disagreeing with `composer_done.definition`.

**Failure coordinates (shipped 2026-10-11, `changes/2026-09-12-code-node-error-line/`).** Additive, `CONTRACTS_VERSION` unchanged. A failed **Code** step's `step_complete` carries `error_line` (1-based, the editor's own gutter number — the code runs verbatim, compiled as `<code-node>`) and `code_hash` (FNV-1a/UTF-8 of the code that ran, `tamtree_nodes.code.code_digest`); both are `None` on every other step. The step row's error bag carries the same pair as `line`/`code_hash` (`CodeNodeError.as_node_error()`, read by `_step_error_bag` off any error with that method). The line is read by the launcher off the live exception — only `<code-node>` frames (Python) or frames of the step's own `AsyncFunction` (JavaScript, body offset +2) count, never printed text — and `run_code` drops any number outside the code the author wrote. A JavaScript syntax error, a timeout or a sandbox refusal reports none. The editor paints the line until the first edit, and for a flow run only while its buffer still hashes to `code_hash`; otherwise it says the number without marking it. `run_failed` carries `field`, the classified error's `RunError.field`, so the editor can open the parameter it blames.

**Delivery split (§6.10):** `TokenEvent` rides the best-effort pub/sub channel and is excluded from replay guarantees; every other event rides the Redis Stream with `Last-Event-ID` replay. `seq` is monotonic per run across the lifecycle stream only.

### 17.5 Vector store adapter (tenant isolation is unbypassable by construction)

**Knowledge lives only in the store the customer brings** (knowledge-plugins ADR).
Every knowledge base names its *backing*: `vector_store` — Tamtree chunks and
embeds, and a per-workspace vector-store connection holds text, metadata and
vectors through the adapter below — or `provider` — a `KnowledgeProvider`
(`tamtree.knowledge_providers`; core ships `http` and `mcp`) owns storage and
retrieval. A KB imported from a template arrives unbound and answers
`409 needs_storage` until bound. Tamtree's database holds no chunk text, no
vectors and no derived graph, and the object store holds no original once a
document's ingest is terminal. pgvector stays in Postgres for agent memory
only. An unreachable store is a typed, retryable `StoreUnavailableError`,
never an empty result. Optional adapter capabilities (`NeighborSearchable`,
`ChunkFetchable`, `ChunkIterable`) are asked for with `isinstance`; a KB whose
store lacks one shows that feature as unavailable.

```python
class KnowledgeProvider(Protocol):          # tamtree.knowledge_providers
    name: ClassVar[str]
    capabilities: ProviderCapabilities      # hybrid, rerank, filters, acl, ingest, sync, …
    async def search(self, request: RetrievalRequest) -> RetrievalPayload: ...
# Optional, asked for with isinstance: ProviderConfigurable, Ingestable,
# Syncable, Deletable, HealthCheckable.
```

```python
class Chunk(BaseModel):
    id: str; document_id: str; ord: int; text: str
    embedding: list[float] | None; metadata: dict[str, Any] = {}

class ScoredChunk(BaseModel):
    chunk: Chunk; score: float

class AdapterCapabilities(BaseModel):
    native_hybrid: bool = False; native_keyword: bool = False

class VectorStoreAdapter(Protocol):
    capabilities: AdapterCapabilities
    async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None: ...
    async def upsert(self, workspace_id: str, kb_id: str, chunks: list[Chunk]) -> None: ...
    async def delete(self, workspace_id: str, kb_id: str, *, document_id: str | None = None,
                     chunk_ids: list[str] | None = None) -> None: ...
    async def dense_search(self, workspace_id: str, kb_id: str, embedding: list[float],
                           k: int, filters: dict | None = None) -> list[ScoredChunk]: ...
    async def keyword_search(self, workspace_id: str, kb_id: str, query: str,
                             k: int, filters: dict | None = None) -> list[ScoredChunk]: ...
    async def hybrid_search(self, workspace_id: str, kb_id: str, query: str,
                            embedding: list[float], k: int,
                            filters: dict | None = None) -> list[ScoredChunk]: ...
    # Base class provides hybrid fallback: dense + keyword fused with RRF (k=60)
    # when capabilities.native_hybrid is False.
```

### 17.6 Tool runtime

```python
class ToolLimits(BaseModel):
    timeout_s: int = 60; memory_mb: int = 512
    allow_network: bool = False; egress_allowlist: list[str] = []

class ToolSpec(BaseModel):
    id: str; kind: Literal["native", "mcp_external", "community", "code"]
    side_effecting: bool = False
    endpoint: str | None = None            # mcp_external
    entrypoint: str | None = None          # native/community/code

class ToolResult(BaseModel):
    ok: bool; output: dict | None; error: str | None
    duration_ms: int; deduplicated: bool = False

class ToolRuntime(Protocol):
    async def execute(self, tool: ToolSpec, input: dict, *, workspace_id: str,
                      idempotency_key: str | None, limits: ToolLimits) -> ToolResult: ...
```

Implementations: `SubprocessToolRuntime` (v1 default — resource/time-limited subprocess, no network unless allowed), `McpHttpToolRuntime` (external MCP over HTTPS), `GrpcWorkspaceRuntime` (the App Runtime client, D16 — post-v1; **supersedes the name `K8sPodToolRuntime`** used before v1.7, because Kubernetes is a substrate detail the client never sees — the same driver dials a Compose-hosted agent on a self-host box).

**Driver model (normative, D16).** `GrpcWorkspaceRuntime` is a *client*, not a sandbox: it resolves `workspace_id` → runtime endpoint, dials mTLS gRPC (edge ⑦), and normalises the reply into the same `ToolResult`. The rules exist to keep a second driver from becoming a second execution path:

- **One selection point.** The driver is chosen in `build_tool_runtime()` (`packages/server/tamtree_server/tool_runtime_wiring.py`) and nowhere else, so the studio's Run-Code test and a published run always reach the same driver — a step must never behave differently because of where it was run from. Selection is **per workspace**, on the entitlement plus a healthy provisioned runtime (SEC-D3); where SEC-D3 forbids the subprocess driver there is no fallback, the node errors.
- **The endpoint comes from `workspace_runtimes`** (D16, migration `1787519060`, §10.1). One row per workspace, holding desired state (the row exists because an admin asked, through `/api/app-runtime`) and observed state (`status`, `endpoint`, `contract_version`, the last `IsolationReport` — written by the reconciler, which is the only thing that dials the pod). `PostgresEndpointResolver` returns an endpoint only for a row that is `ready`, at a contract major this build speaks, meeting the isolation floor; every other state resolves to `None`, which the driver reports as a failed step. The self-host resolver (`TAMTREE_APP_RUNTIME_ENDPOINT`, one address for the whole deployment) is refused at boot on the hosted profile: one address for every workspace is one pod for every tenant.
- **The reconciler is the actuator, and the only writer of observed state** (D16, batch 3). `WorkspaceRuntimeSweepWorkflow` ticks in `tamtree-system` on `TAMTREE_APP_RUNTIME_HEALTH_INTERVAL_S` (default 60 s), reconciling every row that is not `ready` plus every `ready` row whose health report has aged past that interval: install or roll the workspace's chart (`helm upgrade --install`, one release per workspace), dial `Health`, write back `status`/`endpoint`/`contract_version`/`IsolationReport`. **That interval is a security parameter, not a polling preference** — admission evaluates the isolation floor against the *stored* report, so a runtime that stops meeting it keeps admitting work for at most one interval. Every ambiguous outcome moves a runtime away from `ready`; `failed` is terminal (bounded by `TAMTREE_APP_RUNTIME_PROVISION_TIMEOUT_S`, default 10 min) so that "provisioning" cannot mean "forever". One workspace per activity: a tenant whose cluster is having a bad minute does not delay any other tenant's health report. On release the pod is torn down **before** the row is deleted, so "no row" never precedes "no pod".
- **The pod spec is the isolation floor, and it ships as a chart** (`deploy/charts/workspace-runtime` in `tamtree-runtime`, versioned with the agent image). gVisor `runtimeClassName`, `RuntimeDefault` seccomp, read-only root, all capabilities dropped, no ServiceAccount token, no service links, a memory-backed work dir, guaranteed QoS (requests = limits, so no noisy-neighbour channel across a tenant boundary), and a **default-deny NetworkPolicy in both directions** whose only ingress peer is the engine workers by namespace *and* pod label and whose only egress is DNS. The chart's render tests assert each of those, because a dropped line of YAML removes a boundary without breaking anything visible.
- **Edge ⑦ is mutually authenticated or it is not made.** TLS terminates in an Envoy sidecar with `require_client_certificate` and the platform CA pinned as the only trust root; the agent binds loopback and holds no key, so the material protecting the edge is never in the container that runs tenant code. The control plane's client identity is `TAMTREE_APP_RUNTIME_{CA,CERT,KEY}_FILE` — all three or none, and **hosted refuses to boot without them**. One credentials object is shared by the dispatch path and the reconciler's probe, so the reconciler cannot certify a runtime the driver would refuse to speak to.
- **Scale to zero, wake on demand** (D-RT1, closed). A `ready` runtime nobody has used for `idle_gc_seconds` (default 300; `0` opts out) is scaled to zero by the reconciler and recorded `sleeping` — the pod goes, the Service and the row's endpoint/contract/isolation stay, because all three were true when it last served and will be true again. **Sleeping is a lift, not a refusal**: admission asks whether a workspace *may* run code and a sleeping runtime may, so an idle workspace does not lose `code_node` for being idle. The dispatch path asks the narrower question and can change the answer — `PostgresEndpointResolver` marks the row `waking`, asks its waker to scale the release back up, and waits for the pod to serve before returning an address, bounded by `TAMTREE_APP_RUNTIME_WAKE_TIMEOUT_S`. Waking is the one actuation that is **not** the sweep's: someone clicked Run and is watching, and a reconcile tick is a minute wide. The resolver writes *demand* only (`waking`, `last_used_at` at minute resolution); what the pod **is** stays the reconciler's to observe, and its next tick records `ready`.
- **A new agent reaches tenants canary-first** (D16, batch 4, migration `1787778260`). A release names two digests — `TAMTREE_APP_RUNTIME_IMAGE_DIGEST` and `TAMTREE_APP_RUNTIME_CANARY_DIGEST` — and `workspace_runtimes.release_channel` (`stable` | `canary`, desired state, admin-settable at `PATCH /api/app-runtime`) decides who moves when. A canary workspace rolls onto the new digest immediately; every other workspace rolls only once that digest has been **healthy across the canary fleet** for `TAMTREE_APP_RUNTIME_CANARY_SOAK_HOURS` (default 24), and **not at all** while any canary runtime is `unhealthy` or `failed` on it. Three properties are deliberate: a deployment that labelled no canaries is not held (there is no programme to wait for, which is every self-host install); a workspace provisioning its *first* runtime during a promotion gets the current stable digest, because there is no running pod to protect; and the hold binds only while stable **equals** the canary digest, so pointing stable anywhere else — which is what a rollback is — rolls everywhere at once. The ordering lives here rather than in the release pipeline: CI states the intent, the reconciler paces it, and no CI job sleeps for a day.
- **No signature change.** `ToolRuntime.execute()` is unchanged — a driver is swappable precisely because the protocol above it is not. Both drivers pass the same `ToolRuntimeContract` (`packages/kernel/tamtree_kernel/testing/contracts.py`); the parity matrix is a recorded CI artifact, not a claim.
- **Version handshake.** The agent advertises `contract_version` in its gRPC health response; the client **refuses to dispatch** to an agent whose major version it does not know. The proto is additive-only within v1 and consumed as a published package (`tamtree-runtime-proto`), so either repo can release without the other.
- **Two nodes, one path.** The Code node (inline snippet) and the App node (`tamtree.app`, `app@version#entrypoint`, D16 batch 6) compile to the same `execute()` call through the same driver, entitlement, limits, idempotency key and audit record. Node types are an authoring surface; execution paths are a security surface — spend the first freely, the second never. The two differ at exactly one point, **admission**: a Code step *can* run in the worker's subprocess sandbox and is gated on whether it may (`code_node`, with the SEC-D3 lift), while an App step runs an image Pipeline B built for this workspace's runtime and has nowhere else to go — so it is gated on `app_runtime` alone, there is no lift to evaluate, and a denial is the tier's upgrade prompt rather than a security refusal.
- **An App step's deadline carries a wake budget** (D-RT10 (a), `APP_WAKE_BUDGET_S`, contracts 1.37.0). A pinned App version's pod exists because something pins it, so the first step to name a freshly pinned version arrives while that pod is still rolling out — and `retry_on_fail` is off by default, which made a pod seconds from ready a failed run. The client widens an **App** step's gRPC deadline by the budget (30 s) and the *agent* spends it, waiting out `UNAVAILABLE` on the App pod's `Health` before it forwards; a Code step's deadline is unchanged, because the pod it runs in was just woken and probed by the resolver. Two properties are normative. The wait comes out of **slack, never out of `timeout_s`** — an agent that finds no slack makes one attempt, which is what an older client gets. And it is spent on **`Health`, never on `Execute`**: a retry around the execution would re-run a tenant's App after a pod died mid-call, so only the probe that is free to repeat is repeated. Exhausting the budget still fails with *this App's runtime is not running yet*, which is the one forwarding failure worth retrying.
- **The selection point has to reach the node.** Both nodes are registered as *instances* built at import (§20 plugin discovery), each carrying the only runtime its own package can construct, so the driver `build_code_runtime()` chose has to be handed to them: `bind_code_runtime()` does it at boot for `tamtree.code` and `tamtree.app`, the same seam and the same call site that already attaches the package cache. Without it the decision is real but unreachable — the shape of a setting that silently does nothing, which is how an operator comes to believe it did something.
- **A published version's bytes are in the object store, and the row says where** (D16 batch 6, migration `1788123860`). Every publish route writes the tree to `ws/{workspace}/apps/{app}/{content_hash}.tar.gz` as a **deterministic** gzipped tar (sorted paths, zeroed mtime/uid/gid, zeroed gzip header) and records the key in `app_versions.context_uri` — part of the authored half, so it is covered by the same "no UPDATE at all" grant and is deliberately **not** in the engine's column-scoped UPDATE: Pipeline B reads where an App's source is, it does not get to move it. Determinism is load-bearing rather than tidy, because the key is the content hash: a timestamp in the archive would put two different objects at one key and "are these the bytes v3 was built from" would stop having an answer. Nullable, for an instance booted without an object store; the refusal belongs to the builder that needs the bytes, not to every publish.
- **Three publish routes, one door, and the third fetches** (D-RT9). `tamtree publish` and `tamtree/publish-action` post a tree; the **git-sync kind** (`apps.source_kind='git'` plus the binding columns) is the one where Tamtree fetches it — `POST /api/apps/{id}/sync` shallow-clones the bound `https://` repository at its ref, reads `tamtree.yaml` from the App's path, and lands on the same `publish_version()`, so an unchanged tree is the version that already carries it and the route is safe to call after every merge. The credential reaches git through `GIT_CONFIG_*` in the environment and never `argv` (`/proc/*/cmdline` is world-readable), behind the same host allowlist the skill importer uses; symlinks are skipped rather than followed, and `.git` is never part of a build context. Push-triggered publishing (a webhook on the binding) is the remaining half and needs a stored binding rather than a caller-supplied credential.
- **Pipeline B builds a published version into an image, and the row is what makes it runnable** (D16 batch 6). A publish inserts `pending`, starts an `AppBuildSweepWorkflow` (`tamtree-system`) and returns, and the same sweep on a backstop tick (`TAMTREE_APP_BUILD_INTERVAL_S`) catches what that missed; installed only where a builder is configured. The sweep claims each waiting version — `pending`, plus `building` rows whose worker went away — builds it, and writes back through the engine's column-scoped grant. The **claim is the mutual exclusion**: two workers scanning one tick both attempt `pending → building` and Postgres decides, so a version is built once however many workers saw it. Failure is split by *whose it is*: a fault the publisher can act on (packages that will not install, a tree that will not build, an image the scanner refuses) is terminal `failed` with a sentence on the row, while a fault of ours (no builder configured, a base image that disagrees with the fleet's digest, a BuildKit that is down, packages still resolving) leaves the version `pending` for the next tick — nothing dispatches to a version that is not `ready`, so waiting is the safe direction and a publisher never republishes over our configuration. A version whose `context_uri` is null is **refused rather than guessed at**: an empty tree would build, push, scan clean and execute nothing.
- **What an App image is, and where the knowledge lives.** `FROM` the agent image **by digest** (`TAMTREE_APP_BUILD_BASE_IMAGE`, which must be the digest the fleet's runtimes run — an App built on one agent and served by a pod running another is a skew nothing downstream would notice), the App's tree copied to `/app/src` and never installed, and the resolved lockfile installed exactly as a Code node's is (`--only-binary :all:`, `--require-hashes`, `--no-deps`). It is tagged by content hash under `ws/<workspace>/apps/<app>` in a **private, in-cluster** registry — an App image is tenant source code in a layer and never reaches a public index — with a per-App build cache, which is what the >95 % steady-state cache-hit target rests on. All of that lives in the runtime repository (`deploy/build/`, `docs/app-pipeline.md`), reached across the repo line as one JSON plan on stdin and one result object on stdout, the same way `helm` is reached for the chart. Trivy runs **after** the push, deliberately: scanning first needs an OCI-layout hop and a second tool, and what keeps a vulnerable image from running is the version row rather than its absence from a registry. The SBOM (REM-9) is filed beside the build context, keyed by the same content hash.
- **App images are collected, and a pinned version is never collected** (D16 batch 6, REM-7). `AppImageGcWorkflow` sweeps hourly and hands the runtime's reaper a **keep-map** — repository → the tags that still have a reason to exist. What survives: every version an App node still pins, in a published flow version *or* in a draft somebody is editing, however old it is; plus the last three versions of each App; plus any version still `pending`/`building`, whose image may be mid-push; plus the App's build cache. The pin rule is the App node's promise defended at the storage layer — a GC that deleted the image `app@3` names would make the pin mean "until three more publishes". Everything else goes, and a repository absent from the map entirely is an App or a workspace that no longer exists: that is REM-7's registry half, the object store's half being the existing `ws/{workspace}/` prefix sweep on workspace deletion. **An empty keep-map deletes nothing at all**, because an empty map is what a failed database read looks like and the difference between "nothing is worth keeping" and "we could not find out" is a fleet's images.
- **An App node's pin is checked at admission** (D-RT8). `app_id` + `version` + `entrypoint` must resolve, in the caller's workspace scope, to a published version whose `entrypoints` contains the name; a `failed` build is refused, while `pending`/`building` pass, because publish-App-then-wire-the-node is the ordinary order of work and Pipeline B takes a minute. A node stores `app_id`, never the slug: a slug can be renamed and a pin must not break when it is.
- **Payload discipline.** gRPC messages stay under the 10 MB inline cap; anything larger travels as an object-store ref with a short-lived presigned URL — the §6.11/§19.4 payload rule applied to the wire.

**`SubprocessToolRuntime` exact spec (SEC-D1, normative — no security judgment left to the implementer):** dedicated non-root UID; environment cleared to `PATH` + explicitly passed vars only; CWD = fresh per-invocation temp dir, deleted after; rlimits `RLIMIT_AS=memory_mb`, `RLIMIT_CPU=timeout_s`, `RLIMIT_NPROC=64`, `RLIMIT_FSIZE=64 MB`, `RLIMIT_NOFILE=256`; own process group, killed as a group at `timeout_s`+2 s grace; stdin/stdout JSON capped at 10 MB each (over-cap = node error, not truncation); network off via `unshare(CLONE_NEWNET)` on Linux, logged warning where unsupported (macOS dev), with `lo` brought **up** inside the new namespace — an empty netns leaves loopback down, which denies no capability an attacker wants and breaks every tool that serves its own content to its own child (a browser renderer above all). The two steps need different grants: `unshare` needs `CAP_SYS_ADMIN`, and bringing `lo` up needs `CAP_NET_ADMIN` on the worker (no user namespace is created, so creating the netns does not confer it). A worker with only the first still isolates, logs a warning naming `CAP_NET_ADMIN`, and loopback-using tools fail with `ENETUNREACH`. `RLIMIT_AS` is the one rlimit a **curated backend** may decline (`MediaLimits.limit_address_space`, contracts 1.36.0): it caps virtual address space, which a browser reserves by the terabyte against a sub-gigabyte working set, so the cap kills such a child at startup rather than bounding it. A backend that declines it owes a declared replacement ceiling. **The controls are applied after `exec`, never in a `preexec_fn`:** the runtime spawns a shim in the command's place, which applies them and `exec`s the real command, so they land in a fresh process image with no inherited state. This is normative rather than stylistic — a `preexec_fn` is what makes CPython `fork()` instead of `vfork()`, and a `fork()` in a process holding gRPC channels (every hosted engine worker, and the App Runtime agent) runs gRPC's `pthread_atfork` handler in a child that never touches gRPC: measured on a cluster at a fatal `CHECK` failure in ~33 % of forks and a step-killing SIGSEGV in ~4 %. The process group comes from `start_new_session` at spawn, so it exists before any child code runs. A control that cannot be applied stops the run before the command exists (`SandboxSetupError`) and is never reported as code that ran and failed. Trust boundary: defense-in-depth *within* a workspace, never hostile-tenant isolation (SEC-D3 — hosted multi-tenant requires the App Runtime driver above for Code nodes / `allow_network`).
*Accept:* fork-bomb, 2× memory balloon, `socket.connect` with network off, and 100 MB stdout each fail cleanly with the mapped node error; temp dir absent post-run.

**Where SEC-D1 lives (D17).** One implementation: `tamtree_exec.sandbox` (`packages/exec`), with `run_code`, the launchers and the error copy beside it in `tamtree_exec.code_execution`. `SubprocessToolRuntime` and the App Runtime agent both install that package, so the two drivers cannot enforce different boundaries. It is standard-library only and imports no other Tamtree package (import-linter Rule 9, `packages/exec/tests/test_standalone.py`). It takes its own `ExecLimits`, which the Code node copies from the runtime's `ToolLimits` at its one `run_code` call; a parity test fails if the two ever carry different fields.

**Idempotency (TD2/A2):** side-effecting tools require a key; the runtime deduplicates via the `IdempotencyStore` (§17.8; **v1 default: Postgres** — table `idempotency_keys(workspace_id, key, result_ref, expires_at)` with RLS, §10.2; TTL 24 h enforced by `expires_at` + the §10.4 sweep; Redis usable as an optional read-through cache only) and returns the stored result with `deduplicated=True` on replay. The dedup key matters precisely in the ugly window — tool executed, checkpoint write failed, activity retries — and the infrastructure incident that causes the retry is exactly the incident that empties a cache-grade store, so the write goes to Postgres: one small row per side-effecting call, OLTP-trivial next to the `run_steps` write that already happens per step. The runtime refuses `side_effecting=True` without a key.

### 17.7 Hook interfaces

```python
class WorkspaceContext(BaseModel):
    workspace_id: str; principal: str        # "user:{id}" | "apikey:{id}" | "visitor:{id}"
    role: str | None; scopes: list[str]

class WorkspaceResolver(Protocol):
    async def resolve(self, request: Request) -> WorkspaceContext: ...   # raises 401/403

class AuthProvider(Protocol):
    def routers(self) -> list[APIRouter]: ...                            # login/callback routes
    async def authenticate(self, request: Request) -> WorkspaceContext | None: ...

class EntitlementGate(Protocol):
    async def check(self, workspace_id: str, feature: str) -> bool: ...  # Core default: True

class AuditSink(Protocol):
    async def record(self, entry: AuditEntry) -> None: ...               # Core default: audit_log table

class Grants(BaseModel):                                                 # frozen
    workspace: frozenset[str]                                            # held on every resource
    by_project: dict[str, frozenset[str]] = {}                           # project id -> extra project-kind names

class AuthorizationPolicy(Protocol):
    resource_scoped: bool                                                # False: grants never vary by project
    async def grants(self, workspace_id: str, user_id: str, role: str | None) -> Grants: ...
```

`AuthorizationPolicy` (authz-framework, [ADR 0027](adr/0027-authorization-grants.md)) supplies a member's grants; the core sanitizes them (unknown names and workspace-kind names inside `by_project` are dropped) and evaluates them (§7 **Access control**). Unlike the other hooks its accessor returns `None` when nothing is registered; the API boot then registers `RoleTablePolicy` (the fixed-role table) only if no policy is registered yet, so a trusted extension's policy is never replaced. Plugins cannot register it: `_Registrar.register_hook` refuses every hook by name. It is not registered at worker boot, because no worker code makes an access decision. It is part of the internal core/enterprise contract, not the plugin contract, so `CONTRACTS_VERSION` is unaffected.

Plugins register via entry point group `tamtree.plugins`; core resolves at startup through the §17.8 registry (last registration wins; core defaults otherwise).

#### The application extension

Hooks are registered by the application, never by a plugin (a plugin's registrar refuses `register_hook`). Code that ships apart from the core reaches them through one seam: **at most one application extension**, a trusted first-party package the operator installs beside the server, found through the entry-point group `tamtree.application`. That group is not a plugin family: it has no manifest and no allow-list, and plugin discovery never reads it.

```python
class ApplicationExtension(Protocol):          # tamtree_kernel.application
    name: str                                  # routes mount under /api/x/{name}
    edition: str                               # reported by GET /api/edition
    ext_version: str                           # caret range of EXT_VERSION it supports
    def features(self) -> list[str]: ...
    def routers(self) -> list[APIRouter]: ...
    def authorization(self) -> ExtensionAuthorization: ...  # permissions, route rows, path params
    async def on_api_boot(self, registry, engine, settings) -> None: ...
    async def on_worker_boot(self, registry, engine, settings) -> None: ...
    def workflows(self, namespace) -> list[type]: ...
    def activities(self, namespace) -> list[Callable]: ...
    async def ensure_schedules(self, client) -> None: ...
    def migrations(self) -> ExtensionMigrations | None: ...
    async def nudge(self, kind, workspace_id) -> None: ...
```

- **Loading.** None installed changes nothing. Two installed, or one whose `ext_version` excludes the server's `EXT_VERSION`, refuses to boot and names both. `TAMTREE_APPLICATION_EXTENSION=off` boots without it.
- **API.** `on_api_boot` runs after the server registers its own hooks, so a hook the extension registers wins. Its routers mount under `/api/x/{name}` behind the same gate as every studio route.
- **Authorization.** `authorization()` returns the extension's `ExtensionAuthorization`: the permissions it adds (each with a kind, an area, a description and an optional `min_role`), one rule per route it mounts (path relative to `/api/x/{name}`, a permission or `*member`, `wide`, `partial`), and the classification of each path parameter (a core resource type or `None`). `create_app` installs them before the catalogue closes (`freeze()`), so a plugin can never add to them. A route with no rule is refused, as an unlisted core route is. The extension's `AuthorizationPolicy`, registered in `on_api_boot`, only returns grants; the core evaluates them (§7 **Access control**). A member may be stored with the role `none` (no permissions of its own) on add, invite or update only while such a policy is registered; the studio keeps a session that holds no `read:workspace` anywhere out of the Studio shell, sending it to the extension's landing shell or a no-access page. Its schedules are ensured beside the core's.
- **Worker.** `on_worker_boot` runs before polling starts; its workflows and activities ride on `RuntimeContext.extra_workflows` / `extra_activities`, so the engine imports nothing from the server.
- **Migrations.** An extension that owns tables returns `ExtensionMigrations(script_location, version_table, requires_core)`: an Alembic environment of its own with a version table of its own, never revisions on the core chain, which stays single-headed. `tamtree db upgrade` runs the core's migrations and then the extension's, and refuses the second step unless the database's core revision is `requires_core` or a descendant of it. `--core-only` skips the extension's. Its `env.py` is one call, `ext.db.run_extension_migrations()`, which records revisions in the extension's table and lets the API and engine roles read it. Both processes compare that table to the extension's head at boot and only warn on a difference: the core preflight alone decides whether a worker starts.
- **Editor.** Screens are composed when the bundle is built. `main.tsx` imports the empty `src/ext/installed` first; a build with `TAMTREE_EDITOR_EXTENSION=<file>` loads that file in its place and adds its folder to the stylesheet's Tailwind sources. The file calls `registerEditorExtension` with any of: routes inside the Studio shell, sidebar items, settings sections (a page under `/settings/{path}` and its hub card), shells (signed-in route trees beside the Studio shell, under the extension's own layout) and a landing function that decides where `/` goes. With nothing registered each reader returns an empty list. The Observability settings page is registered this way by the editor itself, so the registry runs in every build.
- **What it may import.** `tamtree_kernel`, `tamtree_plugin_sdk` and the facade `tamtree_server.ext` (in the editor, `src/ext`). The facade is versioned as `EXT_VERSION`, separately from `CONTRACTS_VERSION`: adding a name is a minor change, changing or removing one is major.
- **`GET /api/edition`** answers `{edition, features, ext_version}` to any signed-in member: `community` and an empty list with no extension.
- **The core never names an extension.** `make edition-check` fails on any reference in the published tree; `make community-check` builds and tests the committed tree with the extension's folder removed.

### 17.8 Plugin system: protocols, entry points, manifest, registry

#### Two authoring tiers

An extension is always an **`ExtensionManifest` plus an implementation**. The tiers differ only in what "implementation" means:

- **Declarative tier** — the implementation is a **spec interpreted by a generic core runtime**. It ships as YAML inside a template package (§17.9), so it installs at runtime through the existing template-import pipeline: no pip, no wheel, no boot restart. Because nothing tenant-authored executes, **this is the one extension path that works on a hosted, multi-tenant install**, and it inherits the trust machinery templates already have — secret scan, draft install, promotion gate.
- **Code tier** — the implementation is a **Python class behind an SDK Protocol**, discovered via entry points at boot and run in-process. SEC-G1 applies unchanged: self-host / R7-verified-image only. The rest of this section specifies this tier.

Both tiers share the same manifest, the same inventory endpoint, the same config form and the same resolution point. Consequently **a family can gain the declarative tier later without disturbing its code tier** — what the platform consumes is the manifest, not the implementation shape.

**Family capability matrix** (normative — the machine-readable half is `SUPPORTED_TIERS` in `tamtree_kernel.tiers`; rows marked *planned* name the group a later task adds):

| Family | Declarative (YAML) | Code (plugin) | Why |
|---|---|---|---|
| Model / embedding profile | ✅ **primary** — `ModelProfile` over LiteLLM | ✅ `tamtree.embedding_providers` | config covers every remote API; code is needed only for **in-process** execution LiteLLM cannot express (bundled ONNX, local runtimes) |
| Reranker | ✅ `ModelProfile` with `modality: rerank` | ✅ `tamtree.rerankers` | same split as above |
| Knowledge source | ✅ `KnowledgeSource` resource kind | ✅ `tamtree.knowledge_sources` | REST/HTTP shapes are pure config; SDK-shaped vendors (S3 pagination, OAuth refresh, native-format export) need code |
| Node / connector | ✅ `Node` resource kind — a workspace-scoped row that appears on the palette and executes through the §17.3 runtime (D-H5); `kind: "action"` only, one `main` port each way | ✅ `tamtree.nodes` | already this document's stated intent: "declarative manifest or programmatic class" (§14.1) |
| Trigger node | ✅ **polling only** — a `Node` resource's `trigger` block (H8): required `dedupe_key`, optional `newest_seen` watermark. No REST hooks, no opaque cursors, no backfill | ✅ code via `tamtree.nodes`, `kind: "trigger"` | `HttpOperationSpec` carries no state, so the spec adds exactly the state a poll needs — a key and a watermark — over the existing polling machinery. Receiving a vendor *callback* needs an app identity, which is the app-model track's |
| Credential type | ✅ `spec.credential_types` on a template package | ✅ `tamtree.credential_types` | data only, no behaviour — either carrier works |
| Credential setup guidance | ✅ static `blocks` on a type's `setup` steps (either carrier above) | ✅ `tamtree.credential_setup` | a type's steps are data; only guidance that must be **computed** (a quick-create link, a command naming this connection's role) needs a provider, which sees non-secret fields only and returns the closed block vocabulary (ADR 0008) |
| **Vector store** | ❌ **code-only** | ✅ `tamtree.vector_stores` | wire protocols, client libraries, index lifecycle and hybrid-fusion semantics are not expressible in config |
| Guardrail · eval judge · memory store · skill source | ❌ code-only (v1) | ✅ `tamtree.guardrails` / `.eval_judges` / `.memory_stores` / `.skill_sources` | out of scope for v1; the matrix records the honest answer rather than leaving it ambiguous |
| Tool | ❌ code-only | ✅ `tamtree.tools` | tools execute; the Cloud answer is MCP (rung 4′) or `ToolRuntime` (R3), not a spec |
| Credential provider | ❌ code-only | ✅ `tamtree.credential_providers` | a storage backend is behaviour — Vault / External Secrets clients, not config |
| Telemetry exporter | ❌ code-only | ✅ `tamtree.telemetry_exporters` | the declarative form of "send spans somewhere" is not an extension at all — it is `OTEL_TRACES_EXPORTER=otlp` plus the standard `OTEL_*` variables, which core ships in-tree and every OTLP platform accepts (OB-D3). The group exists only for what OTLP cannot express: a proprietary wire format, an in-process collector |
| Function provider (§17.13) | ❌ **code-only** | ✅ `tamtree.function_providers` | the declarative form of "call my endpoint" is not an extension at all — it is an `https_function` connection on the built-in `https` provider, which reaches any HTTP endpoint. The group exists for what a spec cannot say: a cloud's auth protocol (SigV4, an STS token exchange, Entra) plus its control-plane client |
| Curated tool backend | ❌ **code-only** | ✅ `tamtree.curated_backends` | the contribution *is* an argv: a preset compiles validated params into a fixed argument list, and a spec that built one would be a string-building DSL for subprocess arguments — precisely what the family exists to make impossible (D11) |
| Chat model provider | ✅ **only** — `ModelProfile` over LiteLLM | ⛔ `tamtree.model_providers` stays **RESERVED** (D9) | LiteLLM fully serves chat; no in-process case exists, so the group stays reserved |

Three rules this matrix carries:

- **No family may be left unstated.** A family added later declares its tiers, and each ❌ carries a one-line reason. A test over `SUPPORTED_TIERS` makes this mechanical: a new entry-point group with no row fails the suite. Ambiguity here is what produces vendor integrations landing in core.
- **Declarative-first where both exist.** Docs, scaffolds and UI copy lead with the declarative tier; code is presented as the escape hatch, not the default.
- **Cross-tier parity is stated, never assumed.** Any capability added to one tier states, in the same change, whether the other tier gets it or why not. Silent divergence is how two tiers become a fork instead of a ladder.

#### `ExtensionManifest` — what an extension tells the platform about itself

The half of an extension the *platform* consumes. The inventory endpoint, the config form and the resolution point all read the manifest, never the implementation shape — which is what lets a family gain the declarative tier later without disturbing its code tier, and what finally gives a vendor's connection fields somewhere to live instead of a hardcoded frontend form per vendor.

```python
class ExtensionManifest(BaseModel):
    name: str                                 # must match the name it registers/resolves under
    display_name: str
    description: str = ""
    icon: str | None = None                   # package-relative SVG path; see §17.2
    version: int = 1                          # author-declared; unbumped change is refused (D-H1)
    tier: ExtensionTier = "code"
    group_label: str | None = None            # "Built-in" | "Bring your own" — UI sectioning
    badges: list[str] = []                    # "local hybrid", "remote hybrid", "no keyword search"
    params: list[ParamField] = []
    credentials: list[CredentialRequirement] = []
    supports_probe: bool = False              # exposes POST /api/extensions/{family}/{name}/probe
    docs_url: str | None = None
```

**Versions are author-declared, and an unbumped change is refused** (D-H1). A declarative extension is a *file* — git-sync'd, packaged into a template — so a server-side counter would diverge from the thing its author owns; the author declares `version`, and the server **refuses (422) any write whose spec content changed while `version` did not increase**. The rule is identical over the API, over git sync and over template re-import, because an extension's consumers cannot tell which door a change came through. Equal content at a bumped version is allowed (a republish is legitimate); a decreased version is always refused. Content comparison is over the validated model, not the JSON text, so reordering keys or spelling out a default is not a change — the rule has to stay quiet on formatting or authors learn to bump reflexively and the signal dies.

Consumers **record** the version they resolved rather than pinning to it: `resolve_knowledge_source()` returns the version beside the handle, and an ingest run stamps it on the document (`kb_documents.source_version`). Recording is what makes a surprising document traceable to the spec revision that produced it. Full per-use *pinning* (n8n's `typeVersion`, where a flow freezes the version it was built against) is deliberately deferred to the marketplace track — but the data pinning needs exists from this point on, which is the only reason the deferral is safe.

It **deliberately reuses `ParamField` / `ParamOption` / `CredentialRequirement`** from the node manifest (§17.2) rather than defining a parallel field vocabulary. Consequence: the studio's existing param renderers work with zero new field types, and `display_options.show` conditional visibility plus `load_options_method` dynamic dropdowns come free for extensions. The cost is coupling the two manifest modules inside the SDK, which is the same package and no new dependency edge.

**How an implementation declares one:** a `manifest` class attribute holding an `ExtensionManifest`. It is *not* declared as a member of the family Protocol, and that is deliberate rather than an oversight — `runtime_checkable` puts every annotated Protocol member into `__protocol_attrs__`, so declaring it there would make the boot-time `isinstance` check refuse every implementation written before the manifest existed. The registry reads it reflectively instead (`extension_manifest_of()`), narrowing on type so a node's `NodeManifest`, which already occupies the same attribute name, is never mistaken for one.

Declaring no manifest stays legal and means "not yet declared": the inventory synthesizes a minimal manifest from the registered name so the extension still appears, flagged so an author can tell it apart from a declared one. What the registry *does* refuse at boot is a manifest that disagrees with reality — a `name` that differs from the registered name (the extension would be unresolvable from its own listing), or a `tier` the family's row in the capability matrix does not include (it would advertise an authoring path that cannot work). That second check is what keeps the matrix operational rather than decorative.

#### `HostServices` — reaching host resources from outside `packages/server`

The reason no vendor adapter or credential-bearing source could live outside the server. `pgvector_adapter.configure(engine=…)` sets a **module global** inside `tamtree_server`, read by `register(registry)`; `qdrant_adapter` does the same with its URL and API key. The pattern works only because boot can import those modules directly — an out-of-tree distribution has no such hook, and so no way to obtain the DB engine, credential decryption, egress-policed HTTP, the object store or the usage ledger.

```python
class HostServices(Protocol):
    async def credential(self, workspace_id: str, credential_id: str) -> dict[str, str]: ...
    def http(self) -> SafeHttpClient: ...           # the egress-policed client
    def object_store(self) -> ObjectStoreHandle: ...
    async def ledger(self, entry: UsageEntry) -> None: ...
    def setting(self, key: str) -> str | None: ...  # allowlisted keys only
    def db(self) -> Any: ...                        # AsyncEngine — requires `database`
```

It arrives as a **keyword argument on `PluginRegistry`** and is read as `registry.host`, *not* as a second parameter on `register()`. `register(registry)` is the published entry-point contract that four first-party modules and every third-party plugin written to date implement; widening it would break all of them. New plugins read `registry.host`; old ones never look.

**`registry.host` is `None` on the ephemeral registries** — `seed`, `template`, local `run`, `engine.local` — so every consumer must tolerate absence. That is the posture `qdrant_adapter.register` already takes when its URL is unset: return without registering rather than fail the boot.

`credential()` takes `workspace_id` explicitly and the provider enforces it, so a plugin cannot resolve a credential outside the workspace it was handed. `setting()` is **allowlisted rather than open**, because `Settings` also holds the root key, the JWT secret and every database URL — an open settings reader would be a secret reader. `ledger()` is best-effort by contract: losing a cost row must never be the reason a step fails.

**The `database` permission.** Capability declarations become `network | secrets | filesystem | database`. Handing a plugin an `AsyncEngine` is the one host service that can defeat FORCE RLS, since a superuser connection ignores it — so `db()` is refused unless the calling plugin's manifest declares `database`. Enforcement is at the call boundary, not only at boot, because a boot-time check cannot see a call made later; the caller is attributed by mapping its module to the root import package that discovery recorded against each manifest. An unattributable caller is refused, and core server code gets no exemption.

Stated as honestly as SEC-G1 does: this is an install-time declaration and an accurate inventory for review, **not a runtime jail** — an in-process plugin determined to reach an engine could import its way to one. What the permission buys is that the boot inventory and the marketplace listing tell the truth about which plugins asked for it. `database` plugins are a **self-host / R7-verified-image** mechanism and never reach an untrusted Cloud tenant.

**`db()`'s strategic cost, which the permission does not capture.** Every other service on `HostServices` is *remotable*: `credential()`, `http()`, `object_store()` and `ledger()` are, nearly verbatim, the host-callback table an out-of-process `NodeRuntime` needs (`docs/notes/hot-loadable-extensions.md` §6.2) — each crosses a process boundary unchanged. A live `AsyncEngine` does not. So **using `db()` opts a plugin out of every future isolation posture, permanently**: it cannot run in an R3 pod, cannot be executed remotely, and cannot ever reach Cloud — not by policy but because there would be nothing to hand it. It exists for adapters that own their own tables (the pgvector case) and should be presented as that in docs and scaffolds, never as a general convenience. A plugin wanting it for a lookup should take the lookup through `credential()`, `http()` or a param instead.

**Extension-family protocols.** Every swappable capability is a Protocol in `packages/kernel` — same style as `VectorStoreAdapter` (§17.5) and `ToolRuntime` (§17.6):

```python
class DetectorVerdict(BaseModel):
    action: Literal["allow", "redact", "block", "regenerate", "escalate_to_human"]
    detail: str | None = None
    redacted_text: str | None = None       # when action == "redact"
    confidence: float = 1.0

class GuardrailDetector(Protocol):
    name: ClassVar[str]                     # "pii", "injection", "policy_compliance", ...
    passes: ClassVar[frozenset[Literal["in", "out"]]]
    async def check(self, text: str, ctx: "GuardrailContext") -> DetectorVerdict: ...

class JudgeScore(BaseModel):
    score: float                            # 1–5
    rationale: str

class EvalJudge(Protocol):
    name: ClassVar[str]
    async def score(self, rubric: str, input: str, output: str,
                    context: dict[str, Any]) -> JudgeScore: ...

class MemoryRecord(BaseModel):
    id: str; scope: Literal["user", "entity", "agent"]; scope_key: str
    text: str; embedding: list[float] | None = None; metadata: dict[str, Any] = {}

class MemoryStore(Protocol):
    async def write(self, workspace_id: str, record: MemoryRecord) -> None: ...
    async def recall(self, workspace_id: str, scope: str, scope_key: str,
                     query_embedding: list[float], k: int) -> list[MemoryRecord]: ...
    async def erase(self, workspace_id: str, *, scope_key: str | None = None) -> None: ...  # GDPR path

class SourceDocument(BaseModel):
    uri: str; mime_type: str; content_ref: str           # object-store key
    metadata: dict[str, Any] = {}

class IngestContext(Protocol):           # v2 (D-G8) — what a source may rely on
    workspace_id: str
    kb_id: str
    async def put_object(self, data: bytes, mime_type: str) -> str: ...   # content_ref
    async def credential(self, credential_id: str) -> dict[str, str]: ...  # no workspace_id (BC-D)
    def http(self) -> SafeHttpClient: ...          # egress-policed; a vendor SDK bypasses it
    async def report_stage(self, stage: str) -> None: ...  # best-effort; never fails an ingest
    async def emit_child(self, doc: SourceDocument) -> str: ...  # discovery; idempotent on uri

class KnowledgeSource(Protocol):
    kind: ClassVar[str]                     # "upload" | "url" | plugin-defined
    async def fetch(self, config: dict[str, Any],
                    ctx: "IngestContext") -> AsyncIterator[SourceDocument]: ...

class SkillDocument(BaseModel):
    name: str; content_md: str; source_ref: str | None = None
    source_commit: str | None = None        # upstream commit at fetch time (git sources); additive

class SkillSource(Protocol):
    kind: ClassVar[str]                     # "inline" | "git" | plugin-defined
    async def fetch(self, config: dict[str, Any]) -> list[SkillDocument]: ...
    # All fetched skills enter scan_status=pending quarantine (WS3) — the source cannot bypass it.
    # GitSkillSource enforces SEC-C1 (https-only remotes); TAMTREE_DEV_SKILL_SOURCE_ALLOW_LOCAL_URLS
    # relaxes this for local-path remotes when no explicit allow_local_urls argument is passed —
    # dev/test only, refused under TAMTREE_ENV=prod (same discipline as TAMTREE_DEV_PLUGINS_DIR, §18.1).
    # config["credential"] is SERVER-INJECTED and never client-supplied: the API resolves the
    # import's bound credential_id and strips any caller-sent key first. The Protocol is unchanged —
    # fetch still takes a plain dict, so a source cannot resolve a credential itself and never sees
    # an id, only the resolved {username, password} for the fetch it is performing.

class EmbeddingProvider(Protocol):       # tamtree.embedding_providers (D-G7)
    name: ClassVar[str]
    dim: ClassVar[int]                   # per-width pgvector index; not discoverable at call time
    async def embed(self, texts: Sequence[str]) -> list[list[float]]: ...

class Reranker(Protocol):                # tamtree.rerankers (D-G7)
    name: ClassVar[str]
    async def rerank(self, workspace_id: str, query: str, candidates: list[ScoredChunk],
                     *, top_n: int, profile: dict | None) -> list[ScoredChunk]: ...
    # Subset of `candidates`, capped at top_n, scores non-increasing. May drop; never invents.

class CredentialProvider(Protocol):
    async def get(self, workspace_id: str, credential_id: str) -> dict[str, str]: ...
    async def put(self, workspace_id: str, credential_id: str, data: dict[str, str]) -> None: ...
    async def delete(self, workspace_id: str, credential_id: str) -> None: ...
    # v1 default: EnvelopeEncryptionProvider (§7). Vault / External Secrets register via entry point.

class IdempotencyStore(Protocol):
    async def get(self, key: str) -> dict | None: ...
    async def put(self, key: str, result: dict, ttl_s: int) -> None: ...
    # v1 default: Postgres (idempotency_keys table, §10.2 — RLS'd; TD2/A2).
    # Redis is permitted only as a read-through cache in front of it.
```

**Standardized entry-point groups** (the complete set — no ad-hoc groups):

```
tamtree.nodes                  Node implementations (§17.2–17.3)
tamtree.tools                  Tool implementations (incl. MCP-external adapters)
tamtree.guardrails             GuardrailDetector implementations
tamtree.eval_judges            EvalJudge implementations
tamtree.memory_stores          MemoryStore implementations
tamtree.skill_sources          SkillSource implementations
tamtree.knowledge_sources      KnowledgeSource implementations
tamtree.vector_stores          VectorStoreAdapter implementations (§17.5)
tamtree.embedding_providers    EmbeddingProvider implementations — the IN-PROCESS case only
                               (bundled ONNX, local runtimes); every hosted embedding API is
                               a ModelProfile over LiteLLM (D-G7)
tamtree.rerankers              Reranker implementations — same split, plus a pipeline
                               position (over-fetch -> rerank -> cut to k) that the platform
                               has to invoke rather than configure
tamtree.credential_providers   CredentialProvider implementations
tamtree.curated_backends       CuratedBackend implementations — the per-tool half of a
                               curated CLI tool (binary, presets, limits). The RUNTIME is
                               deliberately not extensible through it: isolation, the SEC-D3
                               hosted gate, materialization and the SEC-D1 sandbox stay
                               server-side in CuratedCliToolRuntime, and a backend
                               contributes only the fixed argv it wants run (D11)
tamtree.telemetry_exporters    TelemetryExporter implementations — span exporters selected by
                               OTEL_TRACES_EXPORTER. Core's `console` and `otlp` are in-tree,
                               NOT entry points: generic OTLP already reaches Langfuse,
                               Grafana Tempo, Jaeger, Datadog and Phoenix, so vendor setups
                               are documentation and this group stays the exotic-case seam
                               (OB-D3)
tamtree.credential_types       CredentialTypeSpec values — DATA, not an implementation:
                               no Protocol, no _FAMILY_PROTOCOLS entry; read through
                               registry.credential_types(). A duplicate type name is
                               refused at boot naming both contributors (see below).
tamtree.credential_setup       CredentialSetupProvider implementations (ADR 0008): the
                               computed guidance of a credential type's setup steps.
                               Handed non-secret fields only; returns SetupBlocks. A
                               clash with a built-in, or a step naming a provider that
                               cannot serve it, is refused at boot.
tamtree.model_providers        RESERVED — not implemented in v1 (D9: LiteLLM is the only
                               provider layer; the group exists so the manifest format
                               never changes if that decision is revisited)
tamtree.application            the application extension (§17.7); not a plugin family
```

**Plugin manifest** — every plugin package ships a `tamtree-plugin.toml`:

```toml
[plugin]
name = "tamtree-guardrail-presidio"
version = "0.3.1"
kinds = ["guardrail"]                       # which entry-point groups it populates

[contracts]
sdk = "^1.0"                                # semver of the SDK contracts it was built against

[capabilities]
permissions = ["network"]                   # explicit: network | secrets | filesystem | database
egress_allowlist = ["https://api.presidio.example"]
settings = ["TAMTREE_PLUGIN_TAMTREE_GUARDRAIL_PRESIDIO_ENDPOINT"]   # deployment config it reads

[entry_points]
"tamtree.guardrails" = "tamtree_guardrail_presidio:DETECTORS"
```

**Declared settings are how a third party gets deployment config (D-H2).** `host.setting()`'s allowlist was a frozenset of first-party keys inside `packages/server`, so a third-party plugin's service URL or feature toggle needed a core commit — the M1 pattern in miniature, with the de-facto workaround (reading `os.environ` directly, which in-process code can) invisible to both the inventory and the docs. A plugin now declares its keys in its own manifest; declared keys join the allowlist at discovery and resolve from the **process environment**, never from `Settings` — promoting one into `Settings` would restore the core-commit-per-plugin problem, and a test asserts none is. Three refusals at parse: a key outside `plugin_settings_prefix(name)` (`TAMTREE_PLUGIN_<SLUG>_`), which stops a plugin claiming a core key or colliding with a peer; a key whose name contains `KEY`, `SECRET`, `TOKEN`, `PASSWORD` or `DSN`, because env vars are not encrypted at rest and are never decrypt-audited, so a secret belongs in the credential system; and, at registry level, one key declared by two plugins — an error naming both, the D-G6 posture rather than a precedence, since neither declaration is more authoritative. Declared key *names* are written into the boot inventory (never values), keeping that record honest about what configures an instance. **Three homes, and the confusion between them is what this exists to prevent:** params are workspace config, credentials are secrets, declared settings are deployment config.

The core allowlist stays as it is, and is not a template for new entries: `TAMTREE_QDRANT_URL` / `TAMTREE_QDRANT_API_KEY` are first-party `Settings` fields kept for the BC1 fallback, carry no plugin prefix, and the second would fail the secret-shape rule a third party's declaration must pass. A new vendor key belongs in that vendor's manifest.

**`PluginRegistry`** (one class, `packages/kernel`): discovers all entry-point groups at startup, validates each plugin's manifest — **contract-semver mismatch ⇒ fail fast, plugin refused with a clear error** (never a runtime surprise) — enforces declared capabilities (a plugin without `network` gets no egress; undeclared `secrets` access is refused), and exposes typed lookups (`registry.guardrails()`, `registry.judges()`, `registry.memory_stores()`, …). It is the **only** code that imports plugin modules; core packages resolve everything through it via `RuntimeContext` (§6.5). Built-in implementations (`packages/guardrails`, `packages/evals`, `packages/nodes`) register through the same mechanism — first-party code gets no private path.

**One resolution point per family, two tiers behind it (D-G5).** `ServerIngestor` resolves a knowledge source through `resolve_knowledge_source()`, which checks the registry first and then the workspace's declarative rows, returning one handle either way. Nothing downstream knows which tier answered — the property that lets a family gain the declarative tier without disturbing its code tier.

**Code wins a name clash**, and the clash is always surfaced, never silent: a 422 on the resource write naming the conflicting plugin, and a boot warning for a row that predates the plugin. An operator-installed plugin is a more privileged, more deliberate act than a row of tenant data, so letting the row shadow it would be a privilege inversion. Warn rather than refuse on the boot path, because one workspace's data must not be able to stop the instance.

**One inventory and one probe for every family (G9).** `GET /api/extensions?family=<group short name>` merges both tiers into one list — `{name, family, tier, manifest, declared, capabilities, plugin, enabled}` — and `POST /api/extensions/{family}/{name}/probe` validates a candidate connection *before* it is saved. The UI branches on `tier` only to show provenance; it never branches on vendor, because **the manifest is the API**: `manifest.params` and `manifest.credentials` are `ParamField` / `CredentialRequirement` (D-G2), so one React component (`ExtensionConfigForm`) renders every extension's config using the same field renderers the node inspector uses. Adding a vendor therefore ships no frontend code. Three rules: a disabled plugin's extensions do not appear at all (the same treatment `GET /v1/node-types` gives its nodes); an implementation that declares no manifest gets a synthesized one and `declared: false`, so an author can tell "not yet declared" from "declared minimally"; and a probe on an extension that does not declare `supports_probe` is a **404, not a silent success** — enforceable because `register` refuses a manifest that declares `supports_probe` without a callable `probe`. `/api/vector-stores` remains as a superset-compatible, deprecated alias while the frontend migrates.

**Both tiers answer the probe, and for the declarative tier the probe *is* the runtime (D-H3).** G9 shipped the probe for code extensions and left declarative ones out — backwards prioritization, since a code author has a REPL, a debugger and `tamtree plugin test`, while a declarative author has a URL template, a pagination mode and a `record_path` dot-path and had no way to see a response at all. `POST /api/extensions/{family}/{name}/probe` now falls through to this workspace's declarative rows (registry first, so "code wins" still describes what you probe), and answers by **running the operation** — the same `execute_operation` an ingest uses, handed a copied spec with `max_pages=1`. No parallel validation mode: a second reading of the spec is the drift the two-tier model exists to prevent. Materialized declarative manifests therefore carry `supports_probe: true` by construction; the code tier's rule (a manifest claiming `supports_probe` must have a callable `probe`) is a registry check and is untouched. The response adds `{status, sample_records, record_count_on_page}` — null for a code-tier probe — capped at 5 records and 16 KiB with an explicit `"...truncated"` marker, because the sample is the tenant's own vendor data. Errors come back as `ok: false` with author-actionable detail rather than as faults: a `record_path` miss **names the keys actually present**, which is the difference between "error" and "you wrote `data.items`; the response has `results`", and is most of the feature's value. **Probing is not an egress bypass** (BC-H): it executes an author-supplied spec on the server at a user's request — the exact SSRF shape SEC-C1/C2 exists for — so it goes through `SafeHttpClient` under the same posture a run gets, with a test proving a private-range URL is refused. A *mandatory* probe-before-publish is deliberately not imposed here; the write path must keep working headless for git sync, template import and CI, so that gate belongs to the marketplace track.

**Dynamic options are a spec, resolved server-side; the frontend registry stays for first-party lookups (D-H4).** `ParamField.load_options_method` names a loader compiled into Tamtree's frontend bundle, so a dropdown could only ever be populated by code Tamtree ships — meaning **no third-party extension, in either tier, could have one**, and every vendor list degraded to a text field labelled "Channel ID". That is the difference between a connector and a form. `ParamField` therefore gains `load_options: LoadOptionsSpec | None` — `{operation, value_key, label_key}` — resolved by `POST /api/extensions/{family}/{name}/options/{param}` with the form's current values in the body, so an operation may reference *other* declared params and one field can depend on an earlier answer (pick a project, list its boards). Renderer precedence is **static `options` → `load_options` → `load_options_method`**, and the registry is explicitly *not* deprecated: it is the right tool for a first-party lookup against Tamtree's own API (`listKnowledgeBases`), while the spec is the tool for the vendor's. The endpoint is tier-blind, per G9 — a *code* extension's declared manifest may carry `load_options` too. Bounds, all at the point the author can see them: `max_pages <= 3` refused at parse when pagination walks at all, 500 options, records missing either key skipped **and counted** in the response. A failed fetch is a 422 rather than an empty list, because an empty dropdown reads as "the vendor has none" and sends someone whose credential just expired looking in the wrong place. Authz is **editor**, matching the save it feeds (`POST /api/knowledge-bases/{kb_id}/documents`) rather than the probe's admin: the probe returns vendor data, this returns the value/label pairs of a list the editor is about to choose from. Egress applies (BC-H).

**`IngestContext` v2 is what makes real knowledge sources buildable (D-G8).** v1 handed a source `{workspace_id, kb_id, put_object}` and nothing else, which is why every credential-bearing or discovery-shaped source had to be written *inside* `packages/server`, reaching past the contract to the server's own tables: an S3 source needs a credential, a Drive source needs a credential and OAuth refresh, a crawl needs to create child documents, a long fetch needs to say where it has got to. The four additions above close that, with two properties worth stating. `credential()` takes **no `workspace_id`** — the context is already scoped, and accepting one would invite a source to pass someone else's; `HostServices.credential` enforces the scope regardless (BC-D). `emit_child()` owns keying, dedupe, status rows and pruning on the platform's side, idempotent on `(parent, uri)`, so the discovery pattern is a contract rather than something each source reimplements. Additive for the *source* side (BC-A) — `upload` and `url` call none of it and produce byte-identical output — but a context providing only `put_object` is no longer an `IngestContext`, which is the honest reading: the contract is what a source may rely on.

**Why embedding and rerank get a code tier and chat does not (D-G7).** D9 reserved `tamtree.model_providers` so *"the manifest format never changes if that decision is revisited"*; this is **not** that revision. The distinction is one specific, statable thing: **in-process execution.** A chat model is always an HTTP endpoint, so LiteLLM plus a `ModelProfile` covers every provider and there is no chat case configuration cannot express — CrewAI, which ships native SDKs for six providers, still exposes no custom-LLM extension point at all. An *embedder* is sometimes not an endpoint: a bundled ONNX model or a local runtime executes inside the worker process, and there is nothing for a gateway to call. A reranker inherits that argument and adds one more — its position in the retrieval pipeline (over-fetch → rerank → cut to `k`) is platform behaviour, which needs something to invoke. `embed_texts` consults `registry.embedding_providers()` before the router path, so a profile naming a registered provider runs in-process and everything else is unchanged.

**Credential types are data, and both carriers are allowed.** `CredentialTypeSpec` describes fields and an auth kind — no behaviour — so it travels either as an entry-point contribution from a code package or as `spec.credential_types` on a template package. Deliberately *not* an eighth `ResourceKind`: a credential type is install-time vocabulary, not something a user CRUDs, and a kind would imply a resource surface we do not want. The merge is built-in → registry → declarative, and it is the *whole* vocabulary — listing, create validation and test-connection all resolve against it, so a contributed type is never listable-but-unusable.

**A duplicate type name is refused at boot**, naming both contributors, rather than last-write-wins. Note the deliberate asymmetry with knowledge sources, where **code wins** a name clash: a source has a privilege ordering to appeal to — an operator-installed plugin is the more deliberate act than tenant data — and a credential type does not, because both carriers are equally authoritative. A silently shadowed credential type would mean a user's secret landing in a differently-shaped record than the form they filled in, so ambiguity has to be an error.

**A credential type's setup is steps, and the steps are data too** (ADR 0008). Some credentials are a handshake, not a form: an AWS role is saved so Tamtree can generate its External ID, created in the customer's account trusting that id, then connected by pasting its ARN back; OAuth is saved, then signed in. `CredentialTypeSpec.setup` declares that as ordered `CredentialSetupStep`s — a `create` stage rendered before the credential exists and a `setup` stage after the save, each step collecting some of the fields, showing guidance from a closed block vocabulary, and carrying at most one action (`authorize`, `test`). A type that declares none gets derived steps (`effective_setup()`): one create step with every field, plus a sign-in step for `auth_kind: oauth2`. So **one renderer serves every type** and no surface branches on a type name. Guidance that must be computed comes from a `tamtree.credential_setup` provider, which sees only the credential's non-secret fields and returns blocks, never markup. The page sends a step's `choice` with each request for guidance, and a provider step that declares no choice is sent the choice of the nearest earlier step naming the same provider. That is how an AWS role's `connect` step names the stack its `create-role` purpose made. A choice that names a `field` (`SetupChoice.field`) is **stored in that credential field**, in the same encrypted blob as every other field and through the same merge write: picking saves at once, a link's preset is saved with the next save, and a step left on its default stores nothing. The field is the spec's own, never secret, generated or required, and no step types it. A write refuses a value the choice does not offer. With no choice sent, or one the step does not offer, a step renders with the stored one, then with its default. A choice without a `field` lasts as long as the page. An AWS role stores its purpose in `purpose`, which records what was chosen and grants nothing; the role's policy does that. The `aws_role` provider hands out **one CloudFormation template per purpose** (`tamtree-lambda-role.yaml`, `tamtree-bedrock-role.yaml`, `tamtree-storage-role.yaml`, `tamtree-all-role.yaml`), each holding that purpose's permissions only, and its download, its CLI command and its quick-create link all name the same one. All four share a trust policy and a logical resource ID, so a stack made from an earlier template updates in place. Each purpose has its own stack and role name: `tamtree-functions-…`, `tamtree-bedrock-…`, `tamtree-storage-…`, and `tamtree-functions-all-…` for all, which stays under the Lambda role's prefix so an operator's `sts:AssumeRole` policy needs no new pattern. The all-purpose template's S3 permissions are conditional on `BucketNames`, so its command names buckets only when the connection lists them. The former combined purpose, `both` (`tamtree-functions-bedrock-…`), is no longer offered; a connection that stored it renders the default. Deploying another purpose creates a second role and leaves the first as it was. `TAMTREE_AWS_TEMPLATE_URL` is the Lambda template's URL, and the other two are read from the same folder. Required fields are required **to finish setup**, not to save: create validation asks only for create-stage fields, a setup step writes through a merge (`PATCH /api/credentials/{id}/data`) rather than `PUT`'s whole-blob replace, and `CredentialOut.setup_pending` names the first step not yet done.

**Plugin trust model (SEC-G1 — stated honestly):** in-process Python plugins cannot be sandboxed; the capability manifest is a *declaration*, enforceable only at install/boot time, never a runtime jail. The real controls: plugins load **only** from packages installed in the image/venv at boot (no runtime install/upload API in v1); optional `TAMTREE_PLUGINS_ALLOWED` (comma-separated names, §18.1) — when set, the registry refuses anything not listed; the boot-time plugin inventory (name, version, manifest hash) is written to `audit_log`.

**The declared plugin set (O2, D-H8).** Boot-only loading makes an install an operator ceremony — edit a file, rebuild, redeploy, hope every process came back with it — so the *desired* state becomes data: `plugin_set_revisions` is an append-only table of pinned requirement lines written over `POST /api/admin/plugin-set` (owner-only, and refused outright on the hosted multi-tenant profile). **Writing a revision cannot cause code execution**, which is what makes the API safe to expose: code still arrives only at image/venv build, outside the running service, exactly where SEC-G1 put it. Each component adds the hash of its *installed* third-party distributions to the inventory row it already writes, so `GET /api/admin/plugin-set/rollout` can say which processes are running the declared set — **report-only, never a boot refusal**, since an old image can never match a set declared after it booted and refusing would deadlock the rollout that fixes it. Reconciliation is operator tooling (`make plugins-recycle` on Compose, a pod-template annotation + `helm upgrade` on K8s), deliberately not a controller. Self-host and Tamtree's own R7 rollouts only; the Cloud tenant lane stays the declarative tier.
**First-party plugins in the app image (2026-10-18).** The `plugins/*` members are not published to an index, so the declared plugin set cannot carry them: a pinned line for one has nothing to install from. The image therefore takes them from the workspace — it installs exactly the `tamtree-server` extras the root `pyproject.toml` requests (today `[social]`, so `tamtree-social-publish` ships), and the Dockerfile copies those plugins' sources for the second `uv sync`. Every other member stays reachable only through the `dev` group, which `--no-dev` skips, so the stock image still boots without them; `pip install tamtree-server` is unchanged. The allowlist applies to them exactly as to third-party plugins. The Dockerfile copies the `pyproject.toml` of **every** `plugins/*` member, installed or not, because `uv sync --frozen` resolves the whole workspace.

*Accept:* unexpected plugin with the allowlist set → refused at boot with a clear error; plugin inventory appears in `audit_log` after boot; an unpinned or off-allowlist requirement line is a 422; the rollout view reports each component converged or not.

### 17.9 Template manifest (`template.yaml`)

The content-level counterpart of §17.8 (full behavior in §9 WS7):

```yaml
apiVersion: tamtree.dev/v1
kind: Template
metadata:
  name: healthcare-call-center-assistant
  version: 1.2.0
  description: Triage + escalation assistant with policy guardrails
spec:
  requires:
    credentials:                        # bound to the importer's credentials at install
      - {type: slack_api, slot: notifications}
    models:                             # bound to the importer's model profiles at install
      - {capability: chat+tools, slot: primary}
    plugins:                            # validated against the running registry (§17.8)
      - {name: tamtree-nodes-slack, contracts: {sdk: "^1.0"}}
  resources:                            # Git-sync YAML files (WS7 format)
    - flows/triage.yaml
    - agents/receptionist.yaml
    - skills/escalation-policy.yaml
    - widgets/site-chat.yaml
```

Normative rules: **no secret material anywhere in a package** (scanned at export and import); resources install as **drafts only**; imported skills are quarantined until scanned; triggers arrive disabled; workspace mandatory policies auto-attach (WS3).

### 17.10 Definition & resource schemas (A21 — the formats everything else stands on)

Two formats sit under everything the editor produces; both are defined here, and **the second is the serialization of the first — never a parallel format**. Both are semver'd via `apiVersion` and governed by the same append-only/deprecation policy as the SDK contracts (§20.3): published templates depend on these formats exactly the way plugins depend on the SDK. These schemas **gate P2** — no editor work starts before they exist in `packages/kernel`.

**1. `FlowDefinition`** — the canonical Pydantic model the editor writes (`flows.draft_definition`), publish snapshots (`flow_versions.definition`), `load_execution_plan` parses, and golden files assert against:

```python
class NodeSettings(BaseModel):
    retry_on_fail: bool = False
    max_retries: int = 3                    # hard cap 5 (§6.6)
    on_error: Literal["stop", "continue", "error_output"] = "stop"
    timeout_s: int | None = None            # None -> activity default (§6.5)

class NodeInstance(BaseModel):
    id: str                                 # unique within the flow; stable across edits
    type: str                               # NodeManifest.name, e.g. "tamtree-nodes.slack"
    type_version: int = 1                   # NodeManifest.version authored against
    params: dict[str, Any] = {}             # raw {{ }} expressions preserved as strings (§6.7)
    position: tuple[float, float]           # canvas x, y
    settings: NodeSettings = NodeSettings()
    credentials: dict[str, str] = {}        # credential type -> credential_id (DB) / secretRef name (YAML)

class Connection(BaseModel):
    from_node: str; from_port: str = "main"
    to_node: str;   to_port: str = "main"   # port names per NodeManifest PortSpecs (§17.2)

class FlowDefinition(BaseModel):
    api_version: Literal["tamtree.dev/v1"] = "tamtree.dev/v1"
    flow_type: Literal["pipeline", "crew"]
    nodes: list[NodeInstance]
    connections: list[Connection]
    nodes_in_order: list[str]               # explicit stored execution order (§6.3) — computed at
                                            # save-time by topological sort, NEVER derived at run time
    pinned_data: dict[str, list[Item]] = {} # editor test-run pins (draft only; stripped on publish)
```

Validation (one function, used by editor save, publish, Git-sync pull, template import, and `tamtree validate` identically): unique node ids; every connection references existing nodes and manifest-declared ports; `nodes_in_order` is a valid topological order covering every node; no cycles through `main` ports; `params` keys exist in the manifest; credential slots resolve.

**Validation speaks the §6.14 failure taxonomy (T4.1, 2026-08-03).** Every `ValidationIssue` carries a taxonomy `code` (default `workflow.invalid_definition`), the node it sits on, and — where the defect names one — the `field`. A refusal answers the §11.1 envelope unchanged plus an `issues` member: one RFC 9457 Problem Details object per defect (`type`, `title` = the code, `detail` = the message, `category`, `node_id`, `field`). **One error language is normative**: a defect caught at publish is reported under the code the run it prevents would have failed with, never a second name for the same thing — a leaderless crew is `workflow.missing_agent_root` in both places. The `instance` member is the one difference: a publish issue has no run, so there is no `ERR-` ref to resolve.

**Referential resolvability is a definition gate, not a structural rule (T4.2).** `validate_flow` is pure — it holds no workspace — so "does this agent resolve" is checked one layer up, against the same `active_version_id` condition the worker's `resolve_agent` uses. **What is gated is what the runtime treats as fatal to the whole flow**: a crew's lead `agent_id`, each of its members' (members live in the lead's `members` param, so a walk over node params alone does not see them), and a pipeline Agent step's. All refuse with `resource.agent_unresolvable` and node coordinates. References the runtime *degrades* rather than dies on — a dangling member tool or skill id, which the resolver skips — are deliberately **not** gated: blocking on a change made elsewhere in the workspace would strand every unrelated fix in the draft behind an entity the author may not own (CP-CC1's repair path), and the editor warns on them instead.

Validity is point-in-time. An entity deleted or unpublished *after* a flow published still fails the run, under the same code — which is why the run banner's `resource` copy names re-publishing as the way to re-check it.

**Type-switch eligibility (crew-canvas wave 2, 2026-07-20 — WS9 CV1):** a definition is *trivial* (safe to switch `flow_type` outright, discarding the lone starter node) iff it has no connections and either no nodes, or exactly one node that is the type's starter — the Manual Trigger placeholder for a pipeline, or an `ai_root` lead for a crew **with no `params.members`**. A crew lead's `agent_id` is a reference to a standalone registry agent (WS9) that survives the switch untouched, so a chosen lead alone does not disqualify triviality; any member does, because members are authored data the switch would discard. Everything else is *compose_only* (guided composition, see WS9 above) — this is an editor-side classification only, not a server validation rule.

**2. The YAML resource envelope** (Git sync WS7, templates §17.9, CLI §18.2, `examples/`): K8s-style, one resource per file, `spec` = the canonical model's serialization:

```yaml
apiVersion: tamtree.dev/v1
kind: Flow                     # Flow | Agent | Skill | Persona | Policy | KnowledgeBase | ModelProfile | KnowledgeSource | Node | Trigger | Widget
metadata:
  name: support-triage         # workspace-unique slug per kind
  displayName: Support triage
spec: {}                       # exactly the canonical model for that kind — field-for-field
```

Per-kind `spec` → §10.2 mapping (normative):

| kind | spec model | Lands in |
|---|---|---|
| Flow | `FlowDefinition` (above) | `flows.draft_definition` / `flow_versions.definition` |
| Agent | WS3 agent config (identity, model profile ref, instructions, skill/tool/knowledge/guardrail refs, `memory_mode`) | `agents` + `agent_*` joins |
| Skill | frontmatter (`name`, `description`) + markdown body — stored as `SKILL.md`, not YAML | `skills` / `skill_versions.content_md` (arrives `scan_status=pending`) |
| Persona | tone/style/language/examples fields (WS3) | `personas` |
| Policy | markdown body + `enforcement: advisory\|mandatory` | `policies` |
| ModelProfile | provider, model, params, `credential: {secretRef}` — **refs only, never keys** | `model_profiles` |
| Trigger | `type: api\|webhook\|schedule\|chat` + config — **imports disabled** | `triggers` |
| Widget | widget config + origin allowlist | `widgets` |
| KnowledgeSource | `KnowledgeSourceSpec` — declared `params`/`credentials` + an `HttpOperationSpec` (§17.3) + a record mapping | `declarative_extensions` |
| Node | `DeclarativeNodeSpec` — declared `params`/`credentials` + an `HttpOperationSpec` (§17.3) + an output mapping; `kind` namespaced `custom.*` | `declarative_extensions` (`family = tamtree.nodes`) |

**`KnowledgeSource` is the first kind that carries an *extension* rather than content** (§17.8, declarative tier). Its `params` / `credentials` / `display_name` block *is* an `ExtensionManifest` in YAML form, materialized on install with `tier` **forced** to `declarative` — a resource cannot claim to be a code extension whatever it says. It installs at runtime through the existing template pipeline, so it inherits the secret scan, draft install and promotion gate, and no tenant code ever executes.

Two rules meet awkwardly in this resource and both must hold. The A2 lint that bans a raw endpoint in a packaged resource applies to a resource *referencing* a dependency by slot, **not** to the dependency's own declaration — a `KnowledgeSource`'s `operation.url` is legitimately a literal endpoint, so that subtree is exempt while the rest of the resource is linted normally. The secret scan is *not* relaxed: `{credential.*}` is the correct way to author auth and passes, while a literal token pasted into `operation.headers` is caught, which is the obvious authoring mistake. Credential *binding* rides the existing `TemplateRequires.credentials` slot mechanism — no new machinery.

**`Node` is the second such kind, and the one most people mean by "add an integration"** (D-H5). It is the same spec shape and the same runtime, landing on the canvas: a row in `declarative_extensions` under `family = tamtree.nodes`, materialized into an ordinary §17.2 `NodeManifest` so the palette lists it, the existing param panel renders it with **zero** new field types, and the engine plans and dispatches it exactly as it does an installed node. `NodeManifest.tier` is the only thing that marks it out, and it is provenance for a palette badge — never a behavioural branch.

Four fences are normative, because each is something the model could express and deliberately does not. **`kind: "action"` only** — a trigger needs the cursor state and dedupe keys `HttpOperationSpec` does not carry (that is the Trigger-node row above). **One `main` port each way**, plus the standard `error` port; custom topologies are a graph-semantics change, not a connector one. **`{item.*}` resolves one dot level**, and only inside a declarative node's operation — a `KnowledgeSource` or a `load_options` dropdown referencing it is a *parse* error, since neither has an input item. And **no new trust surface**: the operation executes through the step's own `SafeHttpClient` under the workspace egress policy, with the same parse-time templating rules, so a declarative node can reach nothing a code node could not.

Precedence is D-G5's, verbatim: **code wins a name clash**, refused on write with the owning plugin named, and warned at boot for a row that predates the plugin. The `custom.` prefix on the `kind` exists for the same reason — a row that could be called `tamtree-nodes.slack` would read, in a stored flow definition, exactly like the shipped node it is not.

**3. Worked example — Flow (pipeline), the golden-file shape** (`examples/` files are exactly this):

```yaml
apiVersion: tamtree.dev/v1
kind: Flow
metadata: {name: github-issues-to-slack}
spec:
  flow_type: pipeline
  nodes:
    - {id: trigger,  type: tamtree-nodes.webhook, type_version: 1,
       params: {path: whk_gh}, position: [0, 0]}
    - {id: filter,   type: tamtree-nodes.if, type_version: 1,
       params: {condition: "{{ $json['action'] == 'opened' }}"}, position: [220, 0]}
    - {id: notify,   type: tamtree-nodes.slack, type_version: 1,
       params: {channel: "#alerts", text: "New issue: {{ $json['issue']['title'] }}"},
       position: [440, 0], credentials: {slack_api: notifications},
       settings: {retry_on_fail: true, max_retries: 3}}
  connections:
    - {from_node: trigger, to_node: filter}
    - {from_node: filter, from_port: "true", to_node: notify}
  nodes_in_order: [trigger, filter, notify]
```

A crew Flow differs only in `flow_type: crew` and its node list (an `ai_root` Agent node referencing a standalone Agent by name, plus `ai_sub` attachments per WS5's cluster pattern). `ai_root` is the *dispatch* kind, not "crew lead": a pipeline may also carry an `ai_root` node — `tamtree.agent_step` runs a referenced Agent for a single call, inside the same §6.5 step envelope as any other node — while the crew lead `tamtree.agent` runs only through `CrewWorkflow`'s harness and is refused at plan time anywhere else. A crew's **members live in `params.members`**, not as separate nodes. **Every agent in a crew is a workspace agent** (lead-agent-authoring, 2026-11-02, reversing CW3's inline members): the lead's `agent_id` and every member's `agent_id` name an agent, and the crew's changes to it stay in the flow (the lead's `overrides` record, a member's own keys).

**Member keys (`params.members[]`, CW3 + CW-MC).** A member is `{name, description, instructions, model_profile, model_tier, tool_ids, skills, persona_id, policy_ids, agent_id}` — all optional but `name` and `agent_id`; every other key is an override of the agent. Four rules are normative:

- **Catalog-authoritative attachment.** Tools are stored as **`tool_ids`** and resolved to specs from the live catalog at graph build, never as embedded `ToolSpec` dicts. A tool later flagged `side_effecting` in the catalog therefore re-arms the §6.8 approval gate for every member referencing it with **no flow edit** — embedded copies would keep the stale flag, which is an approval-gate drift, not hygiene. Legacy embedded `tools` dicts still resolve for pre-CW-MC flows; a *non-empty* `tool_ids` wins over them.
- **Unknown ids are skipped, never fatal.** `params.members` is hand-editable JSON, so ids are canonicalized and non-UUIDs dropped before the query: one typo must degrade that member, not fail every run of the flow. The **one exception is `agent_id`** — a member based on a missing or unpublished agent is a hard error, because the author asked for specific behavior and there is no partial behavior to fall back to. The editor lint mirrors exactly this split: warnings for dangling tool/skill/persona/policy ids, an **error that gates Publish** for a dangling `agent_id`.
- **Inheritance is by explicitly set keys.** With `agent_id`, the agent's active version (P9.1 — publishing changes behavior, drafts do not) supplies `instructions`, `model_profile`, `model_tier`, `persona`, `policies`, `skills` and `tools` for every key the member does not set. `name`/`description` always stay the member's (the lead addresses members by member name), and `allow_general_subagents`/`memory_mode` are never inherited (members are depth-1 and own no memory identity, CW10). Because presence — not truthiness — decides, **an authoring tool must not seed keys the user did not choose**: a blank seeded value is indistinguishable from a deliberate blank and silently suppresses inheritance.
- **An agent per lead and member, enforced at publish.** A crew whose lead or member names no agent is refused at publish (and so at rollback and `/v1` create-and-publish) with `workflow.crew_agent_missing`: `field="agent_id"` for the lead, `field="members[i]"` on the lead node for a member. It is a publish-time check (`tamtree_engine.check_crew_agents`, beside the step-timeout check), deliberately not part of save-time `validate_flow`, so a half-built crew can still be saved; the editor's matching lint is an error that blocks Publish. Restoring or rolling back a version from before the rule converts its agent-less members into agents first (`materialize_blank_members`), so old versions come back publishable. The harness still runs an agent-less lead or member, for runs parked on a definition pinned before the rule; that fallback is removed once none can remain.

A worked Agent example:

```yaml
apiVersion: tamtree.dev/v1
kind: Agent
metadata: {name: receptionist}
spec:
  model_profile: primary                 # slot name bound at import (§17.9) or profile name in-workspace
  instructions: |
    You triage inbound support requests and route them to the right queue.
  skills: [{name: escalation-policy, version: 2}]
  tools: [{name: knowledge.search}, {name: tamtree-nodes.slack, allow_autonomous: false}]
  memory_mode: conversation
```

**Governance:** `apiVersion` bumps follow §20.3 (append-only within a major; deprecation window across minors). The §13 round-trip suite asserts: editor-saved JSON → YAML → model → JSON is identity; every `examples/` file validates; an unknown `apiVersion` or `kind` fails import with a clear error, never a partial install.

### 17.12 Step output contracts (`tamtree_kernel.contract`)

Every step has one **resolved output contract**: the shape it emits, computed
from the best source available and tagged with where that came from. It is what
the editor reads to offer typed fields — the pill menu, form seeding, mapping
validation — instead of waiting for a run and reading one item's top-level keys.

Four provenances, strongest first (`PROVENANCE_ORDER`):

| provenance | source | who says so |
|---|---|---|
| `authored` | a node param the user filled in — a trigger's `input_schema`, and a Code node's adopted shape | the person editing this flow |
| `declared` | `PortSpec.output_schema` on the manifest | the node's author, for every instance everywhere |
| `inferred` | worked out from the step's own configuration — the Code node's `output_schema`, filled by "Use this shape" after a run | the product, reviewed by the author |
| `observed` | the last run's actual output, inferred from the data | the run |

**Structure follows that order; samples always come from observed data**, because
it is the only source that has values. `authored` leads `declared` because
someone typing a schema over a manifest's is correcting it on purpose.

Three rules, held in one module so there is one answer to each:

1. **Inference never invents a requirement.** `required` is not emitted from
   observed data — one payload carrying a field is not a promise about the next.
2. **A null is unknown, not absent.** `{"tag": null}` yields an untyped field,
   never no field.
3. **Observed never silently overrides a declaration.** Where both exist they
   are cross-checked and the differences are reported as **drift**
   (`missing` / `extra` / `type_changed`) on the step, not resolved in silence.
   `missing` fires only for a field the schema marks **required** — `required`
   is how a schema says "always", and a declared-but-optional field absent from
   one run is that field being optional. Without that rule every node with a
   conditional field badges itself on a good run, and a badge that cries wolf
   is a badge nobody reads.

Nothing here is enforced at run time: a contract is descriptive (P12.2 TR10e's
rule for `input_schema`, generalized), so drift is a badge in the editor rather
than a run that fails. The dialect is JSON Schema's object vocabulary —
`type`, `properties`, `items`, `required` — and nothing more (no `$ref`, no
`oneOf`), because everything here has to round-trip through a typed-row editor
that a non-developer uses.

`GET /api/flows/{flow_id}/steps/{node_id}/contract?port=&run_id=` serves the
resolved contract against the **draft**: the winning `json_schema`, flattened
`fields` (each with a §6.7 subscript `expression` such as
`["customer"]["name"]`), `drift`, and the `sources` that had anything to say.
Viewer-visible — the samples are step output, so it sits exactly where the
output-drawer read does. It degrades rather than fails: a step nobody has
described and nothing has run returns an empty contract.

**The stock nodes declare.** `HTTP Request`, the six response-shaped
connectors (one shared `RESPONSE_SCHEMA` beside the `response_item` that emits
it), the three S3 nodes, `Postgres — Run query` and the three asset nodes
carry `output_schema` on their main port, so a fresh flow offers `status` /
`headers` / `body`, an asset's library row, or a query's `rows` with nothing
run. Each is held to it by a test that runs the node and refuses drift
(`packages/nodes/tests/_contract.py`) — the badge authors see, pointed at us.
A node that cannot state its shape unconditionally (Code, Set, the pass-through
logic nodes, mode-switched search) declares nothing, which is the honest
answer, and falls back to observed.

`sample_source` names where the values came from: `pinned` (the author's
pinned data), `run` (the last run inside a 30-day window), or `trigger` — a
trigger's last *real* delivery (`trigger_state.last_sample`, P12.2 TR10e).
The third exists because a test run hands a trigger an empty item, so the one
step that starts every flow is the one a run tells you nothing about.

The editor consumes only this: the `{{ }}` pill menu offers the contract's
fields (nested paths included, which is why a reference pill's vocabulary
covers chained subscripts), a pill shows its field's type and warns when the
contract does not mention it, and a string path feeding a number param gets a
hint. All hints, never blocks — a descriptive contract must not be able to
refuse an author's expression.

### 17.13 Cloud functions and step suspension (in progress, not yet normative)

> **Status: specified, not built.** This section exists on `feat/cloud-functions` so the spec can be
> reviewed next to the code that will implement it. Each batch replaces the part it builds with
> normative text here and in §6.5, §6.6, §7.1, §11.2, §17.3, §17.4 and §17.8. Until then, the
> contract is the planning repository's `2026-09-28-cloud-functions` subproject: `02-spec.md`
> (node, envelope v1, `FunctionProvider`, step suspension, resume route) and `03-oidc-issuer.md`
> (identity and threat model).

What this section will specify, in brief:

- **`tamtree.cloud_function`**: one node that calls a function in the *user's own* cloud account
  (AWS Lambda and generic HTTPS first, then Google Cloud Run and Azure Functions). Calls are sync
  (capped at 300 s), callback, polling, or fire-and-forget. The provider owns the isolation
  boundary, so the node does not go through `ToolRuntime`.
- **`FunctionProvider`**, a new plugin Protocol under the entry-point group
  `tamtree.function_providers` (`CONTRACTS_VERSION` 2.1.0, additive). Its declarative-tier answer is
  the generic HTTPS provider.
- **Step suspension**, a generic engine capability. A node prepares a single-use resume token and
  suspends. The workflow waits on a durable condition, or runs a poll loop of durable timers, and
  the public route `POST /webhook/resume/{token}` signals it. Async activity completion was
  considered and rejected: node steps heartbeat every 30 s, and the Wait node is a workflow timer.
- **The Wait node** gains "until a webhook is called", on the same machinery, and
  `$execution.resume_url`.
- **A per-workspace OIDC issuer** gives keyless access to AWS, GCP and Azure. Until it ships, AWS
  uses AssumeRole with a per-connection ExternalId.
  On the hosted profile, a role in **Tamtree's own AWS account** is refused at save, at Test and
  at call (D-CF10, threat T22): such a role is the operator's, and one that trusts Tamtree's
  principal without an ExternalId condition would give any tenant its rights. The account comes
  from `TAMTREE_AWS_PRINCIPAL_ARN`, else STS; if it cannot be established, hosted fails closed. A
  self-host keeps the one-account shape.

**Built so far for step suspension (F2.1), normative:**

- **SDK** (`tamtree_plugin_sdk.suspension`, `CONTRACTS_VERSION` 2.1.0): `ExecutionContext` gains
  `prepare_resume(*, max_wait_s) -> ResumeHandle`, `suspend(CallbackWait | PollWait, *, state)`
  and `state()`. `suspend` raises `StepSuspended`, a `BaseException`, so a node's own
  `except Exception` cannot swallow it. `state` is at most 64 KiB of JSON (a handle, not a
  payload). The optional node methods are `resume(ctx, event: ResumeEvent)` and
  `poll(ctx) -> PollOutcome`. A node suspends outside any `asyncio.TaskGroup`.
- **`resume_tokens`** (migration `1790560000`): one row per wait. The token is `rt_` + 32 random
  bytes; only `sha256(token)` finds a row. Only a Wait node's token is also kept, sealed under the
  workspace DEK, for `$execution.resume_url`; no other token is stored recoverably. `workflow_id` (the signal target) is recorded at `prepared`. RLS is the tenant
  template plus a hash escape hatch (`app.resume_token_hash`, hex) for the public route.
  `tamtree_engine` inserts and may update `status`/`state`/`workflow_id`; `tamtree_app` reads and
  may update only `status`/`spent_at`/`spent_webhook_id`/`event_ref`.
- **The ceiling** is `TAMTREE_MAX_SUSPEND_S` (default 7 days). `prepare_resume` caps a longer ask.
- **The wait (F2.2).** A suspended step returns `StepResult(status="suspended")`, and the workflow
  waits: for a `resume_step(ResumeSignal)` signal (bounded `wait_condition`), or on a poll loop of
  durable timers (growth 1.5, capped at `max(60 s, max_wait/1000)`, `Retry-After` as a floor).
  `finish_node` then runs the node's `resume`, and `poll_node` its `poll`. A wait that runs out
  fails the step with `workflow.wait_timeout`, and a cancel revokes the token. The run stays
  `running`; the step emits `step_waiting` (§17.4). If a resumed half reports a failure and the node
  has retries left, the step is dispatched again as the next attempt, with a fresh token.
- **The resume route (F2.3), `POST /webhook/resume/{token}`.** It is served by the webhook role,
  not `/v1`, and the token is the credential. The steps, in order:
  1. a size cap (`TAMTREE_RESUME_MAX_BYTES`) → 413;
  2. a lookup by hash → 404;
  3. revoked, expired, or spent by another delivery → 410; spent by the *same* `webhook-id` → the
     signal is re-sent, then 200 `duplicate`;
  4. Standard Webhooks verification against the token's connection → 401, with the token left
     unspent. A signature is required when the connection sets `require_signed_callbacks`, and a
     wrong signature is always refused;
  5. store the callback, then spend the token;
  6. signal the `workflow_id` recorded at prepare. A closed run → 410 (the token expires);
     Temporal unreachable → 503;
  7. answer 202.

  It is rate-limited per client address (`TAMTREE_RESUME_IP_RATE_PER_MIN`, default 120/min),
  which bounds a flood of made-up tokens, and then per token (10/min). The address is the
  caller's only when the proxy in front is named in `TAMTREE_FORWARDED_ALLOW_IPS`. Each outcome is audited as `run.resume` with the token id,
  never the token.
- **The Wait node (F2.4)** gains `mode="webhook"` ("Until a webhook is called"), with `max_wait_s`
  (default 24 h) and `on_timeout` (`fail` | `continue`).
  - The workflow runs the housekeeping activity `prepare_wait_resume`, then waits as for any
    suspended step. The token is sealed, and it is minted once per `(run_id, step_prefix,
    node_id)`, whether the Wait or an earlier step asked for it first.
  - When called, the Wait's output is one item: the JSON body (anything that is not an object goes
    under `body`), with the kept headers under `_headers`.
  - `{{ $execution.resume_url }}` resolves to the URL of the webhook Wait reachable after the
    evaluating step. If more than one is reachable it is an error, and `resume_url_for("wait")`
    names one.
  - The worker may create a workspace's first DEK to seal the token (`tamtree_engine` INSERT on
    `workspace_keys`).
- **The Cloud Function node's long jobs (F2.5).** *Wait for* gains "A callback when it finishes"
  and "Polling until it finishes", with `max_wait_s` (default 1 h).
  - Callback mode puts `ctx.prepare_resume(...)`'s URL in the envelope's `callback`. When the
    connection has a signing secret, the token records that credential
    (`prepare_resume(signing_connection=<type>)`), so the resume route verifies the callback. That
    check is on by default and turns off only with `require_signed_callbacks: no`.
  - Polling parks the provider's 202 + status URL in the step's state.
  - `resume` reads the callback exactly like a sync reply, and `poll` asks the provider.
  - A long job is always one call. `per_item` with callback/polling, and a raw body with callback,
    are refused at save through the new manifest-level **`ParamConstraint`** (§17.2: `when` param
    values → a message; a param left unset counts as its default, and an expression never matches).
    The node checks both again when it runs.
  - The canvas shows a waiting step as "Waiting for callback · N min left".

---

## 18. Configuration Reference

### 18.1 Environment variables (all prefixed `TAMTREE_`; standard aliases accepted where noted)

**Sources, highest first.** `<VAR>_FILE` (the Compose `secrets:` half, §7) → the
process environment → a `.env` in the `tamtree` command's working directory
(`cli.run`; bare-metal dev, see `.env.example`) → the default below. A `.env`
therefore only ever fills in what nothing else set, and cannot override a
Compose `environment:`, a Helm Secret or a `*_FILE` mount. It is read by the
console script, not by `Settings`, so it never reaches the test suite.

| Variable | Default | Purpose |
|----------|---------|---------|
| `TAMTREE_DATABASE_URL` (alias `DATABASE_URL`) | compose-internal PG | App DB (asyncpg URL) |
| `TAMTREE_REDIS_URL` (alias `REDIS_URL`) | compose-internal | Streams + pub/sub, cache, rate-limit buckets — **never system-of-record** (§19.4) |
| `TAMTREE_TEMPORAL_ADDRESS` | `temporal:7233` | Temporal frontend |
| `TAMTREE_TEMPORAL_NAMESPACE_RUNS` / `_SYSTEM` | `tamtree-runs` / `tamtree-system` | Namespaces |
| `TAMTREE_OBJECT_STORE` | `file:///data/objects` | `file://` path or `s3://bucket` (+ `TAMTREE_S3_ENDPOINT/KEY/SECRET`). **`file://` is valid only single-node**: boot refuses it when `TAMTREE_MULTI_NODE=true` (A5/TD6) |
| `TAMTREE_MULTI_NODE` | `false`; `true` in the `scale` profile and Helm | Declares a multi-node deployment (drives the `file://` startup guard) |
| `TAMTREE_ROOT_KEY` | auto-generated in dev **with loud warning** | Base64 32-byte root key (wraps workspace DEKs). **Prod boot refuses auto-generated/short values** (SEC-A3) |
| `TAMTREE_ROOT_KEY_PREVIOUS` | unset | Old root key during `tamtree keys rotate-root` (SEC-B2); removed after re-wrap |
| `TAMTREE_JWT_SECRET` | auto-generated in dev | Session + visitor-token signing; ≥ 32 bytes; prod boot-refusal per SEC-A3 |
| `TAMTREE_PUBLIC_URL` | `http://localhost:3000` | Absolute URLs (OAuth callbacks, widget embeds, webhooks); the sole allowed CORS origin for `/api` (SEC-A4) |
| `TAMTREE_MAX_SUSPEND_S` | `604800` (7 days) | The longest a suspended step may wait for a callback or a poll (§17.13). Refused at save above it; `prepare_resume` caps a longer ask |
| `TAMTREE_RESUME_MAX_BYTES` | `10485760` (10 MiB) | The largest callback `POST /webhook/resume/{token}` accepts (§17.13); larger results go to the object store |
| `TAMTREE_RESUME_IP_RATE_PER_MIN` | `120` | Callbacks one client address may send to the resume route per minute, across all tokens (§17.13); `0` = off |
| `TAMTREE_FORWARDED_ALLOW_IPS` | `127.0.0.1`; `*` in the prod Compose overlay and Helm | Whose `X-Forwarded-For` the api and webhook roles believe (uvicorn `forwarded_allow_ips`). Behind a proxy it must name the proxy, or every per-address limit (login, resume) sees the proxy's address for everyone. `*` only where the proxy is the sole way in |
| `TAMTREE_SYNC_TIMEOUT_MS` | `60000` | Sync-run bound |
| `TAMTREE_EVENT_STREAM_MAXLEN` | `4096` | Lifecycle-stream cap per run (`XADD MAXLEN ~`, §6.10) |
| `TAMTREE_EGRESS_BLOCK_PRIVATE` | `true` in prod, `false` in dev/Compose | SSRF private-range blocking in `SafeHttpClient` (SEC-C1) |
| `TAMTREE_MAX_BODY_MB` / `_MAX_UPLOAD_MB` / `_MAX_JSON_DEPTH` / `_MAX_PAGE_LIMIT` | `10` / `100` / `64` / `200` | Request limits (SEC-E1) |
| `TAMTREE_WS_MAX_CONCURRENT_HEAVY` | `4` | Per-workspace heavy-activity cap per worker (§6.5, MS4) |
| `TAMTREE_PLUGINS_ALLOWED` | unset (= all installed) | Boot allowlist of plugin names (SEC-G1) |
| `TAMTREE_DEV_PLUGINS_DIR` | unset | Directory of plugins to editable-install at boot (plugin live-dev, WS8 *Local development shapes*). **Dev-only: prod boot refuses it when set** (SEC-A3 boot-refusal pattern; SEC-G1 stays intact in prod) |
| `TAMTREE_EXPR_ENV_ALLOWLIST` | empty | Env keys exposed to `$env()` |
| `TAMTREE_DEFAULT_TASK_QUEUE` | `tq-default` | Fallback queue |
| `TAMTREE_LOG_LEVEL` / `TAMTREE_ENV` | `info` / `dev` | Logging / mode (`prod` activates SEC-A3 boot refusals, SEC-H2 error hygiene, SSRF default) |

Settings are loaded once via a Pydantic `Settings` class in `packages/server`; no other module reads `os.environ` directly.

### 18.2 Services & CLI (six-service role set, D14)

**Service entry points:** `tamtree api` (REST + SSE + studio static files) · `tamtree webhook` (thin trigger ingress) · `tamtree orchestrator` (workflow workers only) · `tamtree worker:engine [--queues tq-default,tq-io]` · `tamtree worker:ai [--queues tq-crew,tq-heavy]` · `tamtree worker:batch` (tamtree-system namespace) · **`tamtree all`** — supervisor mode running all six as child processes in one container (the Compose default; restarts a crashed child with backoff; exits non-zero if one flaps).

**Operator & author commands:** `tamtree db upgrade` (Alembic) · `tamtree seed --dev` (idempotent dev fixtures: workspace + user, FakeModel + optional Ollama model profiles, `examples/` corpus — dev/test only, prod boot-refusal; WS8 *Local development shapes*/D15) · `tamtree run <flow.yaml|json>` (local CLI execution for dev) · `tamtree new flow|agent|skill [--from-template <ref>]` (scaffolds schema-valid §17.10 resource YAML / `SKILL.md` — D13/A22) · `tamtree validate <path>` (the identical validation pass as Git-sync pull: schema, ref resolution, scan status) · `tamtree template install <url|path>` / `tamtree template package <flow>` (§9 WS7; v1.1) · `tamtree plugin test [path]` (runs SDK contract tests against a plugin, §17.8/§20) · `tamtree keys rotate-root` / `tamtree keys rotate-dek --workspace <id>` (SEC-B2 rotation runbook).

### 18.3 Dependency license policy (CI-enforced)

**Allowed:** MIT, Apache-2.0, BSD-2/BSD-3, ISC, PSF, PostgreSQL, Zlib, Unlicense. **Forbidden:** GPL/LGPL/AGPL, SSPL, BUSL, fair-code/SUL, unlicensed. Consequences already baked in: DB driver = **asyncpg** (not psycopg/LGPL); anything n8n-published is banned by name. The audit runs `pip-licenses` + a JS license checker against this allowlist and fails the build on violations or unknown licenses.

**What counts as a dependency.** The allowlist governs what Tamtree *links* — packages resolved into its own environments. It does not govern separately licensed products Tamtree merely *talks to* over a network boundary, any more than it governs Postgres or Temporal. The App Runtime (D16) is the case that makes the distinction load-bearing: its agent image is proprietary (D-RT7 option C), and Tamtree ships nothing of it — the only artifact that enters this repo's dependency graph is `tamtree-runtime-proto`, which is Apache-2.0 and therefore on the allowlist above. A future audit should read a proprietary runtime as out of scope by that rule, not as an exception granted to it.

---

## 19. Executor Guide (for the implementing agent — Claude Opus)

### 19.0 Mission & definition of success (the goal)

**Goal:** implement Tamtree v1.0 exactly as specified in this document + `ROADMAP.md`, in a fresh repository (P0.1), phase by phase (P0 → P10), and **verify it by exercising the running application**, such that at the end:

1. `docker compose up` on a clean machine boots 4 containers and serves the studio in **< 5 minutes** (D3);
2. the **§19.5 end-to-end verification protocol passes in full** — every drill against the live system, not only unit tests;
3. every release-blocking suite is green: `tamtree-kernel-smoke` (§20.1), the dual-checkpoint chaos suite (§6.4.1), the security acceptance suite (every §7.1 *Accept* line), the multi-tenancy/RLS/grants matrix (§13, §10.1), and the resource round-trip (§17.10);
4. no §19.4 prohibition is violated anywhere in the tree (CI-enforced where stated).

**Scope guard:** items tagged `[v1.1]` (§14.1) are out of scope until v1.0 ships — do not build them early, but never change the frozen formats/Protocols they will land on. **Security exception to §19.3:** inside §7.1, if a control is ambiguous, stop and ask — never improvise a security decision.

### 19.1 Per-task loop

1. Read the task in `ROADMAP.md` (its **Build/Accept** lines) and the architecture sections it references.
2. Write tests alongside code (acceptance criteria are the minimum test set, not the ceiling).
3. Run the gates: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest` — plus, when JS was touched: `pnpm lint && pnpm typecheck && pnpm test && pnpm build`.
4. Tick the task's checkbox **in the same commit**; message `type(scope): Px.y summary`.
5. At every stopping point, update ROADMAP **Session notes** (what's in flight, loose ends, exact next action).

### 19.2 Definition of Done (every task)

Code + tests written · all gates green · coverage not below the package's gate (§13) · no new dependency outside the license allowlist (§18.3) · lockfiles updated when deps change · no `packages/` import of an application extension · no import-linter violation of the §20 rule set (kernel never imports extension packages directly) · secrets never logged, committed, or returned by APIs · ROADMAP checkbox ticked in the completing commit.

### 19.3 Decision defaults (when the spec is silent)

In priority order: **(1)** follow the normative contracts (§17) and conventions (§10.1, §11.1); **(2)** copy the nearest existing pattern in the codebase; **(3)** choose the simplest implementation that satisfies the acceptance criteria, and record the decision in ROADMAP Session notes under *Deviations*. Never introduce a new external service, background process, or dependency without recording the justification the same way. If a task is genuinely blocked on a product decision, stop and ask rather than inventing scope.

### 19.4 Prohibitions (absolute)

No unwrapped activity — every `@activity.defn` goes through the `run_error_boundary`, and no workflow may end without its run row terminal (§6.14, reflection-tested) · no raw exception text, traceback, or SQL on a tenant-reachable surface for a `platform`/`transient` fault (§6.14) · no telemetry/phone-home (D7) · no n8n code/packages/schemas (§3 clean-room) · no copyleft/fair-code dependencies (§18.3) · no `eval`/`exec` of user input outside the §6.7 sandbox and `ToolRuntime` · no payloads through Temporal workflow history (§6.2) · no I/O or nondeterminism in workflow code (§6.3–6.4, §6.12) · no table without `workspace_id` + RLS — the sole documented exception is the `threads.*` schema under its compensating controls (§10.3) · **Redis is never system-of-record** — anything that must survive a Redis restart lives in Postgres or Temporal (TD2; idempotency keys, quota truth, audit, run state) · no raw `httpx`/socket egress for user-supplied URLs outside `SafeHttpClient` (SEC-C1) · no direct use of `PostgresSaver` outside `TenantCheckpointer` (§10.3) · no new table without a §10.1 ownership row + write-grant set · no direct `os.environ` reads outside `Settings` · no new swappable capability without an SDK Protocol + entry-point group + contract test (§20) · no core (`packages/engine`/`packages/ai`) import of a concrete extension class — registry lookups only (§6.5, §20) · no secret material or tenant data in template packages (§17.9) · no change to a frozen v1.0 format/Protocol when a `[v1.1]` feature lands (§14.1).

### 19.5 End-to-end verification protocol (validation checks — run after every phase; full pass = v1.0 done)

Each step is a concrete check with an observable outcome. Verify by driving the running application (Compose, then the scale shape), not only the test suite:

1. **Quickstart** — clean checkout, `docker compose up`; within 5 minutes `GET http://localhost:3000/api/health` returns 200 and the studio loads in a browser.
2. **Kernel smoke, live** — with zero plugins installed: create and publish a `Set → Wait(5 s) → Set` pipeline via `/api`, run it via `/v1`, assert `succeeded`; worker logs show no held activity slot during the Wait (durable timer, §6.6).
3. **Durability drill** — start a crew chat run with FakeModel scripting; `docker kill` the ai-worker mid-turn; after restart the run completes and the ledger + FakeModel call counts show no duplicate LLM spend (§6.4.1 C1/C2).
4. **HiL drill** — a widget-originated run proposing a side-effecting tool parks `awaiting_human` (SEC-F3); approving executes the tool exactly once (`idempotency_keys` shows one row, `deduplicated` replay verified); the parked interval holds zero compute (§6.12).
5. **Resume drill** — drop the SSE connection mid-run, reconnect with `Last-Event-ID` → gap-free lifecycle replay (§6.10); post a new message to the conversation after the workflow ended → a new workflow on the same thread continues with full memory (§6.12 scenario 2).
6. **Tenant isolation** — with two workspaces: RLS matrix green; thread-store leakage tests green (§10.3); DB grants matrix green (§10.1); workspace A's session/API key can never read B's runs, conversations, chunks, or object-store prefixes.
7. **Security sweep** — every §7.1 *Accept* line for the controls shipped so far: SSRF table-driven suite, sandbox drills, session/CSRF/scope checks, redaction at all three choke points, prod boot-refusal on dev secrets.
8. **Scale shape** — `docker compose --profile scale up` (and, at P10, kind + Helm): six services in separate containers behave identically; boot **refuses** `file://` object store with `TAMTREE_MULTI_NODE=true` (A5); killing any single worker container mid-run never loses a run (§4 invariant 4).
9. **Round-trip** — export a flow to §17.10 YAML, `tamtree validate` it, re-import, publish through the gate → resource-identical (§13).
10. **Contributor loop** — clean checkout: dev-infra Compose + `make bootstrap` + `make dev` serves the studio *from source* with the seeded gallery (`tamtree seed --dev`); edit a source file → the change is live without a manual restart (api reload / worker watcher restart); `uv pip install -e examples/plugins/tamtree-guardrail-example` + restart → the plugin appears in the registry (WS8 *Local development shapes*/D15).
11. **Failure-blame drill (§6.14)** — point a worker at a DB missing its latest migration with `TAMTREE_SKIP_SCHEMA_CHECK=1` and start a crew run: exactly one WARNING carrying `code=platform.schema_drift`, no traceback at default level, **one** attempt; a concurrent healthy run still completes; the run reaches `failed` and its page shows the platform banner with no SQL anywhere in the DOM; `tamtree errors show <ref>` resolves the reference to the full chain. Remove the override → the worker refuses to boot with the remedy line.
12. **Record** the outcome of every step in ROADMAP Session notes; any red step blocks the phase exit — fix before proceeding, never defer a red drill.

---

## 20. Architectural Extensibility (normative — the anti-"Big Ball of Mud" contract)

The six classic extensibility patterns are applied here as **one coordinated system**, not as alternatives: **microkernel** is the architectural style, **ports & adapters** (the §17 Protocols) the implementation, the **registry** (§17.8) the discovery mechanism, **strategy** the shape of every swappable family, **DI** (§6.5 `RuntimeContext`) the composition, and **Open/Closed** the CI-enforced invariant. A partial seam rots; this section exists to keep the seam whole.

### 20.1 The kernel

**Kernel = `packages/engine` + `packages/kernel`** (D10, §12). It must compile, boot, and run a trivial pipeline with **zero** extension packages installed.

**`tamtree-kernel-smoke` (CI, release-blocking):** boot the API + one worker with no plugins registered, run a `Set → Wait → Set` pipeline, assert success (§13). This makes the microkernel claim falsifiable: if a change forces core growth, the smoke test — not a reviewer — breaks the build.

**The boot path may not import a plugin package.** §20.2 rule 4 permits `tamtree_server → tamtree_nodes`; §20.1 forbids paying for it at import time, because `create_app` has to succeed where that package is not installed. Three shapes are sanctioned: an import inside the function that needs it, one under `TYPE_CHECKING`, and one inside a `try/except ModuleNotFoundError` that leaves the surface unmounted (how the AI- and evals-backed routers already mount). A vocabulary the API must name at module level — a DTO pattern, a bound — belongs in `packages/kernel` instead, and the plugin re-exports it: `tamtree_kernel.kb_config` is that, holding the KB's `CHUNK_STRATEGIES` / `PREP_MODES` / crawl bounds for both sides.

The smoke builds its own venv and runs nowhere else, so a break in it survives until someone runs it — three commits added a module-level plugin import before one was caught. `packages/server/tests/test_kernel_boundary.py` is the same claim checked statically in the ordinary test run: it walks `app.py` plus the server's own entry points and fails on any import-time plugin import.

### 20.2 The Open/Closed rule

> **Adding a new plugin never edits a file in `packages/engine` or `packages/ai`.**

Enforced mechanically, not by code review. Full import-linter rule set (CI):

1. Dependency direction: `server → engine|ai|nodes|guardrails|evals → kernel → plugin-sdk | exec`; nothing imports `server`, and the two published leaves import neither each other nor anything above them.
2. Nothing in `packages/` imports or names an application extension (§8).
3. Nothing outside `packages/ai` imports `deepagents` or `langchain` (§5.1).
4. `packages/engine` and `packages/ai` import extension families **only** through the `PluginRegistry` (`packages/kernel`) and the Protocols (`packages/plugin-sdk`); never a concrete extension package — first-party or third-party.
5. `packages/plugin-sdk` (`tamtree_plugin_sdk`, the plugin contract) imports no other Tamtree package: it is what a third-party plugin installs, alone, from a public index (D17). The kernel imports it and re-exports none of it.
6. Cross-domain table writes go only through the owning package's SDK contract (§10.1 ownership map); per-service Postgres roles make violations fail at the GRANT layer at runtime, and a schema-inventory CI check fails any migration adding a table without an ownership row (MS3/A7).

**Rule 8 (D17):** `plugins/*` import only `tamtree_plugin_sdk` among Tamtree packages; a plugin reaches the platform through the contract and the `PluginRegistrar` its `register` receives, never the kernel. `examples/plugins/*` are held to the same rule by a source scan (`test_plugin_consumers.py`), and `make public-wheels-check` proves the two public wheels stand alone in a clean venv.

**Rule 9 (D17):** `packages/exec` imports no other Tamtree package, and its distribution declares no dependencies. It is the one published implementation of SEC-D1 and is installed alone by the App Runtime agent, so it stands on nothing (§17.6).

### 20.3 Contract versioning & deprecation policy

- SDK contracts are **semver-versioned**; plugins declare the version they compiled against in `tamtree-plugin.toml` (§17.8); the registry fails fast on mismatch.
- Contracts are **append-only within a major** (new optional fields/methods with defaults).
- When a Protocol must change incompatibly: ship the new Protocol **alongside** the old for ≥ 1 minor release, emit `DeprecationWarning` on the old path, and remove only at the next major. The registry accepts both during the window.
- Every Protocol change updates its contract-test base class in the same commit.

### 20.4 Two extensibility tiers

| Tier | Unit | Manifest | Extends |
|------|------|----------|---------|
| **Plugins** (code-level) | pip package via entry points (§17.8) | `tamtree-plugin.toml` | What the platform *can do*: nodes, detectors, judges, memory stores, knowledge/skill sources, credential providers; **not** the §17.7 hooks, which only the application extension fills |
| **Templates** (content-level) | directory/zip/git repo of Git-sync YAML (§17.9, WS7) | `template.yaml` | What users *have built*: flows, agents, skills, personas, policies, widgets — shareable and importable across instances |

Both are manifest-validated and fail fast; both are distribution-ready (a post-v1 marketplace is an additive service, never a format migration). Workspace **mandatory policies (WS3) sit above both tiers** — neither a plugin nor an imported template can bypass them.

### 20.5 Plugin author workflow

`pip install tamtree-plugin-sdk` (re-exported Protocols + manifest schema + contract-test bases — no monorepo checkout) → implement the Protocol(s) → write `tamtree-plugin.toml` → `tamtree plugin test` (green/red against the SDK contract tests) → publish to PyPI → users `pip install`, the registry discovers and validates at boot. Worked example: `examples/plugins/tamtree-guardrail-example/` ships in v0.1 as the community template.

---

## 21. Appendix — Behavioral Benchmark: How n8n Works

Every "n8n parity" / "n8n-style" mention in this document refers to the observed behavior summarized here — never to n8n's implementation (clean-room rule, §3).

- **Engine**: a stack-based executor walks the node graph, passing arrays of JSON items between nodes; `{{ }}` expressions resolve against prior node data via a data proxy (`$json`, `$binary`, `$node`). Supports partial re-execution with "pinned data" and dirty-node tracking. (Tamtree: items model §17.1, expressions §6.7, partial execution WS1.)
- **Authoring**: the visual editor is the only primary authoring surface — trigger-first canvas; per-node configure-and-test against real input data; a template gallery is the dominant creation path in practice, with credential mapping on import; workflows are portable JSON (canvas copy-paste, import/export, API); an Active toggle takes them live. The only authoring *framework* n8n ships is for node authors — there is no workflow DSL. (Tamtree: WS9 journeys, §17.10 schemas, D13; node/plugin framework §20.5.)
- **Scaling**: "queue mode" — a main process handles UI/API/webhooks/scheduling and enqueues jobs to Redis; stateless workers pull and execute; Postgres is the shared store; dedicated webhook processors and task-runner sidecars for user code. (Tamtree gets the equivalent from Temporal task queues and roles, §4/§6.11 — no hand-rolled queue.)
- **Nodes**: 400+ integrations, two authoring styles — declarative (JSON description → generic HTTP executor) and programmatic (class with an execute method); community nodes install as packages. (Tamtree mirrors both authoring styles in WS2 but is deliberately MCP-first instead of chasing connector count, §3.)
- **AI**: LangChain exposed as "cluster nodes" — a root AI Agent node with attachable sub-nodes for model, memory, tools, vector stores, output parsers; MCP server + client support. (The cluster-node canvas pattern is adopted in WS5; MCP in WS2.)
- **Chat widget**: an npm embed wired to a Chat Trigger node — CORS allowlist, streaming, file uploads, CSS-variable theming, window/fullscreen modes. (Tamtree's widget is written from scratch with equivalent behavior, WS6.)
- **Platform features**: encrypted credential store with OAuth2 refresh, sub-workflows, error workflows, workflow history/versioning with publish-vs-save, folders/projects + RBAC, external secrets, insights dashboard, template library, forms, binary-data S3 offload, audit logs. (Parity items live in WS1/WS7; external secrets are post-v1, §16.)
- **Deploy**: Docker Compose (Postgres + Redis + main + workers), Helm charts, managed-K8s guides. (Tamtree's Compose-first posture matches, WS8.)
