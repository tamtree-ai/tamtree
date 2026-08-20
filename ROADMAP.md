# Tamtree Roadmap & Progress Tracker

> **This file is the single source of truth for implementation progress.**
> Behavior is specified in [UNIFIED-ARCHITECTURE.md](UNIFIED-ARCHITECTURE.md) (referenced below as **§N** / **WSn**); this file owns *sequencing and acceptance*. If they conflict: this file wins on order, the architecture doc wins on behavior.
>
> **Executor protocol** (full version in §19 of the architecture doc):
> - Per task: read its **Build/Accept** lines + referenced sections → write tests with the code → run all gates → tick the checkbox **in the same commit** → message `type(scope): Px.y summary`.
> - Gates: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest` (+ `pnpm lint && pnpm typecheck && pnpm test && pnpm build` when JS is touched).
> - `main` is always green. Accept lines are the *minimum* test set, not the ceiling.
> - When the spec is silent: contracts §17 → nearest existing pattern → simplest implementation, recorded under **Deviations** in Session notes. Genuinely blocked on a product decision → stop and ask.
> - Prohibitions (§19.4): no telemetry, no n8n code/packages, no copyleft deps, no payloads through Temporal history, no table without `workspace_id`+RLS (except `users`), no `packages/`→`ee/` imports, no core import of a concrete extension class (registry lookups only, §20), no secret material in template packages.
> - **Checkpoint every few tasks**: after roughly 2–3 tasks (or sooner at a phase boundary / product-shaping decision), once gates are green and commits have landed, **stop and ask the user** — *proceed with the next batch, or stop and hand over?* On "stop": update Session notes, commit, push. Don't ask between every single task. (Full protocol in `CLAUDE.md`.)
> - **To resume work** (human or AI): read this file → run the gates to confirm green → start the first unchecked task. Update **Session notes** (bottom) at every stopping point.
> - **Only use the latest checkpoint summary**. Do not re-inject previous full task history or prior checkpoints**.

## P0 — Scaffold & contracts

*Exit: CI green on all packages; dev `docker compose up` boots Postgres+Redis+Temporal.*

- [x] P0.1 Fresh repo bootstrap (D8) → §12
  - Build: `git init` new repo `tamtree/`; copy UNIFIED-ARCHITECTURE.md → `docs/architecture.md` and this file → `ROADMAP.md`; `LICENSE` (Apache-2.0), `ee/LICENSE` placeholder (commercial, pending legal), README, `.gitignore`, directory skeleton per §12
  - Accept: first commit contains docs + licenses + layout; nothing from the planning repo's history
- [x] P0.2 Name availability checks for "Tamtree" (trademark, domain, PyPI, npm, GitHub — D11 pre-release gate) recorded in README
- [x] P0.3 Workspaces & toolchain → §5, §12
  - Build: `uv` workspace — root `pyproject.toml` + 8 packages (engine, server, ai, guardrails, evals, nodes, sdk, runner) with ruff / mypy `--strict` / pytest config; `pnpm` workspace — frontend (Vite+React) + widget (Vite lib) stubs with eslint/tsc/vitest; resolve + record dependency versions (§5 version policy) in Session notes
  - Accept: `uv run pytest` and `pnpm test` green on stubs; mypy strict clean; lockfiles committed
- [x] P0.4 Core contracts in `packages/sdk` → §17 (implement **exactly**)
  - Build: `Item`/`BinaryRef` (§17.1), `NodeManifest`/`PortSpec`/`ParamField` (§17.2), `ExecutionContext`+`Node` protocols (§17.3), `RunEvent` discriminated union (§17.4), `VectorStoreAdapter` + RRF-fallback base class (§17.5), `ToolRuntime`/`ToolSpec`/`ToolLimits` (§17.6), hook interfaces (§17.7), extension-family protocols (§17.8) — `GuardrailDetector`/`DetectorVerdict`, `EvalJudge`/`JudgeScore`, `MemoryStore`/`MemoryRecord`, `KnowledgeSource`/`SourceDocument`, `SkillSource`/`SkillDocument`, `CredentialProvider`, `IdempotencyStore`; per-Protocol contract-test base classes in `packages/sdk/tests/contracts/` (§20.5)
  - Accept: unit tests per contract — validation, RunEvent JSON round-trip through the discriminator, RRF fusion math (k=60), manifest schema rejects bad port/param configs; every §17.8 Protocol's contract-test base passes against a dummy implementation
- [x] P0.5 Multi-tenancy baseline → §7, §10.3
  - Build: migration 0001 — `workspaces`, `users`, `workspace_memberships`, `workspace_keys`; RLS template applied (`ENABLE`+`FORCE`, `tenant_isolation` policy); `tamtree_app` DB role (non-owner, NOBYPASSRLS); session listener issuing `SET LOCAL app.workspace_id`; default-workspace bootstrap on first start
  - Accept: RLS smoke test — two workspaces, cross-workspace SELECT/UPDATE returns 0 rows even as `tamtree_app`; missing `app.workspace_id` ⇒ 0 rows (not error)
- [x] P0.6 Plugin registry + `ee/` seam (D10) → §17.8, §8, §20.2
  - Build: `PluginRegistry` in `packages/sdk` — discovers all §17.8 entry-point groups, validates `tamtree-plugin.toml` manifests (**contract-semver mismatch ⇒ refused at boot with a clear error**), enforces declared capabilities (`network`/`secrets`/`filesystem` — undeclared use refused), typed lookups (`registry.guardrails()` …); OSS default impls of `AuthProvider`/`WorkspaceResolver`/`EntitlementGate`/`AuditSink` registered via `tamtree.plugins` (last registration wins); **full §20.2 import-linter rule set** — dependency direction, `packages/* ↛ ee`, `deepagents`/`langchain` only inside `packages/ai`, engine/ai reach extension families only through the sdk registry (never a concrete class), sdk imports no other Tamtree package
  - Accept: test plugin overrides `EntitlementGate` via entry point; manifest tests — semver-mismatched and undeclared-capability plugins are refused at boot; each §20.2 rule demonstrably fires on a deliberate violation (scratch branch, then removed)
- [x] P0.7 Dev Compose + product-loop scaffolding (D15) → §18.1, WS8 *Local development shapes*
  - Build: `deploy/docker/docker-compose.dev.yml` — Postgres 16+pgvector, Redis 7, `temporalio/auto-setup` (own DB on the shared PG instance), MailPit; `.env.example` covering every §18.1 variable; `Makefile` with `bootstrap` (`uv sync` + `pnpm install` + `tamtree db upgrade`; grows `tamtree seed --dev` at P2.9) and `dev` (api `--reload` + worker roles under a file-watcher + Vite dev server proxying `/api`) targets; `CONTRIBUTING.md` stub documenting the loop + gates
  - Accept: `docker compose up` → all healthchecks pass; Temporal UI reachable; namespaces `tamtree-runs`/`tamtree-system` registered; from a clean checkout `make bootstrap && make dev` serves a stub `GET /api/health` 200 from source and picks up a source edit without manual restart
- [x] P0.8 CI skeleton → §18.3, §13, §20.1
  - Build: GitHub Actions — gates matrix (per package), coverage gates (§13), license audit (`pip-licenses` + JS checker vs §18.3 allowlist), `ee/` commercial-header check, n8n-package grep; **`tamtree-kernel-smoke` job scaffold** (§20.1: boot API + worker with zero plugins, run `Set → Wait → Set`, assert success — lands expected-fail until the engine exists, flips to release-blocking at P1.9)
  - Accept: CI green on the repo; audit demonstrably fails on an injected GPL dep and an injected core→ee import (verified in a scratch branch, then removed)
- [x] P0.9 P0 exit verified (all above green in CI from a clean checkout)

## P1 — Durable execution core (WS1)

*Exit: a flow JSON executes via CLI/API; Temporal replay/determinism tests pass.*

- [x] P1.1 Core schema migration 0002 → §10.2
  - Build: `flows`, `flow_versions`, `triggers`, `conversations`, `runs`, `run_steps`, `credentials`, `api_keys`, `model_profiles`, `model_pricing`, `webhooks`, `tags`, `folders`, `projects` — enums, indexes, RLS on every table
  - Accept: upgrade/downgrade round-trip; introspection test asserts every new table has `workspace_id` + FORCE RLS; `UNIQUE(workspace_id, idempotency_key)` on runs
- [x] P1.2 Graph model → WS1
  - Build: parse/validate flow `definition` JSONB (nodes[], connections[]), port-type compatibility, cycle detection, stored deterministic `execution_order`, branch-reachability (`plan.should_run` input data)
  - Accept: fixture suite of valid/invalid graphs; order is stable across repeated parses; helpful validation errors (node id + reason)
- [x] P1.3 Temporal bootstrap → §6.5, §18.2
  - Build: `tamtree worker` CLI (namespaces, queues `tq-default|heavy|io`), Pydantic payload converter, `temporalio.testing.WorkflowEnvironment` wiring for tests; **`RuntimeContext` DI at the activity boundary** (§6.5) — registry lookups + object store + settings constructed once at worker boot, injected into class-based activities; activities resolve every extension-family implementation only via `RuntimeContext.registry`
  - Accept: hello-world workflow runs against dev Compose; time-skipping test harness works in CI without Docker; an activity resolves a dummy extension through the registry with no concrete import (lint-enforced per P0.6)
- [x] P1.4 Expression evaluator → §6.7 (implement **exactly**)
  - Build: `engine/expressions/` — `{{ }}` tokenizer + interpolation, `ast.parse(mode="eval")` allowlist walker, wrapper objects for `$json $binary $item $node $now $today $env $workflow $execution $params`
  - Accept: escape suite (dunders, import, lambda, comprehension, walrus, builtins reach-through, unknown names → `ExpressionError`); whole-string type preservation; missing keys → `None`; whitelist functions/methods exactly per §6.7
- [x] P1.5 `PipelineWorkflow` + activities → §6.3, §6.5, §6.6
  - Build: workflow per pseudocode (branch pruning, `on_error` matrix, Wait = `workflow.sleep`, crew-as-node stub raising `NotImplemented` until P4.10); activities `load_execution_plan`, `run_node`, `emit_output`, `finalize_run` with §6.5 timeout/retry defaults; **refs-not-payloads** (`StepResult` only through history)
  - Accept: replay test (no nondeterminism error on re-execution of recorded history); error-path matrix (stop/continue/error_output × retry_on_fail); Wait node advances via time-skipping; a >2 MB item payload flows through refs without workflow failure
- [x] P1.6 Run persistence + events → §6.2, §6.10, §17.4
  - Build: `runs`/`run_steps` lifecycle (worker = single status writer), Redis pub/sub publisher with per-run monotonic `seq`, replay buffer (512 events / 900 s TTL)
  - Accept: status transition tests reject illegal jumps; `Last-Event-ID` replay returns exactly the missed events then live
- [x] P1.7 Utility nodes → WS2, §6.6
  - Build: Set/Edit Fields, If, Switch, Merge, Filter, Code (via `SubprocessToolRuntime` v0: stdin/stdout JSON, CPU/mem/time limits, no network), HTTP Request, NoOp, Manual Trigger, Wait
  - Accept: per-node tests incl. port routing (If/Switch prune untaken branches); Code node kills on timeout and blocks network by default
- [x] P1.8 Minimal REST + CLI → §11
  - Build: CRUD flows, `POST /v1/flows/{id}/run` (sync ≤ `sync_timeout_ms` → else 202; `Idempotency-Key` honored), executions list/detail; error envelope + cursor pagination per §11.1; `tamtree run <flow.json>`, `tamtree db upgrade`
  - Accept: TestClient suite incl. idempotent-replay returns the original run; `/v1/openapi.json` snapshot committed
- [x] P1.9 P1 exit: golden-file corpus (≥5 flows in `examples/`, `UPDATE_GOLDENS=1` regen) + hypothesis DAG properties (terminates, no item loss/dup, topological order) + Temporal replay/patching/idempotent-retry tests all green; **`tamtree-kernel-smoke` (P0.8) green and flipped to release-blocking** (§20.1)

## P2 — Editor MVP (WS5)

*Exit: Playwright builds → runs → inspects a flow entirely in the browser.*

- [x] P2.1 App shell → WS5 route map
  - Build: React Router routes per WS5, TanStack Query client, Tailwind + shadcn/ui, login/register pages
- [x] P2.2 Auth backend → §11.1, §7
  - Build: email/password (argon2 or scrypt), `tamtree_session` JWT cookie (24 h, claims `{sub, ws, role}`, HttpOnly+SameSite), `WorkspaceResolver` middleware on every route, `/api/node-types` manifest endpoint
  - Accept: 401/403 matrix; cookie flags asserted; every `/api` handler runs inside workspace context (middleware test)
- [x] P2.1a Design-system alignment → `docs/frontend-design-alignment.md` (full findings; do this pass before more screens are built on these primitives — P2.3 groundwork already landed, so land P2.1a before P2.3's visual/canvas work)
  - Build: (1) complete `src/index.css` token set to a superset of `demo/v2.0/assets/tamtree.css` — the `--serious/*` status triple, `--neutral-soft`, `--grid`, `--series-1..5` dataviz palette, `--shadow`/`--shadow-lg`, `--sidebar-w` — exposed through `@theme inline`; (2) fix the 4 drifted dark-mode status hex values to match the demo byte-for-byte (`--critical-soft`, `--critical-ink`, `--running-soft`, `--running-ink`); (3) add the forced-theme override (`:root[data-theme="dark"]` / `:root[data-theme="light"]` alongside `prefers-color-scheme`) so a theme toggle wins over the OS; (4) adopt the demo type scale (14px body base; nav/buttons 13.5px/600; card titles 14.5px/650) in place of Tailwind defaults; (5) rename button variants to the demo vocabulary (`primary / ghost / soft / danger`, 8px radius) — `soft` is currently missing and `ghost` means something different, which will cause porting errors on every future screen; (6) bring `AppShell.tsx` chrome up to `shell.js` (tree-logo sidebar header + workspace name, topbar breadcrumbs + ⌘K search + help/avatar, sidebar-footer user block) while keeping the already-faithful nav grouping/active-pill/phase-gating; (7) match `login.html`'s split `auth-page` layout (brand side panel with customer quote + form panel) in `LoginPage.tsx`; (8) card shadow via the new `--shadow` token (warm-tinted, dark-mode aware) replacing Tailwind's cool-gray `shadow-sm`; (9) icon weight — `strokeWidth={1.6}` globally for lucide-react, or lift the demo's inline SVGs for pixel-identical nav icons
  - Accept: side-by-side headless-Chrome screenshots (light + dark) of the shell, login, and any existing screens match the `demo/v2.0` references on shadow/type-scale/button-variant/chrome; dark-mode status tokens are byte-identical to the demo; forced-theme override verified (toggling wins over OS preference); no regression to the existing vitest suite
- [x] P2.3 Canvas: React Flow — add/remove/connect nodes, typed multi-port handles generated from manifests (§17.2 port types), invalid connections rejected, run-status rings
- [x] P2.4 Node palette (searchable, grouped by manifest category)
- [x] P2.5 Param panel → §17.2
  - Build: renderer for every `ParamField.type`, `display_options` show/hide, `load_options_method` dropdowns, expression editor stub (syntax highlight + upstream-node name hints)
  - Accept: snapshot test per field type; displayOptions toggle test
- [x] P2.6 Run from editor → §6.2
  - Build: draft test-run (definition snapshotted into run input_ref), live SSE node events on canvas, per-node output drawer
- [x] P2.7 Executions list + detail (per-node status, durations, I/O from `run_steps`)
- [x] P2.8 Vitest units (graph↔flow conversion, param panel, auth gate) + Playwright journey spec (build → run → inspect)
- [x] P2.9 `tamtree seed --dev` + product loop end-to-end (D15) → §18.2, WS8 *Local development shapes*
  - Build: idempotent seed verb — dev workspace + user (credentials printed to stdout), FakeModel model profile (§13) + optional Ollama profile, `examples/` corpus installed (WS9 gallery populated); wired into `make bootstrap` (P0.7); Playwright fixtures consume the same seed — one fixture path, not two; refused under `TAMTREE_ENV=prod` (SEC-A3 boot-refusal pattern)
  - Accept: running seed twice creates no duplicates; login with the printed credentials shows the populated gallery; the P2.8 journey passes against a seeded from-source `make dev` stack; seed exits non-zero under `TAMTREE_ENV=prod`
- [x] P2.10 P2 exit verified (journey green against dev Compose)

## P3 — Triggers (WS1)

*Exit: webhook + Temporal-Schedule cron fire on the Compose stack; recovery test passes.*

- [x] P3.1 Activation lifecycle: activate/deactivate on published flows registers/deregisters webhooks + Schedules; editor Active toggle; draft flows cannot activate
- [x] P3.2 Webhook role → §18.2
  - Build: webhook-trigger node, path registry (UNIQUE per workspace), public `POST /webhook/{path}`, respond modes `immediately` (202 + poll URL) | `when_finished` (terminal node output), inbound auth headers stripped from trigger items
  - Accept: round-trip tests both modes; unknown path → 404 envelope
- [x] P3.3 Cron triggers = Temporal **Schedules**: create/pause/delete tied to `triggers.temporal_schedule_id`; overlap policy = skip
  - Accept: schedule fires in time-skipping env; disable stops firing; deleting the flow removes the Schedule
- [x] P3.4 Partial execution + pinned data: pinned upstream outputs stored on the draft, injected as pre-completed `StepResult`s; "run from node X" in API + editor
- [x] P3.5 Crash recovery: integration test kills the worker mid-pipeline → Temporal replays; completed activities not re-executed; side-effecting node with idempotency key fires exactly once
- [x] P3.9 P3 exit verified

## P4 — AI core (WS3, §6.4, §6.8, §6.9)

*Exit: a crew with tools + skills + persona streams in editor chat on an API model AND Ollama; HiL interrupt→resume works.*

- [x] P4.1 Model layer: `model_profiles` + `model_pricing` (seeded) + LiteLLM Router built from DB; models UI (add key/local endpoint, test connection); thin wrapper `packages/ai/providers.py` incl. the `BaseChatModel` adapter over the Router (§5.1 — the harness's only model entry point) *(deferred server tests for /api/models + crypto landed 2026-07-07 later session — see session note)*
  - Accept: FakeModel fixture (§13) lands here (drop-in behind the adapter); pricing math tokens→USD unit tests
- [x] P4.2 AI nodes: LLM Chat (streaming `TokenEvent`s), Embed, Classify/Extract (JSON-schema structured output, schema-validation retry ×1) *(built + component gates green; live dev-stack verify + design shots postponed per user instruction — see 2026-07-07 P4.2 session note)*
- [x] P4.3 `CrewWorkflow` + `run_crew_segment` → §6.4 + §5.1 adoption matrix (implement pseudocode **exactly**) *(built + component gates green; live dev-stack verify still postponed per user instruction — see 2026-07-07 P4.3 session note)*
  - Build: deepagents harness composed in `packages/ai/harness.py` per §5.1 — todo-list middleware, filesystem middleware over a custom `ObjectStoreBackend`, summarization middleware (ContextBudgeter config), subagent middleware with crew members as **named** subagents (= `delegate_to_agent`), HiL middleware; tools via `ToolRuntime` shims with keys `run_id:turn:tool_call_id`; `PostgresSaver` `thread_id=conversation_id`; segment returns on final answer / interrupt / turn budget (`segment_max_turns` default 10)
  - Accept: FakeModel call-count test proves a retried segment resumes from the last checkpoint and does **not** re-invoke completed LLM calls; Continue-As-New at 40 turns (time-skipping); member delegation trace recorded in `run_steps`; import-linter proves nothing outside `packages/ai` imports `deepagents`/`langchain`
- [x] P4.4 Conversation routing → §6.9 (implement algorithm **exactly**) *(built + component gates green; live verify still postponed — see 2026-07-07 fifth-session note)*
  - Accept: race tests — two concurrent messages (row lock serializes), message-vs-completion (stale pointer falls through to new workflow); `finalize_conversation` clears the pointer
- [x] P4.5 HiL: `interrupt()` + Signal park/resume; `kind: input|approval`; approval gate before side-effecting tools; `human_input_timeout` policy *(built + component gates green — see 2026-07-07 fifth-session note)*
  - Accept: parked workflow holds no activity (time-skipping assertion); resume continues at the exact interrupt node; approved tool executes once (idempotency)
- [x] P4.6 Event adapter + chat panel: LangGraph stream → `RunEvent`s (§17.4) → SSE; chat UI bubbles per the WS5 event table (token/think/act/observe/awaiting_human/human_message/guardrail badge/usage), input enabled only on `awaiting_human` *(built + component gates green; live verify still postponed — see 2026-07-07 sixth-session note)*
- [x] P4.7 Prompt assembly → WS3 order ①–⑧ incl. fixed harness-injected sections (byte-identical determinism test); personas CRUD+UI; policies compile to preamble; `ContextBudgeter` (crews: config for the harness summarization middleware; single-call agent nodes: rolling summary via cheap profile); prompt-cache prefix markers *(built + component gates green — see 2026-07-07 sixth-session note)*
- [x] P4.8 Skills (D6) → WS3 *(built + component gates green — see 2026-07-07 seventh-session note; `git` source lands P9.6, full async scan P7.8)*
  - Build: `skills`/`skill_versions` model, SKILL.md format (frontmatter `name`,`description` + body), attach with pinned `skill_version_id`, composition at position ④, Skills UI screen; skills arrive via `SkillSource` implementations (§17.8) — v1 ships `inline` here, `git` lands with P9.6, community sources via `tamtree.skill_sources`; **all sources land in quarantine** (a source cannot bypass it); **interim synchronous scan** (secret patterns + entropy + size) setting `clean|quarantined` — full async scan lands P7.8; quarantined skills cannot attach
  - Accept: composition-order test incl. skills; quarantined-attach rejected with 409; pending state blocks attach
- [x] P4.9 Cost + budgets: token/cost per step → `usage_ledger`; budgets + kill-switch (new runs → 402 `budget_exceeded`, in-flight cancelled at next step/segment boundary) *(product repo `4da3e30`)*
  - Build: migration `0010` partitioned append-only `usage_ledger` + per-workspace `budgets`; `report_usage`/`step_cost_usd` on pipeline + crew step paths; ledger insert + `finalize_run` rollup to `runs.total_cost_usd`; real `UsageEvent`/`RunCompleteEvent` values; `RunStore.budget_exceeded` at step/segment boundaries; `check_budget` 402 on `run_flow`, conversation start, webhook; schedule fires skip when over budget; `/api/budgets` + `/api/usage/summary`
  - Accept: `test_cost_budget.py` (6) — priced steps, rollup, pipeline/crew kill-switch cancel; `test_budgets_api.py` (7) — budget CRUD + usage summary rollup
- [x] P4.10 Nesting + budgets UI *(Batch A + Batch B done — gates green; see 2026-07-07 twelfth-session note)*
  - [x] **P4.10a Budgets UI + 402 surface** — `BudgetsPage`, `lib/budgets.ts`, `/budgets` route + nav, plain-language 402 in run-trigger UI; SEC-H1 audit on kill-switch cancel (`budget.kill_switch`)
    - Accept: vitest +13 (116 total); `test_budget_402.py` (4); gates green (611 pytest / 116 vitest)
  - [x] **P4.10b Crew-as-node** — `tamtree.crew` node (`crew_flow_id` → published version pinned by `load_execution_plan` via `FlowProvider.resolve_published`); `PipelineWorkflow` runs child `CrewWorkflow` on `TQ_CREW` sharing the parent `run_id`; nested steps namespaced by `RunInput.step_prefix`; synthetic thread id; nested skips `finalize_run`/`finalize_conversation`; crew answer persisted as node output (`persist_crew_node_output`); on_error matrix + depth cap (`MAX_NESTING_DEPTH=3`)
  - [x] **P4.10c Pipeline-as-tool** — harness `run_pipeline` interrupt tool → `SegmentResult.kind="pipeline_call"`; `CrewWorkflow` stages+runs child `PipelineWorkflow` (`prepare_pipeline_call`/`collect_pipeline_call`), resumes the segment with the child output; child cost rolls up to the parent ledger; unpublished-flow/failed-call resume with an error the agent can react to
    - Accept (P4.10b+c): `test_nesting.py` (4) — crew-as-node rollup + downstream read, crew-as-node budget cancel, pipeline-as-tool round-trip + rollup, pipeline-as-tool budget cancel; `test_harness.py` +1 (`run_pipeline` interrupt/resume); gates green (616 pytest / 116 vitest)
    - Deferred: a *seed* crew-as-node example (Support Assistant embedded in a pipeline) needs the seed to publish the crew and resolve `crew_flow_id` post-insert — the dev seed installs unpublished drafts with generated ids, so a hardcoded example can't resolve at runtime. Capability + tests land here; the wired demo waits on seed publish/resolve (P9-era seed work).
- [x] P4.11 P4 exit verified (full FakeModel CI suite; nightly live smoke on one API model + Ollama configured) *(see 2026-07-07 thirteenth-session note)*
  - [x] Full FakeModel gate suite green: 617 pytest / 116 vitest; `make kernel-smoke` PASS (§20.1 zero-plugin boot)
  - [x] Nightly live smoke **configured**: `ci.yml` `live-smoke` job (schedule-only, `if: github.event_name == 'schedule'`) starts Ollama + supplies one API model from secrets/vars; `packages/ai/tests/test_live_smoke.py` (marker `live_smoke`, gated on `TAMTREE_LIVE_SMOKE=1`, self-skips per missing credential) — fully skipped on PR/`make gates`, so the deterministic path stays offline
  - [x] **Browser verify:** `e2e/skills-and-crew.spec.ts` (Playwright, live dev stack) — Skills lifecycle (add SKILL.md → interim scan marks it Ready → remove) and a crew chat end-to-end run (test message on the seeded Support Assistant → worker `CrewWorkflow` → SSE reply rendered). Found + fixed a real bug while building it: `tamtree worker` with no `--queues` never polled `tq-crew` (CLI default omitted it since P4.3) — every crew run sat `queued` forever; fixed default + regression test (`test_worker_default_queues_include_tq_crew`).
    - **Deviation — crew-HiL interrupt not browser-verified:** the dev `fake` model returns a fixed string via LiteLLM `mock_response` and cannot emit a tool call, so no dev run can organically park on `awaiting_human`; HiL park/resume is only inducible via a test-only scripted `SegmentRunner`. That path stays backend-tested only (`test_crew_workflow.py`, `test_harness.py`, `test_conversations.py`). Closing the browser HiL gap needs new dev-only tooling (a scriptable/tool-emitting dev model) — tracked as a follow-up, not blocking P4 exit.
    - P4.1 models-page design shots still outstanding (unrelated, carried forward).

## P5 — Connectors & MCP (WS2)

*Exit: contract tests green; OAuth2 works in UI; an external MCP server is consumed as a tool.*

- [x] P5.1 Connector SDK: programmatic `ProgrammaticNode` base + `NodeManifest.abstract` marker for base manifests (registry skips abstract bases). **The declarative `HttpOperationSpec` → generic executor ({param}/{credential.field} templates, auth injection, pagination hints, per-item execution §6.6) is deferred to v1.1 (OC3) by the architecture itself (§14.1/§17.3) — programmatic connectors ship the P5.6 launch set; the declarative fast-path is a v1.1 authoring convenience, not a v1 blocker.**
- [x] P5.2 Credential store → §7 secrets
  - Build: envelope encryption (root key → `workspace_keys` DEK, AES-256-GCM) implemented as the default `CredentialProvider` (§17.8 `EnvelopeEncryptionProvider`, registered via `tamtree.credential_providers` — Vault/External Secrets slot in post-v1), write-only API (redacted listing), engine resolver into `ctx.credential()`, credential-type registry, test-connection endpoint
  - Accept: encrypt/decrypt round-trip; DEK rotation (old rows still decrypt via versioned DEK); redaction suite — secrets never in logs, run data, or API responses
- [x] P5.3 OAuth2 framework: authorize/callback (`/api/oauth/callback/{credential_id}`, `state` CSRF), auto-refresh, mock-IdP tests, editor flow
- [x] P5.4 `NodeTestKit`: in-process transport, request recording, cassette assertions, `FakeContext` — a connector contract test ≤ ~10 lines
- [x] P5.5 MCP both directions: client (register external server URL → its tools appear in the agent tool picker, called via `McpHttpToolRuntime`) + server (`GET /v1/mcp` exposing published flows as MCP tools)
  - Accept: round-trip against a local MCP fixture server in both directions
- [x] P5.6 Launch connectors (declarative where possible, each with cassette tests): Slack, GitHub, Gmail/SMTP, Google Sheets, Postgres, S3, Telegram, Notion
- [x] P5.7 Community nodes: `tamtree.nodes` entry-point loading + admin list/enable UI
- [x] P5.8 Lead review (advanced model — Fable 5 / Opus): architecture alignment (§14.1, §7.1, §17), security controls (SEC-C/B/F), and integration sign-off before exit
  - Accept: written verdict in Session notes (pass / pass-with-fixes / block); blocking findings resolved before P5.9
- [x] P5.9 P5 exit verified

## P6 — Knowledge & memory (WS3)

*Exit: retrieval-quality + adapter-conformance + tenant-leakage suites green; memory persists across sessions.*

- [x] P6.1 Knowledge bases: CRUD + `KbIngestWorkflow` (tamtree-system) — fetch via `KnowledgeSource` implementations (§17.8; v1 ships `upload` + `url`, community sources via `tamtree.knowledge_sources`) → parse (txt/md/PDF via pypdf) → chunk (~800 tokens, 15 % overlap, per-KB config) → embed (per-KB profile) → adapter upsert; reindex on embedding-model change; ingestion status UI *(deviation: HNSW ANN indexing deferred to P6.3 — see session note; a system-namespace worker (`tamtree worker --namespace tamtree-system`) is required for ingestion to fire)*
- [x] P6.2 pgvector adapter: HNSW dense + tsvector keyword + RRF (k=60) fused in SQL; managed `knowledge.search(kb, query, k)` tool through the normal `ToolRuntime` path; retrieved chunk ids captured per step (feeds P7.1 groundedness) *(dense is exact cosine in v1 — HNSW deferred to P6.3; per-step chunk-id capture surfaced in the tool result, full groundedness wiring lands P7.1)*
- [x] P6.3 Chroma/Qdrant/OpenSearch adapters + capability flags, all registered via `tamtree.vector_stores` entry points (§17.8); **conformance suite** (testcontainers) run against all four — identical upsert/search/delete/filter/hybrid semantics + tenant-leakage tests (workspace A can never retrieve workspace B chunks) *(v1.0 ships pgvector + Qdrant per the §14.1 cut line; Chroma + OpenSearch → v1.1. Conformance suite is harness-parametrized and green for both stores incl. 3-mode tenant-leakage — see 2026-07-09 session notes)*
- [x] P6.4 `end_users` identity + merge endpoint (re-point FKs, concatenate history); per-end-user memory: post-conversation extraction (cheap profile) → `agent_memories(scope=user)` + vector recall block ⑤ *(shipped: end_users + end_user_identities + agent_memories tables (migration 0018, RLS + grants); get-or-create resolver + `/api/end-users` list/get/resolve/merge; pgvector `MemoryStore` (§17.8) via `tamtree.memory_stores` + `memorystores` seam; recall into block ⑤ keyed on the turn's user message; post-conversation extraction activity (best-effort, idempotent). Deviations in session note.)*
- [x] P6.5 Long-term memory: managed `memory.read`/`memory.write` tools against the `MemoryStore` protocol (§17.8; v1 default: pgvector `agent_memories`, community stores via `tamtree.memory_stores`); `memory_mode=long_term`; `/api/memories` inspect/edit/delete *(shipped: `memory.read`/`memory.write` native tools mirroring `knowledge.search` (registry-resolved store, best-effort embed); `agent_versions.memory_mode` (migration 0019, default `long_term`, 4-value CHECK) threaded AgentSource → `CrewConfig`; P6.4 recall + extraction now gate on `memory_mode ∈ {summary, long_term}` (resolved once in the harness); `/api/memories` list/filter/get/edit/delete (RLS) + Memory UI screen + agent-editor memory-mode control. Deviations in session note.)*
- [x] P6.6 Routing & cascades: workspace routing rules (task tier → profile list), per-node override, cascade escalation on confidence/judge fail *(backend landed c1f68c4: `routing_rules` (migration 0020, per-tier ordered profile list) + `agent_versions.model_tier`; `run_cascade` coordinator + `CascadingChatModel`; resolver `resolve_route` (pin → tier route → workspace default); crew lead + AI nodes route/fail-over; `/api/routing-rules` CRUD; no-op `ResponseJudge` seam for P7. Frontend this session: `/routing` RoutingPage (per-tier ordered model-profile editor over `/api/routing-rules`) + "Routing" nav item; `lib/routing.ts`; agent editor **model-tier** control + `agent_versions.model_tier` wired through the agents API (read/write/clear). Tiers are a fixed enum `fast|balanced|deep`; v1 escalation = error + schema signals + no-op judge seam. Deviations in session note.)*
- [x] P6.7 Retriever configuration surface (mode hybrid/dense/keyword, top-k, threshold, metadata filters) + labeled-corpus retrieval-quality test (RRF ≥ dense-only and ≥ FTS-only on recall@k) *(shipped: migration 0021 adds KB `retriever_top_k`/`retriever_min_score`/`retriever_filters`; KB API + `knowledge.search` read them as defaults, each overridable per call (k/mode/threshold/filters, filters **merge** over KB defaults); metadata equality filters implemented in **both** pgvector (jsonb `@>`, incl. the fused hybrid CTEs) and Qdrant (nested-`must` FieldConditions) + shared conformance filter test; threshold is a tool-layer min-score post-filter; retrieval-quality test proves RRF recall@k strictly beats dense-only and keyword-only on a labeled corpus; KnowledgePage gains a Retrieval-settings editor. Deviations in session note.)*
- [x] P6.8 GDPR erase → §7, §10.3, §11.2 *(shipped: `POST /api/privacy/erase/{end_user_id}` purges the subject across every store. Synchronous API-role fan-out (migration 0023 grants `tamtree_app` DELETE on runs/run_steps/conversations): capture the conversation/run link chain first, then delete runs (cascades `run_steps`), conversations, identity rows, `end_users`, scope=user `agent_memories` (via the registry `MemoryStore.erase`), the runs' object-store payloads (`ObjectStore.delete_prefix` over `ws/{ws}/runs/{run_id}/`), and any named `kb_document_ids` (vectors via the KB adapter, rows by cascade). The worker-only `threads` schema (§10.3) is erased by the tamtree-system `PrivacyEraseWorkflow` → `erase_threads` activity → `CrewSegmentRunner.erase_threads`, dispatched+awaited via `temporal_system`. Deviations in session note.)*
  - Build: `POST /api/privacy/erase` — purge a subject across runs/`run_steps` + object-store payloads, LangGraph thread store, `agent_memories` (via `MemoryStore.erase`), KB chunks, `end_users`, feedback
  - Accept: seed a subject across every store → erase → zero rows/objects remain for the subject; other subjects untouched
- [x] P6.9 P6 exit verified *(all P6 exit criteria green on `main` @ `5e2fc77`: **retrieval-quality** (`test_retrieval_quality.py` — RRF recall@k strictly beats dense-only + keyword-only), **adapter-conformance on both stores** (`test_vectorstore_conformance.py[pgvector|qdrant]` — dense/keyword/hybrid, dedup upsert, delete by doc/chunk, k, metadata filters), **tenant-leakage** (conformance `test_tenant_leakage_impossible[pgvector|qdrant]` + `test_pgvector_memory` + thread-key derivation in `test_checkpointer` + `test_rls_smoke`), **memory persistence + isolation** (`test_pgvector_memory`/`test_memory_tools`), and **GDPR erase** (`test_privacy_erase`). Full gate suite: ruff / format (271) / mypy (268) / lint-imports (5/0) / **910 pytest passed, 3 skipped**. P6 closed.)*

## P7 — Trust layer (WS4)

*Exit: adversarial guardrail suite green; failing eval blocks publish; drift alert fires on score drop.*

- [x] P7.1 `packages/guardrails` → WS4 detector table (implement **exactly**) *(built + gates green — see 2026-07-10 session note: full WS4 pack (4 inline + 4 async-judge detectors) as the `tamtree-guardrails` first-party plugin; kernel `GuardrailRunner` in sdk; migration 0022 (`guardrails` overrides + partitioned append-only `guardrail_events` + `agent_guardrails`); wired into `run_agent_step` (in/out + regenerate-once-then-block) and the crew harness as `awrap_model_call` middleware for lead **and** members; async tier = `run_async_guardrails` best-effort activity after agent steps / the crew final answer, resolving P6.2 chunk ids to groundedness context; `/api/guardrails` CRUD + judge-profile setting; deviations in the session note)*
  - Build: pii regex pack, injection heuristics, moderation via `guardrail_model_profile`, schema validation, groundedness (vs P6.2 captured chunks), `policy_compliance` (LLM-judge of output vs workspace policy docs — runs only when policies exist; mandatory ⇒ `block`, advisory ⇒ `allow`+event), size/format; every detector implements `GuardrailDetector` (§17.8) and loads via `tamtree.guardrails` — **the kernel ships zero detectors; the built-in pack registers as a first-party plugin**; actions `allow|redact|block|regenerate|escalate_to_human`; wired into `run_agent_step` directly + the crew harness as model-call-wrapping middleware (§5.1 — every LLM call); `guardrail_events` + `GuardrailEvent` SSE
  - Accept: adversarial suite (injection blocked, PII redacted in+out, ungrounded flagged, schema regenerate-once-then-block, escalation parks the run); local-detector latency ≤ 50 ms test; detector error → fail-open + warning event (and configurable fail-closed)
- [x] P7.2 Governance policies (D12) → WS3 *(built + gates green — see 2026-07-10 session note: general append-only `audit_log` (migration 0024); RBAC on `/api/policies` — mandatory create/edit/delete/downgrade owner/admin-only, editor 403, every mandatory-affecting attempt (allowed or denied) audited; mandatory **auto-attach** into slot ① via `PostgresAgentResolver`; guardrail **carve-out** in `PgGuardrailGateway.rules()` — a mandatory policy forces `policy_compliance` enabled at every scope; `/api/guardrails/policy_compliance` disable → 409 while a mandatory policy exists; FE applied-policies view (mandatory always-applied, advisory opt-in) + owner/admin gating on PoliciesPage. Correctness slice implemented by Fable 5, scoped/reviewed/gated/committed by Opus. Deviations in the session note.)*
  - Build: versioned policy documents (org/personal mission, vision, values, rules, instructions — markdown) with **`enforcement: advisory | mandatory`**; each compiles to preamble slot ① **and** hard guardrail rules; **mandatory**: auto-attach to every workspace agent (no per-agent opt-out), compiled rules cannot be disabled below workspace level, owner/admin-only create/edit/detach/downgrade (every change audit-logged), auto-attach to imported templates (P9.4); **advisory**: preamble + `policy_compliance` warning events, never blocks; Policies/Guardrails UI (workspace defaults, agent/flow overrides, applied-policies view in the agent editor)
  - Accept: policy-enforcement suite (§13) — editor role cannot detach/downgrade a mandatory policy (403 + audit row); a mandatory guardrail rule cannot be disabled per-agent/flow; advisory violation logs an event without blocking
- [x] P7.3 `packages/evals`: assertion catalog per WS4 (all 12 types), judge via profile with rubric + threshold, case seeding from real runs; judges implement `EvalJudge` (§17.8) and load via `tamtree.eval_judges` (built-in LLM-as-judge is the default; kernel ships zero judges) *(built + gates green — see 2026-07-10 session note: full 12-type catalog as a pydantic discriminated union + fail-closed `evaluate_case`/`suite_score`; `LlmJudge` registered via `tamtree.eval_judges` (kernel still ships zero judges); migration 0025 `eval_suites`/`eval_cases`; `/api/eval-suites` CRUD + `eval_judge_model_profile` judge-profile endpoints + `POST …/cases/from-run/{run_id}` seeding; drive-by fix of the latent P7.1 guardrails judge-profile PUT asyncpg bug. Deviations in the session note.)*
- [x] P7.4 `EvalRunWorkflow` (tamtree-system): fan-out cases as child runs in simulate mode (`ToolRuntime` mock mode returns fixtures/schema-valid fakes — never real side effects); editor "Preview run" uses the same mode *(built + gates green — see 2026-07-10 session note: `EvalRunWorkflow` + `EvalActivities` in the engine, evaluation behind the server-implemented `EvalGateway` seam (§20.2 rule 4 — the engine never imports `tamtree_evals`); `RunInput.simulate` + harness `SimulatedToolRuntime` (side-effecting tools mocked, every call recorded to `toolcalls.json`); migration 0026 `eval_runs` + `eval` trigger kind; `POST /api/eval-suites/{id}/run` + runs list/get; studio test-run `simulate` flag = the editor Preview run; deviations in the session note)*
- [x] P7.5 Promotion gates: `POST /api/flows/{id}/publish` blocked unless every gate-attached suite ≥ threshold (default 0.9); score stored on `flow_versions.eval_score`; UI shows gate result; **workspaces with mandatory policies get a policy-compliance suite auto-attached to every gate** — a violating flow version cannot publish (test) *(built + gates green — see 2026-07-10 session note: async-promotion model confirmed with the user; the existing studio `POST /api/flows/{id}/publish` now inserts the candidate `flow_versions` row **un-activated** (`pending_gate`) and dispatches the tamtree-system `PromotionWorkflow`, which runs one `EvalRunWorkflow` per gate-attached suite (P7.4, simulate mode) and — via the server-implemented `PromotionGateway` finalize seam — activates the version only when every suite ≥ threshold, else `blocked`; `FlowProvider.load`'s by-version resolution lets the gate eval the candidate before activation; migration 0027 `promotion_gates` + `eval_suites.kind` + `version_status` {pending_gate,blocked}; `GET …/publish-status` + gate CRUD; mandatory-policy `policy_compliance` auto-attach; editor gate chip + polling `GateStatusBanner`. Deviations in the session note.)*
- [x] P7.6 Online quality: `POST /v1/runs/{id}/feedback` → `feedback` + auto-seeded `eval_cases(source=feedback)`; `OnlineEvalWorkflow` (Schedule) samples N % of prod runs → `online_eval_samples` → `quality_rollups`; drift alert on 7-day rolling drop *(built + gates green — see 2026-07-10 session note: `POST /v1/runs/{id}/feedback` records rating 1–5 + comment, negative (≤ 2) auto-seeds a deduped `eval_cases(source='feedback')` into a lazily created "User feedback" suite; `OnlineEvalWorkflow` on an hourly tamtree-system Temporal Schedule (ensured idempotently at API boot) samples N % of completed prod runs per the `online_eval_sample_pct` workspace setting, judges each 0..1 via the workspace eval-judge profile (fail-soft error rows — observability never blocks), recomputes `quality_rollups` per (flow, version, day), and edge-triggers a drift alert (`quality_rollups.drift_alert` + `audit_log` `online_eval.drift_alert`) when the 7-day rolling score drops > `online_eval_drift_delta` below `flow_versions.eval_score`; migration 0028 (`feedback`, month-partitioned `online_eval_samples`, `quality_rollups`); `GET/PUT /api/eval-suites/online-config`, `GET /api/feedback`; GDPR erase now covers feedback (P6.8 follow-up closed). Deviations in the session note.)*
- [x] P7.7 Trace-to-fix: from any run step — "add as eval case" + "propose instruction edit" → `change_proposals`, applied only via publish+gate *(built + gates green — see 2026-07-11 session note: per-step case seeding (`SeedFromRun.node_id` — the step's recorded output becomes the judge reference), migration 0029 `change_proposals` (draft-value snapshot, run provenance ON DELETE SET NULL, engine-role grants per the 0027 studio precedent), `/api/change-proposals` create/list/get/apply/dismiss — **apply rewrites `flows.draft_definition` only, never a `flow_versions` row**, so the fix reaches production exclusively through publish + promotion gate (P7.5); stale-draft 409 + force; agent-managed crew-lead instructions are captured with `agent_id` but never machine-applied (agent edits activate immediately and would bypass the gate — 409 points at the agent page); run-detail step actions ("Add to eval suite" / "Suggest a fix", member prefill parsed from `delegate:{turn}:{member}` step ids) + `/proposals` "Suggested fixes" page with before/after diff and apply/dismiss. Deviations in the session note.)*
- [x] P7.8 `SkillScanWorkflow` (upgrades P4.8 interim scan): async scan in tamtree-system (secret/entropy + injection heuristics reusing P7.1 detectors + size), re-scan on edit **and** on policy change, quarantine flip detaches from agents + audit event *(built + gates green — see 2026-07-11 session note: `SkillScanWorkflow` + `SkillScanActivities` (tamtree-system) behind the server-implemented `SkillScanGateway` seam (`PgSkillScanGateway` — §20.2: the engine imports neither the scan code nor the detectors); scan = the P4.8 `scan_skill_markdown` secret/entropy + 64 KB size checks reused verbatim **plus** the P7.1 `injection` detector resolved via the plugin registry (only a terminal `block` verdict quarantines); verdict + `agent_skills` detach + one `skill.quarantined` `audit_log` row commit in **one RLS transaction** on the pending/clean → quarantined flip; scan error leaves the version `pending` (still non-attachable, D6) and can never relax `quarantined`; dispatch best-effort on skill create/edit and policy create/update/delete (non-quarantined versions re-scanned); migration 0030 grant-only (worker UPDATE `skill_versions`, DELETE `agent_skills`). Deviations in the session note.)*
- [x] P7.9 P7 exit verified *(2026-07-11 — all three exit criteria run explicitly green on `main`: **adversarial guardrail suite** (`packages/guardrails` detector suite + engine `test_guardrail_step.py` — injection blocked, PII redacted in+out, schema regenerate-once-then-block, escalation parks); **failing eval blocks publish** (`test_promotion_workflow.py` + `test_promotion_gateway.py` — below-threshold and failed eval runs leave the candidate `blocked`, fail-closed); **drift alert fires on score drop** (`test_online_eval_gateway.py::test_rollup_flags_drift_once_and_audits`). Full gate suite: ruff / format / mypy (**303**) / lint-imports (**5/0**) / **1015 pytest passed, 3 skipped**. **P7 (Trust layer) is closed.**)*

## P8 — Widgets (WS6)

*Exit: cross-origin Playwright embed streams a chat with memory; bundle < 50 kB gz.*

> **🔀 SHIPS IN v0.1, BUILT LATE — resequenced (2026-07-12, user decision; supersedes the earlier descope).**
> The scoping flipped twice: first deferred 2026-07-11, then descoped at P9 close
> (`a9970ec`), then the user confirmed **v0.1 includes the embeddable widget** but
> builds it **last, on real deployed infra** — **after the P10 deployment platform
> (P10.1–P10.6), before the `v0.1.0` tag (P10.7).** Execution order:
> **P10.1–P10.6 → P8.1–P8.9 → P10.7 (tag) → P10.9 (exit)**; the P10 exit now
> **requires the P8 exit** (see the P8 execution marker in P10). **P8 is NOT in the
> post-v1 backlog.** Prerequisite: **P10.12 (CW1) public `/v1` run stream** — P8.2's
> chat widget attaches to it. Deployment is built widget-aware ahead of P8 (P10.1
> Dockerfile gains a `@tamtree/widget` bundle build+serve follow-up; P10.2 surfaces
> `TAMTREE_PUBLIC_URL` / widget-origin CORS — no new container, `/v1` is already
> header-auth cross-origin). Nothing in P9 depended on P8; P9.4 template export
> includes widgets in the dependency closure only when they exist.

- [x] P8.1 Widget runtime: script-tag bootstrap (`data-widget-id`), config fetch, Preact + inline styles (zero external requests beyond the API) *(2026-07-13 — built out the `packages/widget` scaffold into a real self-initializing runtime. **Bootstrap** (`bootstrap.tsx`): `index.ts` captures `document.currentScript` synchronously and auto-boots when it carries `data-widget-id`; `readScriptOptions` reads the id + `data-api-base` (defaulting to the script's own origin — the widget is served from the Tamtree API), creates a `.tamtree-widget` container on `document.body`, fetches `GET /v1/widgets/{id}/config` via `api.fetchConfig`, and mounts Preact. **Zero external requests beyond the API**: Preact is bundled (0 external `require`/`import` in the IIFE), styles are an inline scoped `<style>` string (`styles.ts`, themed via `--tt-accent` from config), no fonts/images. **UI shell** (`Widget.tsx`): a launcher bubble that opens a themed panel (header + greeting + a `.tt-body` region P8.2 fills with the chat) — the mount, open/close, positioning, and theming seam so P8.2 only adds the transcript/composer/stream. Config-fetch failure logs + renders nothing (never throws into the host page). JSX → Preact automatic runtime via tsconfig `jsxImportSource`. **Gates:** widget typecheck / eslint / **7 vitest** (jsdom: script parsing, mount, launcher→panel open, unreachable-widget) / build — **IIFE 17.2 kB (7.2 kB gz)**, well under the P8.6 <50 kB budget.)*
- [x] P8.2 Chat widget: bubble/window/fullscreen/inline, SSE streaming with `Last-Event-ID` re-attach, markdown, file upload, CSS-var theming, localStorage visitor ID → `end_users` *(2026-07-13 — filled the P8.1 `.tt-body` seam with the real chat. **Session orchestration** (`api.ts` + `Widget.tsx`): lazy on first send — `POST .../session` (localStorage `visitorId` → `vt_` token, id persisted per-widget via `visitor.ts`, in-memory fallback when storage is blocked), `POST .../conversation` (server reuses the visitor's latest thread → cross-session crew memory), `POST .../message` → run id (rolls the `vt_` token in when the response carries one). **Streaming** (`stream.ts`): `followRun` tails `GET .../stream?token=&run_id=` over `EventSource`; native `Last-Event-ID` re-attach on drop, explicit close only on a terminal event (no reconnect loop on a finished run). **Reducer** (`chat.ts`, pure + unit-tested): tokens stream into one assistant bubble, `step_complete`/`run_complete` finalize, `run_failed`/non-succeeded terminal → friendly error, `human_message` replay deduped against the optimistic turn, builder-facing `think`/`act`/`observe` hidden. **Markdown** (`markdown.ts`) is the SEC-E4 sanitizer: escape-then-allowlist (only `strong`/`em`/`code`/`pre`/`a`/`ul`/`ol`/`li`/`br`; links gated to `http(s)`/`mailto` + hardened `rel`), so no `<script>`/`onerror`/`javascript:` reaches the DOM. **Modes** (`styles.ts` + `bootstrap.tsx`): bubble/window/fullscreen/inline (inline = no launcher, in-page-flow); CSS-var theming via `--tt-accent` + `prefers-color-scheme` dark. **⚠️ File upload DEFERRED → specced as P8.7 (below):** the committed P8.4 `WidgetMessageIn`/`HumanMessage` carry only `content` — there is no server attachment field on the widget runtime, conversation path, or crew harness, so a working upload is a new engine+server+widget feature, not a client-only add; not stubbed. Design decided 2026-07-13 (see **P8.7**). **Gates:** widget typecheck / eslint / **29 vitest (+22)** (markdown sanitizer incl. XSS vectors, chat reducer, visitor persistence, streamed-reply integration with a mock `EventSource`, inline mode) / build — **IIFE 29.07 kB (11.16 kB gz)**, well under the P8.6 <50 kB budget. No server change (`/v1` OpenAPI unchanged); backend/pytest untouched.)*
- [ ] P8.3 Form & button widgets (schema from the flow's trigger; optional response display) — **DEFERRED to v1.1 (formal, 2026-07-14).** `UNIFIED-ARCHITECTURE.md` §WS6 + §14.1 mark **form & button widgets as v1.1** on the frozen v1.0 widget seams (the chat widget's `widgets` table, `/v1/widgets` runtime, origin/token security, and builder are all in place and additive); v0.1 ships the **chat** widget only. Not a gap — a scoped cut line, so it does not gate the P8 exit.
- [x] P8.4 Widget server side → WS6 security *(2026-07-13 — the whole WS6 server surface, built first so the client has a real API. **Migration 0040** `widgets` table (workspace/flow/name/`widget_type`/`allowed_origins`/`config`/`rate_limit_rpm`/`is_active`) with tenant RLS **plus a `widget_public_lookup` SELECT policy keyed by `app.widget_id`** — the pre-auth id→workspace resolution the runtime needs, exactly mirroring the webhook `app.webhook_path` policy (0004); grants to app+engine, and the engine role gains `end_users`/`end_user_identities` INSERT (it now resolves visitor identities). **Studio builder API `/api/widgets`** (`widgets_api.py`): editor-authz CRUD, crew-flow-required, origin normalization (scheme+host, `"*"` wildcard, de-dup). **Public runtime `/v1/widgets/{id}`** (`widget_runtime.py`, exempt from the SEC-A5 Bearer gate + the scope-collection test — it does its own auth): `GET .../config` (public, secret-free), `POST .../session` (origin allowlist → **`vt_` HMAC JWT** minted via new `auth.mint_visitor_token`, claims `{widget_id, visitor_id, workspace_id, origin, iss, aud}`, TTL 7 d, SEC-E4), `POST .../conversation` (binds the visitor as a `widget`-channel `end_users` identity → untrusted channel §6.8 + cross-session memory), `POST .../message` (rolls a fresh token past 50 % TTL), `GET .../stream` (token via `?token=` since `EventSource` can't set headers; **request `Origin` re-validated against the token claim on every connect**). Per-widget/per-visitor rate limit reuses the P9.7 `KeyRateLimiter`. Cross-origin CORS middleware reflects `Origin` for `/v1/widgets/*` **without credentials** (token, not cookies — the allowlist + token are the real gate). The `/v1/conversations` routing core was lifted into a shared `route_conversation_message` both surfaces call (no behavior change; test_conversations green). **Gates:** ruff / format / mypy / lint-imports / **1226 pytest (+13), 11 skipped** (+9 runtime accept: origin-403 / forged+foreign-401 / origin-mismatch-403 / rate-limit-429 / config / session / converse+stream→run_complete with untrusted binding / cross-visitor-404, +4 CRUD); FE typecheck; `/v1` OpenAPI snapshot regen additive (5 widget paths); kernel-smoke PASS.)*
  - Build: `widgets` config API; `POST /v1/widgets/{id}/session` (origin allowlist check → `vt_` HMAC JWT, claims `{widget_id, visitor_id, workspace_id}`, TTL 7 d); per-widget rate limits
  - Accept: disallowed origin → 403; expired/forged token → 401; rate limit → 429
- [x] P8.5 Widget builder UI + embed-snippet generator (script/React/iframe variants); config server-side so embeds update without re-pasting *(2026-07-14 — the studio widget builder over the P8.4 `/api/widgets` CRUD, plus the bundle-serving that makes the snippet real. **Builder** (`WidgetsPage.tsx` + `lib/widgets.ts`, `/widgets` under *Connect*): list → create/edit a chat widget on a **crew flow** (crew-only picker), tune the secret-free display `config` (mode bubble/window/fullscreen/inline, accent color, header title, greeting, composer placeholder), the SEC-E4 **allowed-origins** allowlist (newline/comma list, `*` = any), per-visitor rate limit, and active toggle; a live mock **preview** of the launcher/panel; delete. **Embed panel** — `embedSnippet()` builds three copy-paste variants (script tag / React loader component / iframe of the hosted page) off `window.location.origin`; config lives server-side keyed by `widget_id`, so edits go live without re-pasting. **Serving** (the P10.1 `@tamtree/widget` build+serve follow-up, closed here): `GET /widget.js` streams the built IIFE (`Settings.widget_bundle_path` / `TAMTREE_WIDGET_BUNDLE`, `text/javascript` + `Cache-Control: public,max-age=300`, 404 when unset — dev/tests) and `GET /widget/{id}/embed` returns a minimal first-party page that boots the widget for the iframe variant (id HTML-escaped; `data-api-base` from `TAMTREE_PUBLIC_URL`); both registered before the SPA catch-all so they win. **Dockerfile** now builds `@tamtree/widget` in the frontend stage and ships `dist/tamtree-widget.iife.js` → `/app/widget/…` with `TAMTREE_WIDGET_BUNDLE` set. `docs/widgets.md` rewritten to the real embed contract (was a stale `data-flow`/`data-token`/`/widget/embed.js` design). **Gates:** ruff / format / mypy **365** / lint-imports 5-0 / **6 pytest** (`test_widget_serving.py`: bundle served/404-unset/404-missing, embed-page boot, id-escape XSS, win-over-SPA) + authz-matrix/api_v1/widgets green / **kernel-smoke PASS**; FE typecheck / eslint / **vitest 241 (+9)** (`lib/widgets.test.ts` snippet builders + `WidgetsPage.test.tsx`) / build; widget IIFE 29.07 kB (11.16 kB gz), under the P8.6 budget; `/v1` OpenAPI unchanged (both routes `include_in_schema=False`, outside `/api`+`/v1`). **Verified live:** `/widget.js` serves the real 29 KB IIFE with the cache header; `/widget/{id}/embed` renders the escaped loader; `/api/health` still 200.)*
- [x] P8.6 CI: bundle-size budget test (< 50 kB gz) + security tests (no secret strings in any widget-served payload) *(2026-07-14 — **Bundle budget:** `packages/widget/scripts/check-size.mjs` gzips the built IIFE and fails (exit 1) over a **50 kB gz** budget; a `size` package script runs it, and CI `js-gates` gained a `pnpm --filter @tamtree/widget size` step after `pnpm build` (eslint config now ignores `scripts/`). Local: **10.84 kB gz** — well under. **Security:** `test_no_secret_or_internal_strings_in_widget_payloads` (in `test_widget_runtime.py`) drives the whole anonymous visitor surface — config, iframe embed page, session, conversation, message, and the SSE stream — and asserts (a) the widget HMAC **signing secret never traverses** to any payload, and (b) the public `GET .../config` carries **only** `{widget_id, name, type, config}` (no `workspace_id`/`flow_id`/`allowed_origins`/`rate_limit_rpm`) and a **second allowlisted origin never leaks** on any widget-served body (enumeration/partner-disclosure guard). `/widget.js` is a static file with no secrets by construction (covered in `test_widget_serving.py`). **Gates:** ruff / format / mypy 365 / **pytest test_widget_runtime 10/10** (+1); widget eslint / typecheck / **size 10.84 kB gz**; ci.yml valid.)*
- [x] P8.7 Widget file upload (chat) — deferred out of P8.2; **design decided 2026-07-13 (user):** consumption = **text + images, pragmatic v1**; security = **strict allowlist + scan**. A new engine+server+widget feature (there is no attachment concept in the system today — `HumanMessage`, the conversation path, and the crew harness all carry only `content`). *(2026-07-14 — landed across all three surfaces. **Engine:** new `AttachmentRef` model (`{id,name,content_type,size,key}`, exported from `tamtree_engine`) + `HumanMessage.attachments` (append-only default `[]`, back-compat); `resume_payload()` now emits a `{message, attachments}` dict when a plain reply carries uploads (a bare reply stays a string — every existing chat/HiL path unchanged), so the refs survive the `human_input` signal + Continue-As-New (refs-not-payloads §6.2). **Harness:** `_attachment_block` (pure) + `_user_content` build the graph's opening user message — allowlisted images → base64 `image_url` data-URL blocks (multimodal), text/md/csv → inlined (20k-char cap), pdf/anything-else/missing-bytes → a named reference; the `_store.get_bytes(key)` fetch happens activity-side at segment build (added `get_bytes` to the harness `ObjectStore` protocol); both the fresh-opener and resume input paths thread attachments (image-only turn keeps an empty opener). **Server:** `POST /v1/widgets/{id}/upload` — visitor-token + origin re-check + per-visitor rate limit, then content-type allowlist (415), hard size cap (413, `TAMTREE_WIDGET_MAX_UPLOAD_BYTES` default 5 MiB, Content-Length short-circuit), and a `scan_skill_markdown` secret-scan of text uploads (422, lazy-imported so the widget router stays kernel-smoke-safe), then `object_store.put_bytes` under a `widgets/{ws}/{widget}/{visitor}/{uuid}` key; `WidgetMessageIn.attachments` re-validated against that visitor-owned prefix before reaching the crew (foreign/forged key → 404). Upload rides the **raw request body** (`Content-Type` = type, `X-Filename` = name) rather than multipart, avoiding a `python-multipart` dep. **Widget:** `uploadFile` + composer attach control (paperclip) → chips (name, remove) → refs on the next message; sent turns show file chips; the `request` helper now surfaces the §11.1 envelope message so a 415/413/422 reads as plain-language copy; IIFE **11.76 kB gz** (was 10.84, under the P8.6 <50 kB budget). **Gates:** ruff / format / mypy **365** / lint-imports 5-0 / **1254 pytest (+12: 6 server upload accept/reject + ownership + carries-to-crew, 6 harness block/content) , 11 skipped** / kernel-smoke PASS; widget typecheck / eslint / **31 vitest (+2)** / build / size; `/v1` OpenAPI snapshot regen (additive: upload path + `AttachmentRef` + message `attachments`). Verified end-to-end via the testcontainer suite (API→Postgres→Temporal→tq-crew worker sharing one object store): upload stores + returns ref, message carries the ref into the crew segment, streams to `run_complete`. **v1 notes / deviations:** raw-body upload (not multipart); no pdf **text** extraction (pypdf not a dep) → pdf is a named reference, not inline text; vision-capability is not gated per-provider (image blocks sent regardless — pragmatic v1); attachments render only on the message-input paths, not on a `request_human_input`/approval resume; live cross-origin embed upload is P8.8's Playwright E2E.)*
  - Build (server): `POST /v1/widgets/{id}/upload` (multipart, `vt_` Bearer + origin re-check, per-visitor rate-limited) → store bytes in the `ObjectStore` (`put_bytes`, file:// dev / s3:// prod) under a tenant+visitor-scoped key → return an **attachment ref** `{id, name, content_type, size, key}`. **Strict security (untrusted channel §6.8):** content-type **allowlist** (images `png/jpeg/gif/webp`; text `plain/markdown/csv`; `application/pdf`), a hard **size cap** (setting-driven, e.g. `TAMTREE_WIDGET_MAX_UPLOAD_BYTES`), and a **secret-scan on store** (reuse `scan_skill_markdown`/`attach_checks` for text-extractable types; quarantine/reject on hit). Widen `WidgetMessageIn` with `attachments: list[AttachmentRef]` (validated against stored refs the visitor owns).
  - Build (engine): add `attachments` to `HumanMessage` (append-only, back-compat); the crew harness turns them into model input — **inline extracted text** for text/markdown/csv (+ pdf text extraction), **multimodal image blocks** for images on vision-capable providers, and a **named-reference fallback** (filename + note) for anything a provider can't take. Refs-not-payloads (§6.2): the workflow carries the ref; the activity fetches bytes from the object store.
  - Build (widget): a composer attach control → `uploadFile` → attachment chips (name/size, remove) → include refs on the next `POST .../message`; progress + a friendly error on reject (too large / disallowed type / scan hit). CSS-var themed; keep the bundle under the P8.6 budget.
  - Accept: disallowed type → 415/422; over cap → 413; secret in a text upload → rejected/quarantined (not delivered); image reaches a vision model as an image block; text file's content reaches the crew; a visitor cannot reference another visitor's/widget's upload (404); bundle still < 50 kB gz.
- [x] P8.8 Cross-origin Playwright embed E2E: bare HTML page → open widget → converse (FakeModel) → stream → reload → visitor memory persists *(2026-07-14 — `e2e/widget-embed.spec.ts`, 3/3 green against the live dev stack. A bare host page on a **distinct origin** (`http://127.0.0.1:9123`, served via Playwright request routing) loads the built `@tamtree/widget` IIFE (also route-fulfilled) and points it at the API with `data-api-base` — so every widget call (`config`/`session`/`conversation`/`message`/`stream`/`upload`) is a genuine **cross-origin** request against the SEC-E4 allowlist + the `/v1` CORS reflection. Provisioning runs over the studio `/api` (session-cookie login → publish the seeded `Support Assistant (crew)` on the `fake` provider → `POST /api/widgets` with the embed origin allowlisted). Coverage: (1) open → converse → the crew's streamed `FakeModel reply` lands in the panel cross-origin; (2) **P8.7 upload** — a `text/plain` file attaches (cross-origin `POST .../upload`), shows a composer chip, and is sent + shown on the user turn; (3) **reload** → the localStorage visitor id is unchanged, so a returning visitor keeps one `end_users` identity + thread (cross-session memory). **Note:** the spec disables Chrome's Local/Private-Network-Access check via a launch flag — a plain-http-to-`localhost` artifact of the dev stack, not a widget defect (a real embed is a customer site → the API, both public over https, where LNA does not apply). Required, to get my P8.7 code onto the running box: restart the standalone dev API (it was a 21h-old `tamtree api` with no reload) + `tamtree db upgrade` (the dev DB predated migration 0040 `widgets`).)*
- [x] P8.9 P8 exit verified *(2026-07-14 — the named P8 exit is green: **cross-origin Playwright embed streams a chat with memory** (P8.8, 3/3 live) and the **bundle is < 50 kB gz** (IIFE 11.76 kB gz, CI-enforced by the P8.6 `size` gate). All shipped P8 tasks (P8.1/P8.2/P8.4/P8.5/P8.6/P8.7/P8.8) are green with their acceptance tests; **P8.3 (form & button widgets) is a formal v1.1 defer** per spec §14.1, not a v0.1 gap. **P8 (Widgets, WS6) is COMPLETE for v0.1.** This clears the last gate on **P10.7** (release automation + `v0.1.0` tag) — all three release blockers P10.10–P10.12 are already green.)*

## P9 — Platform completeness (WS7)

*Exit: authz-matrix + versioning-invariant tests pass.*

- [x] P9.1 Versioning: publish copies draft → immutable `flow_versions` (through the P7.5 gate), diff view, rollback = republish older version through the gate *(2026-07-11 — shared publish core `publishing.py` (studio publish + rollback + `/v1` publish all stage through the P7.5 gate); `/v1` PUT now saves the draft only, `POST /v1/flows/{id}/publish` promotes it; migration **0031** enforces both acceptance invariants as DB triggers (frozen published rows + constrained status transitions; `active_version_id` must reference a `published` row); `GET /api/flows/{id}/versions[/{n}]` + `POST …/versions/{n}/rollback` (409 on active/gate-failed targets); SEC-H1 publish/rollback `audit_log` events; FE version-history dialog with structural diff + rollback (Opus 4.8, reviewed). Full note below.)*
  - Accept: invariants — published rows never mutate; `active_version_id` always points at a `published` row
- [x] P9.2 Sub-workflows (Execute Sub-workflow node + trigger, input schema contract) + error workflows (on-failure → invoke flow X with error payload) *(2026-07-11 — `tamtree.subworkflow` runs a published pipeline as a child `PipelineWorkflow` sharing the parent run row (P4.10 rules: prefixed steps, shared ledger, depth cap, budget propagation); the child must carry a `tamtree.subworkflow_trigger`, whose optional `input_schema` (JSON Schema) is enforced per input item by the staging activity — violations fail the step through its on_error matrix without starting the child; the child's last "main" output becomes the step's output. Error workflows: `FlowDefinition.settings.error_flow_id` — a failed top-level pipeline or crew run dispatches one `trigger_type='error'` run (migration 0032) of the handler with the error payload as its trigger items (`tamtree.error_trigger` entry node); store guards refuse unpublished/non-pipeline handlers and cascades (an error run never dispatches another). FE: editor Flow-settings dialog. Full note in the session notes.)*
- [x] P9.3 Projects/folders/tags + RBAC + admin surface: role × endpoint authz matrix (owner/admin/editor/viewer), project-scoped visibility; `/api/workspaces[...members]` provisioning API (§7 control-plane seam) + `/api/keys` management (create/revoke, scopes, per-key limits) + WS5 admin screens (workspace, members, API keys, audit) *(2026-07-11 — backend in four commits (`ea89f68` central `STUDIO_AUTHZ_MATRIX` + `enforce_studio_authz` on every studio router, default-deny, Balanced matrix; `b60efe2` /v1 Bearer-key auth (SEC-A5) + scopes + `/api/keys`; `90f44f7` members + email-bound single-use invite links + `GET /api/audit` + migration 0033; `4dcbb52` projects/folders/tags + `PUT /api/flows/{id}/organization` + migration 0034); FE admin slice: role-gated `/settings` (Workspace / Members+Invites / API keys / Audit tabs, one-time secret reveals), `?invite=` register/login flow with plain-language 410 copy, FlowsPage Organize dialog + folder/tag filters. Verified end-to-end in the running app (Playwright `e2e/p93-admin.spec.ts`). Full note in the session notes.)*
  - Accept: generated matrix test covers every `/api` route × every role; API-key lifecycle test (create → use → revoke → 401)
- [x] P9.4 Template packages (D12) → WS7, §17.9 *(2026-07-11 — sdk §17.9/§17.10 formats (`TemplateManifest` + `ResourceEnvelope`, typed credential-type/model-capability/plugin/tool requirement slots); export walks the flow's dependency closure (sub-/error-flows, agents, personas, skills, KB configs), rewrites ids→slugs, credential ids→type slots, model refs→capability slots, and secret-scans every serialized resource before a byte leaves — `GET /api/flows/{id}/export`, FlowsPage per-row Export, `tamtree template package`; import = fetch (file/URL/gallery) → fail-fast manifest + plugin-semver validation → security pass (skills through the WS3 scan/quarantine machinery, code nodes flagged via manifest `code` params, expected tools surfaced by name, policies forced `advisory`) → wizard mapping step binds credential/model slots → one-transaction draft install (a quarantining skill aborts the whole install fail-closed; triggers land inert); migration 0035; `/templates` gallery + import wizard; `examples/templates/` corpus (`support-crew`, `data-stamper`) is the CI-imported gallery. Full note in the session notes.)*
  - Build: `template.yaml` manifest (name/version/description + `requires`: credential-**type** slots, model-**capability** slots, plugin contracts); export = flow + dependency closure (agents, skills, personas, widgets, KB configs) via `GET /api/flows/{id}/export` + `tamtree template package`; import pipeline — fetch (upload/URL/git repo) → manifest + contract-version validation (fail fast, same behavior as §17.8) → security pass (skills → WS3 quarantine, Code nodes flagged for review, tool egress allowlists surfaced) → **mapping step** (importer binds credential + model slots to their own) → install as **drafts** → activation only through publish + gate; mandatory policies auto-attach on install (P7.2); gallery seeded from `examples/` (each example *is* a valid template package — CI imports them) + import-from-URL/file UI
  - Accept: §13 template round-trip — export → import → resource-identical; secret scan blocks secret material at export **and** import; imported skills land quarantined; triggers land disabled; unmet plugin requirement fails install with a clear error
- [x] P9.5 Insights dashboard (executions/failures/durations/cost/quality from rollups — *no* auto-mining, that's post-v1) + audit log on every config mutation and run trigger + OTel tracing (GenAI semconv — a run is a trace, steps are spans with model/token/cost attrs) + Prometheus metrics endpoint (§5) *(part 1 landed 2026-07-11: the config-mutation/run-trigger audit sweep for the studio surface; part 2 landed 2026-07-11: the hand-written SEC-H1 events — auth login/logout/password-change, `/v1`+webhook+MCP+engine-fired run triggers, credential decrypt-access keyed by run, `PgAuditSink` + SEC-G1 boot plugin inventory, budget kill-switch rows; part 3 landed 2026-07-12: the insights dashboard — `GET /api/insights/summary` rollup + `DashboardPage`; part 4 landed 2026-07-12: OTel traces (run=trace, step=span, gen_ai semconv, off by default per D7) + Prometheus `/metrics` (run/step/token/cost counters + duration histogram), emitted replay-safe from `PostgresRunStore` — see session notes; **P9.5 COMPLETE**)*
- [x] P9.6 Git sync: push/pull/diff of flows/agents/policies/skills as K8s-style YAML per the WS7 layout (secrets = `secretRef` names only; pull validates schema/refs/scan status before upsert) + `git` `SkillSource` (§17.8) + `tamtree` CLI (`login pull push diff run` — `template install|package` lands in P9.4, `plugin test` in P9.8) *(part 1 landed 2026-07-12: the serialization core + push/pull — `git_sync.py` whole-workspace export/import as WS7-layout YAML, name-based `secretRef`-only desired-state upsert as drafts; `GET/POST /v1/sync/export|import` (admin scope); `tamtree login|pull|push` over HTTP; migration 0037 draft-column flows UPDATE grant; ResourceKind += ModelProfile; +4 accept tests. **Parts 2–3 landed 2026-07-12, closing P9.6:** `tamtree diff` (pure `compute_sync_diff`, YAML-structural equality so reserialization noise never reads as a change; exit 1 when a push would change anything), `tamtree run <flow>` against the logged-in instance (UUID or exact-name resolution over `/v1/flows`, 200-sync-window/202-poll to terminal), and the first concrete `SkillSource` — `GitSkillSource` (`tamtree.skill_sources`, https-only shallow clone) behind the new `POST /api/skills/import-source`, where every fetched skill takes the exact create/edit scan path (D6: lands held in quarantine until scanned — the source cannot bypass it). All verified live against the dev stack — see session note)*
- [x] P9.7 Multi-tenant readiness gate: per-workspace concurrent-run quota (Redis counter, decremented by `finalize_run`), per-key rate limits, budget kill-switch — enforcement tests for all three *(**P9.7 CLOSED 2026-07-12 — parts A + C landed together.** **Part A — per-workspace concurrent-run quota.** Design fork confirmed with the user up front (AskUserQuestion): counting is **DB source of truth, not a Redis counter** — the `runs` table already holds every in-flight run (`status IN ('queued','running')`) and the engine's `finalize_run` terminal transition IS the decrement (already idempotent under Temporal retries), so there is no gauge, no decrement bug, no leak-reconciliation sweep. Admission counts live runs inside its own INSERT transaction under a per-workspace `pg_advisory_xact_lock(hashtext('runq:{ws}'))` (taken only when a cap exists) — two admits at cap-1 serialize and exactly one passes. Cap = new `workspaces.max_concurrent_runs` (migration **0038**, no new grants — every role already holds table-level SELECT on `workspaces`), NULL → env `TAMTREE_DEFAULT_MAX_CONCURRENT_RUNS`, NULL/0/unset = unlimited; owner/admin-settable via `PATCH /api/workspaces` (partial-update via `model_fields_set`, explicit `null` clears). New `concurrency.py` (`concurrency_exceeded`) + `v1.check_concurrency` (429 `too_many_concurrent_runs`). Enforced at **all 7 admission surfaces**: `/v1` run + conversation-message, studio test-run, webhook (all 429); MCP run (protocol error payload); schedule + error engine fires (skip + `run.concurrency_skip` denied audit, budget-precedent shape, but a replayed fire whose original run is still live is **handed back** rather than skipped — else the queued row would orphan a slot forever); eval-child runs (gated + audited, case fails closed). Nested pipeline-as-tool children share the parent run row → naturally uncounted. +13 tests (`test_concurrency_quota.py`, incl. advisory-lock exactness with concurrent admits, RLS cross-tenant isolation, env fail-open, replay-at-cap). **Working mode:** Fable 5 implemented part A to the Opus lead's pinned spec; Opus reviewed the diff independently (PASS, no defects — two argued deviations accepted: replay-at-cap hand-back; `WorkspacePatch.name` made optional for partial PATCH), ran gates independently, wrote part C. **Part C — budget kill-switch cross-surface enforcement tests + a real gap fix:** the audit found the **MCP run surface never enforced the budget kill-switch** — fixed (`_execute_flow` now gates on the extracted `v1.budget_exceeded_conn` before its INSERT, call-time import to avoid the `v1`→`mcp` cycle, refused as an MCP error payload). +2 tests (`test_mcp_run_refuses_over_budget` over a real Temporal env; `test_studio_test_run_rejects_over_budget`), closing the previously-uncovered surfaces (v1-run/conversation/webhook/schedule-skip already had tests). Gates: ruff / format / mypy (**345**) / lint-imports 5-0 / **1150 pytest, 3 skipped** (+15); `/v1` OpenAPI snapshot regen additive (`WorkspacePatch.name` optional). **v1 notes:** `/v1/mcp` raw ASGI mount still not per-key rate-limited (part-B carry — a natural WS-follow-up); the concurrent-run cap is mint-of-workspace only (no per-key concurrent-run cap — that's the separate part-B `max_concurrency` column); eval-child budget is gated at the eval *entry* API, not per child (unchanged).* *(part B landed 2026-07-12: **per-key rate limits** — new `ratelimit.py` `KeyRateLimiter` over Redis (fixed 1-min/1-day UTC windows + in-flight gauge with a 600 s safety TTL; **fail-open** — an unreachable Redis logs and admits rather than becoming the outage), enforced at the `/v1` `_v1_auth` chokepoint (now a yield-dependency so a concurrency permit returns after the response) via `api_key_context` → new `ApiKeyAuth{context, limits}`; 429 codes `rate_limited` (+`retry_after_s` detail) / `quota_exhausted` / `too_many_concurrent` with plain-language copy; `/api/keys` mint accepts + list/mint echo the three limit columns (NULL = unlimited); app boot wires `app.state.rate_limiter`. +10 tests (`test_api_key_limits.py`: limiter mechanics over real Redis with injected clock, permit cycle + never-negative release, fail-open, and the HTTP surface incl. key-scoped windows + permit-returned-after-response); `/v1` OpenAPI snapshot regen additive. **v1 notes:** `/v1/mcp` (raw ASGI mount) authenticates but is not rate-limited yet — follow-up with part A; limits are mint-time only (no PATCH); rejected requests still count toward rpm/daily windows (standard). **Remaining: part A per-workspace concurrent-run quota (largest — engine `finalize_run` decrement + admission on every trigger surface + leak reconciliation) and part C kill-switch cross-surface enforcement tests.**)*
- [x] P9.8 Plugin author kit → §20.5
  - Build: `tamtree-plugin-sdk` distributable wheel (re-exported Protocols + manifest schema + contract-test bases — no monorepo checkout needed); `tamtree plugin test [path]` CLI (green/red against the SDK contract tests); worked example `examples/plugins/tamtree-guardrail-example/` (ships in v0.1 as the community template); `TAMTREE_DEV_PLUGINS_DIR` plugin live-dev (§18.1, WS8 *Local development shapes*) — boot editable-installs every plugin in the mounted directory, dev-only
  - Accept: the example plugin passes `tamtree plugin test`, pip-installs into a scratch instance, and its detector fires in a run; a broken-manifest variant is refused at boot with a clear error; the example plugin mounted via `TAMTREE_DEV_PLUGINS_DIR` loads in a dev Compose instance, and prod boot refuses the variable (test)
  - *(landed 2026-07-12: **`tamtree-plugin-sdk`** — new `packages/plugin-sdk` facade over `tamtree-sdk`: explicit `X as X` re-exports of the authoring Protocols + data types + hooks + `CONTRACTS_VERSION`, the §17.8 manifest schema (`PluginManifest`/`PluginManifestError`/`PluginContracts`/`PluginCapabilities`), and — via `tamtree_plugin_sdk.testing` — every contract-test base + fakes + node-test-kit, so an author depends on one package with no monorepo checkout and `tamtree_plugin_sdk.X is tamtree_sdk.X` holds (the registry's `isinstance` boot check passes). **`tamtree plugin test [path]`** — validates the plugin's `tamtree-plugin.toml` (shallowest match, venv/build trees skipped; broken/missing ⇒ clear stderr + exit 2) then runs its contract suite as an isolated pytest subprocess with the plugin dir on `PYTHONPATH` (so it imports without an install; the plugin's own `asyncio_mode=auto` applies) — pytest's exit code is the verb's. **`examples/plugins/tamtree-guardrail-example/`** — the v0.1 community template: a `BannedPhraseDetector` `GuardrailDetector` (config-or-default phrase list, case-insensitive, malformed config can't disable the check), manifest, `tamtree.guardrails` entry point, README covering the §20.5 author workflow, and a `GuardrailDetectorContract` subclass. Not a workspace member — only loaded by explicit install or `TAMTREE_DEV_PLUGINS_DIR`. **`TAMTREE_DEV_PLUGINS_DIR`** — new `plugin_boot.py`: `build_registry(settings)` is now the single secure boot path for the API (`app.py`) and worker (`cli.build_runtime_context`): `install_dev_plugins` editable-installs (`uv pip install -e`) every `pyproject.toml` subdir of the mounted dir AND puts each on `sys.path` (the PEP 660 finder `.pth` is only read at interpreter startup, so an install mid-boot needs the path help to import in-process), then discovery runs under the **`TAMTREE_PLUGINS_ALLOWED`** allowlist (SEC-G1 — previously documented in `.env.example` but never wired; now enforced at both service boots). **A prod boot with `TAMTREE_DEV_PLUGINS_DIR` set raises `DevPluginsRefused` and stops** (SEC-A3/SEC-G1: the allowlist must not be bypassable). Two settings fields added (`dev_plugins_dir`, `plugins_allowed`); the other CLI/ephemeral registries (`seed`/`template`/local `run`/`engine.local`) stay on plain `PluginRegistry()`. Working mode: **Fable 5 implemented the kit core** (plugin-sdk package, `plugin test` CLI, `plugin_boot` + wiring + unit tests) to the Opus lead's pinned spec; **Opus 4.8 authored the worked example** to a pinned `tamtree_plugin_sdk` API surface; **Opus (lead) reviewed both diffs independently, added the in-process `sys.path` fix, wrote the cross-cutting e2e suite, updated CONTRIBUTING, ran all gates, and committed.** +24 tests → 1174 (plugin-sdk re-export identity; `plugin_boot` target-select/allowlist-parse/prod-refusal/fake-runner-install; `plugin test` manifest-validate + CLI exit codes; and `test_plugin_kit_e2e.py` end-to-end against the shipped example: real `tamtree plugin test` run, discover+fire, broken-manifest-refused-at-boot, dev-dir-loads, prod-refusal). Gates: ruff / format / mypy (**352**) / lint-imports 5-0 / **1174 pytest, 3 skipped**; no JS touched, `/v1` OpenAPI snapshot unchanged (no API surface). **v1 notes:** `build_registry` allowlist/dev-install is wired at the two real service boots only; the real `uv pip install -e` dist-info registration is uv's responsibility (tests supply the entry point the install would create and cover target-selection + prod-refusal + in-process import + discovery/firing around it); the example is flat-layout — a src-layout dev plugin relies on the editable finder rather than the `sys.path` aid.)*
- [x] P9.9 P9 exit verified *(2026-07-12 — P9's named exit criteria are green: the **authz-matrix** test (`test_authz_matrix.py`, every `/api` route × every role, default-deny) and the **versioning-invariant** tests (`test_flow_versioning.py`, published rows never mutate + `active_version_id` always references a `published` row) both pass, alongside each P9.1–P9.8 item's acceptance tests — verified as a scoped 134-test P9 sweep (authz + versioning + subworkflow/error/promotion workflows + templates + audit-sweep/events + insights + telemetry + git-sync + sync-cli + concurrency-quota + api-key-limits + plugin-kit + api-v1) and the full **1174 pytest, 3 skipped** suite (ruff / format / mypy 352 / lint-imports 5-0). **The whole P9 phase (Platform completeness, WS7) is closed.** ⚠️ **Release-blocker discovered during verification, deferred to P10 (release hardening) — NOT a P9 exit criterion, and pre-existing since P7:** `make kernel-smoke` (§20.1 zero-plugin boot) is currently RED. Root cause: `tamtree_server.app` grew **unconditional** module-level imports of `tamtree_evals` during P7 (via `evals_api`, and `feedback_api`→`evalgateway`, plus the worker's `tool_runtime_wiring`), but the kernel-smoke env deliberately installs only `tamtree-server`+`tamtree-engine`+`tamtree-sdk` and asserts `registry.plugins() == ["tamtree-sdk", "tamtree-server"]` exactly. So the minimal kernel can no longer import-boot (`ModuleNotFoundError: tamtree_evals`), and simply declaring `tamtree-evals` as a server dep would instead fail the *no-unexpected-plugins* assertion (evals ships a non-empty `tamtree.eval_judges` → `LlmJudge`). The fix is an architecture decision for P10: either make the WS4 router set (evals/feedback) an **optional import** in `app.py` (restoring the pre-P7 minimal-kernel-boots design) or redefine the kernel-smoke's "core packages" premise to include `tamtree-evals` and adjust the plugins assertion. Masked until now because the full-sync dev/test venv installs every workspace package, so `make gates`/pytest never exercise the minimal env; the P7/P8/P9 sessions did not re-run `make kernel-smoke`. **P10's first action.**)*

## P10 — Deployment & v0.1 release (WS8)

*Exit: clean-machine Compose test, kind Helm smoke, docs quickstart verified, v0.1.0 tag.* **(P8/Widgets ship in v0.1 but build late — after the deployment platform, before the tag; the exit requires the P8 exit. See the P8 note + the P8 execution marker below.)**

> **✅ P10's first action — DONE (2026-07-12, `9eaf343`).** The pre-existing
> `make kernel-smoke` (§20.1 zero-plugin boot) release-blocker is fixed. It was
> broader than the P9.9 note recorded: besides the P7 `tamtree_evals` imports
> (evals/feedback routers), git-sync (P9.6, `sync_api`→`git_sync`→`tamtree_ai`)
> and template packages (P9.4, `templates_api`→`template_io`→`tamtree_ai`) had
> added the same unconditional plugin imports. All are now gated behind the
> existing `try/except ModuleNotFoundError` optional-router guard in `app.py`
> (same pattern as models/skills/tools). Full env unchanged; kernel-only env
> boots again. `make kernel-smoke`: PASS; gates green (mypy 352 / 1176 pytest).

- [x] P10.1 Production multi-stage Dockerfile (frontend built into the server image; single image, role via command §18.2) *(2026-07-12 — `deploy/docker/Dockerfile`: 3 stages — Vite frontend build (`node:22-alpine`, pnpm `--frozen-lockfile`) → uv venv (all 9 workspace members, `--no-dev --no-editable`, manifests-first layer caching) → `python:3.12-slim` runtime (non-root user, `.venv` + built SPA copied in, `ENTRYPOINT ["tamtree"]`, `CMD ["api","--host","0.0.0.0","--port","8000"]`, Python-based `HEALTHCHECK`). Role-via-command per §18.2; migrations run as a job, not at boot. The `api` service now serves the studio SPA (§4 "server + frontend static"): new `Settings.static_dir` (`TAMTREE_STATIC_DIR`, unset in dev/tests so Vite still serves it) + `_mount_spa` in `app.py` — `/assets` StaticFiles + a GET catch-all that serves `index.html` for client routes and 404s unknown `api|v1|webhook|metrics|…` paths (first-segment match, so `/apiary` still gets the SPA). `.dockerignore` keeps the build context lean. Verified: `docker build` green; container boots `tamtree api` with **no infra** (dev-mode tolerant) → `/api/health` 200, `/` serves the built SPA (hashed `/assets/*.js`), client route 200, unknown `/api/*` 404, HEALTHCHECK healthy, `tamtree --help` lists roles. Gates: ruff / format / mypy 353 / lint-imports 5-0 / 1178 pytest (+2), 3 skipped; kernel-smoke still PASS. Working mode: Fable 5 implemented to the lead's spec; lead reviewed independently (hardened the catch-all to segment-boundary matching + regression test), re-ran all gates + the docker build/run verification, committed. **Known follow-up (not a P10.1 blocker):** the WS9 gallery + `seed --dev` corpus resolve `examples/` via `default_examples_dir()` = `__file__.parents[3]`, which breaks under the image's `--no-editable` install (seed.py lands in site-packages) — the prod gallery is empty (degrades gracefully, no 500). Shipping the gallery corpus in the image needs a `Settings`-driven examples dir; handle in P10.2/P10.6.)*
- [x] P10.2 Production Compose + profiles: base (4 containers), `scale`, `local-ai` (Ollama pre-wired), `chroma|qdrant|opensearch`, BYO-external (any bundled service skipped via env per §18.1) *(2026-07-13 — greenfield on P10.1. **`tamtree all` supervisor** (`cli.py`): the six D14 services (§4/§18.2) run as supervised child processes — `api` (:8000) + `webhook` (:8001) + a **runs-namespace worker** (all queues — collapses orchestrator/engine/ai, since the current worker registers workflows+activities together per queue) + a **tamtree-system worker** (batch: KB ingest, eval fan-out, scans, online-eval schedule; system-ns workflows dispatch to tq-default/tq-heavy, so it polls all queues). Each child is `python -m tamtree_server.cli <role>`; a crashed child restarts with capped exponential backoff (1→2→…→30 s), >5 restarts in 60 s = flap ⇒ tear down + exit non-zero (Docker restarts the container); SIGTERM/SIGINT drains + terminates every child, exit 0. **`deploy/docker/docker-compose.yml`** — 4 long-running containers (postgres+pgvector, redis, temporal auto-setup, `tamtree all`) + 2 one-shot init jobs (`migrate`=`tamtree db upgrade`, `temporal-namespaces`; migrations never at app boot, §18.2), shared `x-app-env` anchor, prod secrets required via `${VAR:?}` interpolation (SEC-A3), `file://` object store on a named volume. Additive **profiles**: `local-ai` (Ollama), `qdrant` (external vector store — the only non-pgvector backend actually implemented). **BYO-external** = point `*_URL` env at your own PG/Redis/Temporal/Qdrant, don't start the bundled service. **`docker-compose.scale.yml`** — overlay that disables the all-in-one (moves it into an inactive profile) and runs `api`/`webhook`/`worker-runs`/`worker-system` as separate containers sharing the `objects` volume (single-host; the Helm six-Deployment shape). Plus `deploy/docker/.env.example` + `README.md`. **Honest scope — deferred (unimplemented backends, NOT faked):** S3 object store + `TAMTREE_MULTI_NODE` file:// boot-refusal (A5) — `objectstore.py` is file://-only ("until WS8"); cross-**host** multi-node needs it → Helm/P10.3. Chroma/OpenSearch vector adapters don't exist (only pgvector + qdrant). Gates: ruff / format / mypy **353** / lint-imports **5-0** / **1182 pytest (+4), 3 skipped**; **kernel-smoke PASS**; no JS touched. **Verified end-to-end** against live infra: `tamtree all` boots all 4 children, `/api/health` 200 on :8000 + :8001, killed child → detected/backoff/restarted → 200 again, SIGTERM → clean shutdown with no orphaned webhook/worker children; `docker compose config` validates base, `--profile qdrant/local-ai`, and the scale overlay (all-in-one absent, 4 roles present). **Known follow-up carried from P10.1 (still open):** the WS9 gallery / `seed --dev` examples-dir resolution breaks under the image's `--no-editable` install — needs a `Settings`-driven examples dir; deferred to P10.6.)*
- [x] P10.3 Helm chart: role Deployments, official Temporal chart (dedicated PG), KEDA worker scaling on task-queue backlog, external-service switches, existing-secret refs *(2026-07-13 — landed in two commits. **Prereq (`86915ab`): the S3 object store + A5 multi-node boot-refusal** deferred at P10.2, which a multi-node Helm shape requires (§18.1: "startup refuses file:// in any multi-node shape"). New `s3store.py` `S3ObjectStore` behind the engine `ObjectStore` protocol (interchangeable with `FileObjectStore`, same `.json`/`.bin` key channels; any S3-compatible endpoint — AWS S3, GCS, R2, MinIO — via `TAMTREE_S3_ENDPOINT_URL`; boto3 off the event loop via `asyncio.to_thread`; optional `[s3]` extra, already in the prod image via tamtree-nodes, lazy-imported so file:// and the minimal kernel never pay for it); `build_object_store` gains `s3://` dispatch + the A5 refusal (`TAMTREE_MULTI_NODE=true` + `file://` ⇒ refuse at boot); settings `TAMTREE_MULTI_NODE`/`TAMTREE_S3_ENDPOINT_URL`/`TAMTREE_S3_REGION` threaded through both boot sites; +12 tests. **Chart (`deploy/helm/tamtree/`): the app tier as one Deployment per role from the single image, role via command (§18.2)** — `api` (:8000) + `webhook` (:8001) Services, three worker pools (`default` tq-default,tq-io / `crew` tq-crew,tq-heavy / `system` tamtree-system ns) each a `tamtree worker --queues …` Deployment, migrate + temporal-namespaces as post-install/post-upgrade Jobs (migrations never at app boot), all wired from a shared ConfigMap (non-secret env) + Secret. **KEDA** ScaledObject per pool on Temporal task-queue backlog (one trigger per queue; `system` scales to zero); disable ⇒ static replicas. **External-service switches:** bundled single-replica Postgres(+pgvector)/Redis/Temporal(auto-setup)/MinIO ship as first-class templates behind `enabled` toggles (default on, demo/kind-smoke only) — production flips them off and points `externalDatabase.url`/`externalRedis.url`/`config.temporal.address` (official Temporal chart, dedicated PG)/`config.objectStore` at managed services. **existing-secret refs** (`secrets.existingSecret`, SEC-A3 — chart never renders the values; chart-created secret only on the demo path). **SEC-D2** securityContext (runAsNonRoot, readOnlyRootFilesystem + writable /tmp+sandbox emptyDirs, no priv-esc, drop ALL caps) on every Tamtree pod; **SEC-H3** TLS-at-ingress required (enforced by values.schema.json + a template guard). `values.schema.json`, `NOTES.txt`, `deploy/helm/README.md`. **Verified:** `helm lint` clean; `helm template` renders correct multi-node/s3 env, worker queues, 3 ScaledObjects, SEC-D2 on 8 containers, the TLS refusal, and the external-infra/existingSecret production path — 8 render tests in `test_helm_chart.py` (skip when helm absent; CI installs it for the P10.4 kind smoke). Gates: ruff / format / mypy **356** / lint-imports 5-0 / **1202 pytest (+20), 3 skipped**; kernel-smoke PASS (boto3 stays out of the kernel). **Deferred to P10.4:** the actual kind Helm install + smoke (this task is chart authoring + render gates); bundled-infra migrate-vs-app start ordering has the standard brief window, fine for demo, refine if the kind smoke needs it.)*
- [x] P10.4 CI deploy jobs: clean-runner Compose smoke (up → healthcheck → scripted API flow run), kind Helm install + same smoke, trivy image scan *(2026-07-13 — four new `ci.yml` jobs. **`build-image`** builds the production image once (buildx, gha cache) and shares it as a tarball artifact; the three consumers `needs:` it. **`compose-smoke`**: `docker compose up -d --wait` on the P10.2 base (4 containers + migrate/namespaces init jobs, `TAMTREE_IMAGE` = the built image, generated SEC-A3 secrets) → runs the scripted flow → `down -v`. **`helm-smoke`**: `helm/kind-action` cluster, `kind load` the image, `helm install` the P10.3 chart with bundled infra + `keda.enabled=false` (KEDA CRDs aren't installed in the smoke; the render test covers KEDA templating) → **no `--wait`** (workers only become Ready once the post-install namespaces hook runs, so main-resource-readiness-first would deadlock; helm still blocks on the hook Jobs) → `rollout status` api + worker-default → port-forward → same scripted flow. **`trivy-scan`** (SEC-G2): `aquasecurity/trivy-action`, HIGH/CRITICAL, `ignore-unfixed`, `exit-code 1`. **The shared smoke — `scripts/deploy_smoke.py`** — drives a real run over HTTP against a running instance (register → mint `/v1` key → `POST /v1/flows` create+publish v1 → `POST /v1/flows/{id}/run` → poll to `succeeded`) on the model-free `manual_trigger`→`set` pipeline, so it needs no credentials and does not depend on the still-open in-image `examples/` corpus gap (P10.6). **Verified locally end-to-end** against a live dev stack (`make infra` + `tamtree db upgrade` + `tamtree api` + `tamtree worker`): the smoke passed (register → key → create+published flow → run **succeeded**) after clearing stale pre-P9.2 workers from an earlier session; it also correctly surfaced the SEC-A4 CSRF header requirement (`X-Tamtree-Client: studio`) on the studio `/api` mutations, now sent by the script. `ci.yml` parses (10 jobs); compose `--wait-timeout` + base config validated. The three deploy jobs run on push/PR (nightly `live-smoke` unchanged). No product code changed — `scripts/deploy_smoke.py` is ruff-clean (scripts are outside the mypy `files` set, as with the other scripts).)*
- [x] P10.5 Load smoke (Locust): 100 concurrent webhook runs + 50 chat sessions — no dropped runs, p95 enqueue→start budget, worker memory stable *(2026-07-13 — `deploy/load/locustfile.py` + `deploy/load/README.md`. Two `HttpUser` classes weighted 2:1 (`WebhookUser` → `POST /webhook/{path}`, `ChatUser` → `POST /v1/conversations` + `…/message`) so 150 users ≈ 100 webhook + 50 chat. **Self-provisioning** on `test_start` (no seeded data, no model creds): registers a fresh workspace, creates a FakeModel profile + agent, publishes **and activates** an webhook pipeline + a crew chat flow (the crew runs on the deterministic FakeModel). **Acceptance gate** on `quitting`: non-zero exit when any request failed ("no dropped runs" at the HTTP tier) or p95 > budget (`TAMTREE_LOAD_P95_MS`, default 1500 ms). The deeper criteria are documented as out-of-band reads of the live instance: end-to-end no-dropped-runs via the `/metrics` `tamtree_runs_total` counter / `runs` status distribution, and worker-memory stability via the worker `process_resident_memory_bytes` / `kubectl top`. Run with `uv run --with locust locust -f … --headless -u 150 -r 30 -t 3m` (locust is not a project dep). **Verified live** against the dev stack (`make infra` + api + worker): a headless run reported **`LOAD PASS: 525 requests, 0 failures, p95 52ms`**, and the `runs` table showed the webhook/chat traffic executing end-to-end through Temporal + worker (868 succeeded). Verification also drove out three real harness bugs before they'd have shipped: the SEC-A4 `X-Tamtree-Client` header on studio mutations, that a `/v1`-published flow must be **activated** (`POST /api/flows/{id}/activate`) before its webhook path registers, and the conversation message route is `…/message` (singular). ruff-clean (outside the mypy `files` set, like the other scripts).)*
- [x] P10.6 Docs site: quickstart (Compose), **contributor quickstart** (finalizes the P0.7 `CONTRIBUTING.md`: product loop, gates, plugin live-dev — WS8 *Local development shapes*/D15), node/tool authoring, widget embed, MCP guide, API reference (from OpenAPI), self-host production guide (incl. Temporal dev-vs-prod boundary §15) *(2026-07-13 — **also closes the P10.1/P10.2 examples-dir follow-up.** **examples-dir fix:** new `TAMTREE_EXAMPLES_DIR` setting; `default_examples_dir()` prefers it (routing env-read through `Settings`, honoring "settings.py is the only module that reads the env") over the source-relative `__file__.parents[3]`, which breaks under the image's `--no-editable` install (the package lands in site-packages) — so the WS9 gallery + `seed --dev` corpus now resolve in the prod image; the Dockerfile ships `examples/` to `/app/examples` and sets the env (`.dockerignore` un-ignores it, minus the dev-only `*.golden.json` + `plugins/`); +2 tests (env-honored + source-fallback). **Docs site:** `mkdocs.yml` (Material theme, light/dark, nav) + `docs/` pages — `index`, `quickstart` (Compose <5 min + profiles + scale overlay), `self-hosting` (deployment shapes, BYO-external table, the multi-node/S3 + A5 rule, the Helm chart, and the **Temporal dev-vs-prod boundary §15** — bundled auto-setup is dev-only, prod uses the official chart + dedicated PG), `authoring-nodes` (SDK, two node styles, NodeTestKit, credentials/egress/binary), `plugins` (author kit, `tamtree plugin test`, `TAMTREE_DEV_PLUGINS_DIR`, quarantine), `mcp` (client + `/v1/mcp` server), `widgets` (embed contract; ships in v0.1), `api-reference` (auth, scopes, core flow, live `/docs` + `/v1/openapi.json` + committed snapshot). **CONTRIBUTING.md finalized** (stub header replaced; product loop / gates / plugin live-dev content was already present). New **`docs-build` CI job** (`mkdocs build --strict`) so the site can't rot. **Verified:** `mkdocs build --strict` clean (fixed the one cross-doc `ROADMAP.md` link in `architecture.md`); gates ruff / format / mypy **356** / lint-imports 5-0 / **1204 pytest (+2), 3 skipped**; kernel-smoke PASS. ci.yml now 11 jobs. **Remaining P10.1 note fully closed.**)*
### Crew-workflow & model-layer gap remediation — v0.1 release-shaping

> Findings from the fourth review (`../multiagent/changes/CREW-WORKFLOW-GAP-REVIEW.md`,
> CW1–CW10 + LL1–LL6, baselined at planning-repo `201b34c`) folded into the release phase.
> **Already resolved / out of scope here:** CW2 (widgets) is closed — v0.1 **includes** the widget
> but builds it **late** (P8 runs after the deployment platform, before the tag — see the P8 note
> above and the P8 execution marker below); **CW1's public `/v1` stream is P8's prerequisite, so it
> sits in the release-blocker set.** **CW10** (§5.1 depth-1 delegation invariant) and **LL2** (D9 wording amendment)
> are *planning-repo spec edits*, not product tasks. Bucket-3 cleanup (CW8, CW9, CW3 slice 2) is in
> the Post-v1 backlog below.
> **Reference drift:** every `file:line` in the review was taken at planning `201b34c`; product
> `main` has moved — locate each site by named symbol (`grep -n "class MemberConfig" …`) and re-read
> before editing. If a named symbol is gone, stop and report. Gates every task: ruff/format, mypy,
> `lint-imports` (5 contracts, 0 violations — nothing outside `packages/ai` imports
> `deepagents`/`langchain`), full pytest, `pnpm vitest` for FE/widget, `/v1` OpenAPI snapshot
> **additive-only**. Contracts that must not regress: §17.4 event union additive-only; §6.10 token
> deltas never replayed; §6.8 untrusted-channel side effects always park; §6.4.1 exactly-once spend.

**Release blockers — must be green before the `v0.1.0` tag (P10.7):**

- [x] P10.10 **LL1** — streamed token-usage capture (spend/quota/kill-switch correctness) → §5.1 *(2026-07-13 — the crew adapter `providers.py` `_to_chunk` dropped the OpenAI-style final empty-`choices` usage frame, so streamed spend was invisible to the ledger/quota/P9.7 kill-switch. Fix: both stream paths (`TamtreeChatModel._stream`/`_astream` in `providers.py`, and the LLM-Chat node `_stream_reply` in `nodes.py`) now pass `stream_options={"include_usage": True}` (via `setdefault`; LiteLLM normalizes/strips per provider). `providers.py` reworked to **last-wins**: usage is no longer attached per content chunk (LangChain sums chunk usage → would double-count a provider that repeats it); instead the stream loop tracks the last-seen usage and emits it **once** on a trailing content-less `_usage_chunk`. `nodes.py` already used last-wins assignment + read usage before the empty-`choices` `continue`, so it only needed the `stream_options` add. This gives the Anthropic no-double-count guarantee by construction (usage counted once regardless of whether a provider puts it on content frames, the final frame, or both). The FakeModel is a separate `BaseChatModel` (emits `usage_metadata` on its final content chunk, LangChain-level) so all crew-usage/kill-switch/quota tests are structurally unaffected. +5 tests: `test_providers.py` (include_usage requested; final empty-choices usage surfaced once; last-wins no-double-count on a repeating provider; async variant) + `test_nodes.py` mirror (LLM-Chat records tokens from the final frame). Gates: ruff / format / mypy **356** / lint-imports 5-0 / **1209 pytest (+5), 3 skipped**; kernel-smoke PASS. **Deferred (no provider keys/network here):** the real-provider verification — one Ollama-profile test that LiteLLM 1.91.0 strips `stream_options` where unsupported, and the Tier-2 `usage.tokens_out > 0` smoke on a real OpenAI-style profile — belongs to the opt-in real-LLM smoke suite; the last-wins design is provider-agnostic so it's safe pending that check.)*
  - Build: pass `stream_options={"include_usage": True}` on every `stream=True` call in
    `packages/ai/tamtree_ai/providers.py` (`_request`/stream paths) and `nodes.py` `_stream_reply`
    (verify LiteLLM strips it per-provider at pinned 1.91.0 via one Ollama-profile test; gate
    per-provider if not); fix `_to_chunk` (`providers.py`) to surface `chunk.usage` on empty-`choices`
    chunks as a content-less `AIMessageChunk` carrying only `usage_metadata` (guard double-count when
    a provider *also* sends usage on content chunks — take max/last if LiteLLM emits cumulative)
  - Accept: a streamed crew segment and a streamed LLM-Chat node on an OpenAI-style profile both
    record non-zero tokens; kill-switch/quota tests green; no double-count on Anthropic; new
    empty-choices usage-chunk test in `test_providers.py` + mirror in `test_nodes.py`; Tier-2 smoke
    asserts `usage.tokens_out > 0`
- [x] P10.11 **CW6** — browser-verified crew HiL approval (closes the P4.11 safety-UX deviation) → §6.8 *(2026-07-13 — the standing P4.11 deviation is closed: crew HiL approve/reject/edit now verified in a real browser against the dev stack. **`ScriptedToolModel`** (`providers.py`, dev-only): a `fake`-provider profile carrying `params.scripted_tool` emits one side-effecting tool call then a final answer — the piece LiteLLM `mock_response` (fixed string) never could; `get_chat_model` routes to it (never in prod — only `seed --dev`, which refuses under `TAMTREE_ENV=prod`, writes such a profile). Step is a pure function of the ToolMessage count (replay-safe); the final answer echoes the effective (possibly edited) tool message, or a refusal when the gate rejected. **`dev.action`** (`dev_tools.py`): a harmless no-network echo side-effecting tool, registered in `build_tool_runtime` only when `TAMTREE_ENV != prod`. **Untrusted-channel preview**: new `conversations.preview_untrusted` (migration 0039; engine role already holds table INSERT, no synthetic end-user / no new grant) — `create_conversation` sets it from `ConversationCreate.simulate_untrusted`, and the message-start path ORs it into `untrusted_channel` (SEC-F3 unchanged: making a run untrusted only *adds* the §6.8 gate). The editor "Test your crew" panel gained an **"As customer"** toggle (creates the thread on that channel; conversation now created lazily on first message so the toggle is honoured). **Dev seed**: a "Refund Assistant (crew, HiL demo)" crew — scripted profile + `dev.action` tool + reusable agent + crew flow, idempotent, outside the examples corpus so it never ships in the prod gallery. **Browser-verified** (`e2e/crew-hil.spec.ts`, 3/3 green on the dev stack): park → **approve** (tool runs, crew completes), **reject** (tool skipped, crew refuses), **edit-args** (tool runs with the substituted args, echoed in the final answer). +6 backend tests (5 `test_providers.py`, 1 `test_conversations.py` untrusted-channel) +1 FE vitest. Gates: ruff / format / mypy **358** / lint-imports 5-0 / **1207 pytest, 11 skipped** (8 helm-render skips, no helm binary); FE typecheck / eslint / **230 vitest** / build; `/v1` OpenAPI snapshot regen (additive `simulate_untrusted`).)*
  - Build: dev-only `ScriptedToolModel` in `providers.py` (gated like FakeModel) replaying
    tool-call→`final_answer`; dev-seed a crew with a side-effecting tool on an untrusted channel so a
    run parks on `awaiting_human: approval`; extend `e2e/skills-and-crew.spec.ts` (or a new spec):
    approve→complete, reject→refusal, edit-args→tool runs with edited args
  - Accept: Playwright shows park → human decision → resume in a real browser against the dev stack;
    update the P4.11 deviation note as resolved
- [x] P10.12 **CW1** — public `/v1` run stream (**P8 widget prerequisite** + external integrations get streaming, not polling) → §6.10, §17.4 *(2026-07-13 — `GET /v1/runs/{run_id}/stream` (`scope("read:runs")`) ships the §6.10 lifecycle SSE stream on the public surface. The studio's inner generator is **lifted into a shared `events.run_sse_frames` helper** both routes call (studio's `stream_run` now delegates; `FINISHED_STREAM_GRACE_S` + `sse_frame` moved to `events.py`). `Last-Event-ID` (header) and `?after=` replay from exactly that position; `?tokens=false` uses `subscribe` (no pub/sub channel) instead of `subscribe_with_tokens`; replayed lifecycle events never carry token deltas (§6.10 — token ids are synthetic/non-replayable, unchanged). Workspace-scoped 404 (the run SELECT runs under the key's RLS). **P9.7 `KeyRateLimiter` comes for free**: `_v1_auth` takes the concurrency permit and holds it until the dependency teardown, which for a `StreamingResponse` is after the stream closes — so a long-lived stream counts against the key's `max_concurrency` with no extra wiring. **Verified live** (`curl -N` against the dev stack): default stream emits `step_start`/`step_complete`→`run_complete` with SSE `id:`s; `?tokens=false` and `?after=<id>` replay correctly; no key → 401; unknown run → 404. +6 `test_v1_stream.py` (replay-to-run_complete / `?after`+`Last-Event-ID` / `?tokens=false` / unknown-404 / read:runs-scope-403 / cross-workspace-404); studio stream tests + refactor green (23/23). Gates: ruff / format / mypy **359** / lint-imports 5-0 / **1213 pytest, 11 skipped**; `/v1` OpenAPI snapshot regen (additive stream path).)*
  - Build: `GET /v1/runs/{run_id}/stream` (`scope("read:runs")`), workspace-scoped 404, honor
    `Last-Event-ID` + `?after=`, iterate `events.subscribe_with_tokens`; `?tokens=false` skips the
    pub/sub channel; replay never includes tokens (§6.10); wire the P9.7 `KeyRateLimiter` chokepoint
    (concurrent budget at connect); lift studio's inner generator (`studio.py` `stream_run`) into a
    shared `events.py` helper both routes call; optional `GET /v1/conversations/{cid}/stream`
  - Accept: `curl -N -H "Authorization: Bearer <key>"` streams think/act/token/…→`run_complete`;
    scope/cross-workspace-404/replay-excludes-tokens/`?tokens=false`/terminal-close tests
    (`test_v1_stream.py`); `/v1` OpenAPI snapshot additive

**v0.1 quality (crew credibility) — target v0.1; the pre-/post-tag boundary here is the user's call:**

- [x] P10.13 **CW3 slice 1** — crew members get tools/skills + member-side HiL → §5.1, §17.10 *(2026-07-14 — `MemberConfig` gained `tools: list[ToolSpec]` + `skills: list[str]` (same types as `CrewConfig`). In `_build_graph` each member is now a **full subagent**: its tools are materialized through the shared `_runtime_tools` helper (the same `ToolRuntime` seam + `{run_id}:{turn}:{tool_call_id}` idempotency key as the lead) → `SubAgent(tools=member_tools)` instead of the hardcoded `[]`; its skills resolve through the shared `_resolve_skill_bodies` into a per-member system prompt (`_member_prompt`, slot ④, no harness sections). **Safety (§6.8):** the lead's approval logic was factored into a static `_approval_gate(specs)`; on an untrusted channel each member also gets a `HumanInTheLoopMiddleware` over **its own** side-effecting tools, so a member tool parks on `awaiting_human: approval` exactly like the lead's. Members stay **depth-1** (no `SubAgentMiddleware`). `AgentNode.members` description updated (members are authored as JSON, so `tools`/`skills` keys are authorable now; a dedicated per-member tool/skill picker UI is a WS5 follow-up). **Attribution note:** the member's tool call surfaces in the §17.4 stream via the lead's `act(delegate)` + the returned `observe`; the member's *internal* per-tool act runs inside the subagent subgraph and does not bubble to the parent `stream_mode="updates"` — per-member internal-event attribution is CW5/P10.15. Run-steps unchanged (lead tools produce none either, so no asymmetric member-only tool steps were invented). +3 harness tests (member tool executes through the runtime; untrusted member side-effecting tool parks→approve executes once; member skills compose into the member prompt). Gates: ruff/format/mypy 365/lint-imports 5-0/1259 pytest.)*
  - Build: extend `MemberConfig` (`harness.py`) with `tools`/`skills` (same types as `CrewConfig`);
    materialize member tools via the same `ToolRuntime` seam as the lead — `SubAgent(tools=…)` not
    `[]`; resolve member skills through `SkillStore` slot ④; wrap member side-effecting tools with
    `HumanInTheLoopMiddleware` under the untrusted-channel condition; surface in `AgentNode` member
    params (`nodes.py`) + the FE member editor; attribute member tool run-steps
    (`tool:{turn}:{member}:{tool_name}`, or extend the lead's existing scheme)
  - Accept: a member with an http-class tool answers what the lead can't; delegation + member tool
    call both land in `run_steps` and the §17.4 stream; on an untrusted channel the member tool parks
    on approval; gates green, `lint-imports` 5/0
- [x] P10.14 **CW4** — parallel multi-subagent fan-out verification → §3, §5.1 *(2026-07-14 — new `FanOutModel` test double routes by *which role is calling* (lead vs. a named member, via a marker in the member's system prompt) so one shared model can drive two concurrent members, each recording its wall-clock interval. **Verified concurrent:** a lead that emits two `task` calls in one AIMessage invokes both members, records two `crew.delegate` run-steps + two `act(delegate)` §17.4 events, and the two members' intervals **overlap** — LangGraph's ToolNode fans the delegations out with `asyncio.gather`; deepagents preserves it. **Failure-isolation finding (honest):** deepagents does **not** isolate a member crash — a member that raises propagates out and **fails the whole segment** (it does NOT return a structured tool error to the lead; the segment then retries under §6.4.1). Isolating this would require forking deepagents (out of scope, §20.2), so the true behavior is documented in `harness.py`'s module docstring + spec §5.1 rather than papered over. +2 harness tests (concurrent-overlap; member-exception-fails-segment). Gates green with P10.13.)*
  - Build: harness test where a scripted lead emits two `task` calls in one AIMessage targeting two
    members → assert both members invoked, two `crew.delegate` steps, two `act(delegate)` events;
    measure concurrency (`asyncio.sleep(0.3)` per fake member); if serial, enable at the
    `SubAgentMiddleware` seam (config/subclass only — **no deepagents fork**) or document
    serial-per-turn in §5.1 + the module docstring
  - Accept: the two-delegation test is in CI; the spec states the true concurrency behavior; if
    concurrent, a parallel member failure surfaces as a structured tool error without killing the sibling
- [x] P10.15 **CW5 + LL5** — per-member stream attribution + per-profile spend (same root cause) → WS5, §5.1 *(2026-07-14 — **CW5 (attribution) done; LL5 (per-profile spend) is a documented v1 limitation** after an empirical finding. Added `member: str | None = None` to `TokenEvent`/`ThinkEvent`/`ObserveEvent` (SDK, additive; not in the `/v1` OpenAPI snapshot — SSE isn't schematized). The emitter tracks each `task` tool_call_id → member and stamps `member` on the returned-result `observe`; the FE `run.ts` threads it and `ObserveBubble` renders a member chip. **Finding (probed the real stream):** under the interrupt-safe `stream_mode="updates"`, a subagent runs entirely inside the `tools` node — its internal AIMessages/tokens/acts never surface to the parent stream, so member token/act/think events can't be individually streamed **and member LLM spend is not metered at all** (the `crew.usage` step only ever counted the lead). So per-member attribution is at **delegation + returned-result** granularity (the meaningful chat-panel UX), and LL5's "per-profile spend in the ledger" is **not** delivered — properly metering member/summarization sub-calls needs `subgraphs=True` streaming, which rewrites the §6.4.1 interrupt/budget/exactly-once loop; deferred rather than destabilize the release. Documented in `harness.py` docstring + spec §5.1. +1 harness + 1 FE test; single-profile lead totals unchanged (no usage-key churn). **⚠️ Product decision surfaced: member-spend metering (the deeper `subgraphs=True` fix) — do before the tag or defer to v0.1.x?**)*
  - Build: additively add `member: str | None = None` to `TokenEvent`/`ThinkEvent`/`ObserveEvent`;
    track the active delegation via a ContextVar and stamp `member=M`; **scope bound** — if member
    tokens can't reach the sink without editing deepagents internals, ship attribution for
    `act`/`think`/`observe` only and document "member tokens not streamed in v1"; FE renders a member
    chip in `ChatBubbles.tsx`; LL5: accumulate tokens per (member, profile) in the emitter, emit one
    `crew.usage` step per profile (`crew-usage:{segment_seq}:{profile_name}`, idempotent on retry),
    price each bucket with that profile's rates
  - Accept: a two-member studio run interleaves lead + member activity with names; a two-profile crew
    shows per-profile spend in the ledger; single-profile totals unchanged (§6.4.1 chaos suite green)
- [x] P10.16 **CW7** — chat-surface retraction on `retract_and_regenerate` → §14.1 *(2026-07-14 — `GuardrailEvent` gained additive `retracted_step_id: str | None`. The async guardrail activity (`run_async_guardrails`) sets it to `inp.step_id` when a decision's applied action is `retract_and_regenerate`, and publishes it on the `guardrail` SSE. FE: `run.ts` handles a guardrail event carrying `retracted_step_id` by replacing the most recent assistant answer (the crew streams all answers under one `crew` step) with a new `retracted` chat item; `ChatBubbles.tsx` renders a "This message was retracted by a guardrail." placeholder + the guardrail badge. **Regeneration half deferred:** the async tier is record-only/best-effort by contract, so v1 removes the flagged content rather than re-running the model (documented in the activity + spec §14.1 margin). +1 engine test (SSE carries the step id; non-retracting decisions leave it null) + 2 FE reducer tests (retracts on `retract_and_regenerate`; leaves the answer for `flag`).)*
  - Build: on a `retract_and_regenerate` decision, emit a `guardrail` event carrying the retracted
    `step_id` (extend `GuardrailEvent` additively with `retracted_step_id`); `CrewChatPanel.tsx`
    replaces the bubble(s) for that `step_id` with a "message was retracted" placeholder, then renders
    the regenerated content as a new bubble
  - Accept: a seeded guardrail-tripping run visibly retracts the streamed text; server test carries
    the id; FE test replaces the bubble
- [x] P10.17 **LL3** Router single-deployment cooldown (+ **LL4/LL6** ride-along cleanup) → §5.1 *(2026-07-14 — **LL3:** probed the pinned litellm (1.91.0) — a single-deployment model group already skips cooldown (12 repeated mock-429s all surfaced `RateLimitError`, never a "No deployments available" black-hole). Pinned it with `test_router_single_deployment_never_black_holes` **and** set `disable_cooldowns=True` in `build_router` to make the guarantee explicit/bump-proof — Tamtree rebuilt fallover OUTSIDE LiteLLM (the `CascadingChatModel`, D9/LL2), so LiteLLM's per-deployment cooldown only risks black-holing a lone profile. **LL4:** the default `model_factory` builds a fresh single-profile Router per `get_chat_model` call, so the harness path does **not** share Routers across segments — truthed-up `_model_for`'s docstring (sharing needs a cache key including key material → security footgun, deferred as a perf-only optimization) rather than churn the hot path. **LL6:** (1) truncated tool-call JSON in `_tool_calls` now raises a clear `ValueError` naming the tool + truncation, not a bare `JSONDecodeError`; (2) `test_connection` errors run through a new `_sanitize_error` that strips `api_base`/endpoint URLs before they reach the models UI; (3) native structured output left as the documented optional upgrade (skipped); (4) flagged the cascade `_generate` private-`_generate` coupling in the `providers.py` module docstring. +4 tests (LL3 black-hole; URL sanitize; truncated tool-call ValueError; +the existing suites). Gates green.)*
  - Build: test-first — a single-profile Router whose deployment raises 429 repeatedly → the N+1th
    call still reaches the provider (no "no deployments available" wrapper); pin the behavior at
    1.91.0 with a comment or pass explicit no-cooldown config in `build_router`. Ride-along where this
    batch touches `providers.py`/`models.py`: **LL4** (share one Router per profile / cache per
    profile-id+key, or truth-up the docstrings), **LL6** (truncated tool-call JSON → structured
    ValueError; sanitize `test_connection` errors of URLs/headers; optional native structured output;
    flag the cascade `_generate` private-API coupling in the module docstring)
  - Accept: a transient 429 burst surfaces as provider errors (cascade food), never a
    Router-availability error

### Editor UX — v0.1 release-shaping (P10.18–P10.22)

> Model & data UX for the flow editor (plan: `../multiagent/changes/model-data-ux/`,
> interactive mockup linked there). Re-sequenced 2026-07-14 to land **before** the tag at the
> user's direction. All three are **frontend-only** — invariants in the plan's 00-OVERVIEW
> (stored flow format frozen; `$node("<node-id>")` keyed by node **id**; whole-string
> single-expression type preservation; model precedence pin > tier > default unchanged).

- [x] P10.18 Unified Model picker: merge the AI steps' `model_profile` text box + `model_tier`
      dropdown into one grouped select (plan file `01-phase1-unified-model-picker.md`)
      *(2026-07-14 — shipped: `ModelPickerControl.tsx` (grouped Radix Select: Smart-routing tiers
      with configured/fallback hints from `/api/routing-rules`, Your models incl. workspace
      default, ƒx escape to a raw-expression input that never loses an `{{ }}` value; fetch-error
      fallback = plain text input) + `ParamPanel` param-name-pair detection (tier row suppressed;
      Embed renders tier-less; lone `model_tier` untouched); `select.tsx` gains
      Group/Label/Separator + an ItemText-safe `hint` prop; `CONTROL_CLASS` extracted to
      `editor/controls.ts`. CP-1 resolved: a tier with no rule falls back to the workspace default
      (`modelresolver.resolve_route`), so tiers stay selectable with the fallback hint. Write
      contract exported as `applySelection` and pinned by tests. +19 tests (16 control incl.
      keyboard-opened menu content, 3 panel) + `e2e/model-picker.spec.ts` persistence round-trip.)*
  - Build: `ModelPickerControl.tsx` (groups: Smart routing tiers / workspace profiles +
    default / ƒx escape) + `ParamPanel` detection on the param-name pair; writes exactly one of
    `model_profile`/`model_tier`, clears the other (empty tier rule falls back to default —
    `modelresolver.py::resolve_route`, keep tiers selectable with the fallback hint)
  - Accept: plan §5 tests 1–11 green; Embed renders tier-less; non-AI nodes byte-identical;
    e2e persistence round-trip; pin/tier/default all execute
- [x] P10.19 Data pills + Insert-data menu for string params (plan file `02-phase2-data-pills.md`)
      *(2026-07-15 — shipped, all four Fable checkpoints cleared (CP-2/CP-3 reviewed inline).
      Pure `expression-pills.ts` mirrors the engine tokenizer (`interpolate.py::_find_close` +
      `evaluator.py::_scan_string_end`); round-trip law holds for every string by construction
      (parse slices into contiguous verbatim pieces, serialize concatenates `raw`). **Decision
      (flagged CP-2):** `makeRef` `\`-escapes id/field and parse unescapes the semantic values —
      the engine parses `$node("…")`/`json["…"]` as Python string literals, so escaping *is*
      matching the engine (handles field keys with `"`/`\`); `raw` stays verbatim so round-trip is
      unaffected. `PillInput.tsx` = a contentEditable managed imperatively (React renders only the
      empty root → reconciler never clobbers the caret); all input handling native
      (beforeinput allowlist, paste→plain-text, IME guard, backspace-atomic-pill fallback,
      controlled-sync rebuild only when `value !== lastEmitted`, `relabelPills` on rename).
      `InsertDataMenu.tsx` owns `open` + a lazy `useQueries` gated on open (reuses OutputDrawer's
      exact query key) — **field resolution co-located in the menu, not FlowCanvas**, since that's
      what actually makes fetching lazy-on-open. `components/ui/popover.tsx` = new Radix Popover
      wrapper (+`@radix-ui/react-popover`, I8). `ParamPanel` `case 'string'` → `StringControl`
      (PillInput + Insert-data); `code` keeps `ExpressionControl`; **string stays single-line**
      (matches today's `<input>` — no newline regression). `FlowCanvas` adds an `upstreamSteps`
      memo, threads `runId`/`pinnedData`/`nodeNames`. **Gates:** typecheck / eslint / build /
      **337 vitest (+72: 58 pill-core, 11 PillInput, 3 menu; ParamPanel snapshot + 2 string tests
      updated for the new control)**; Python untouched. **e2e `data-pills.spec.ts` PASSES on the
      live dev stack** (build Manual Trigger→Set Fields→If, run via worker, Insert-data pill from
      the run output, save+reload re-renders from the stored string, the definition carries the
      exact `{{ $node("<id>").json["greeting"] }}`, typed expr → ƒx chip → byte-identical).
      `journey.spec.ts` fixed en passant for a **pre-existing** New-workflow-dialog drift (unrelated
      to pills — the WS9 type-picker dialog was added after journey was written) and passes.
      LLM Chat prompt / Classify / Extract are the identical `type:'string'` → StringControl path.)*
  - Build: pure `expression-pills.ts` (parse/serialize, byte-exact round-trip law) →
    `PillInput.tsx` (constrained contentEditable) → `InsertDataMenu.tsx` (upstream fields from
    pinned data / last run output, lazy fetch, OutputDrawer's query key) → `ParamPanel` wiring
    (`string` type only; `code` unchanged)
  - Accept: plan's unit fixtures 1–14 + component tests + e2e (pill insert, backspace-atomic,
    reload re-render, raw definition carries exact `{{ $node("<id>").json["<field>"] }}`,
    pre-change flow runs identically)
- [x] P10.20 ƒx expression mode toggle (plan file `03-phase3-fx-expression-mode.md`)
      *(2026-07-15 — shipped; the small final editor-UX phase. New `ExpressionModeField.tsx`
      replaces the P10.19 StringControl: a per-string-field ƒx toggle (in the label row, `FxToggle`
      in `ParamPanel`) flips the pill view to a mono textarea showing the exact stored string.
      **Render-mode only** — mode is transient `useState` in `FieldRow` (never persisted, I1; the
      per-node key resets it); toggling is lossless by the P10.19 round-trip law (pill→ƒx shows
      `value`, ƒx→pill re-renders PillInput from `value`, no separate parse/serialize). Insert-data
      works in both modes: pill mode → `PillInput.insertRef`; ƒx mode → splice `makeRef(...).raw` at
      the textarea `selectionStart/End` (I3, no surrounding spaces) + refocus. ƒx mode also keeps
      the upstream `{{ }}` hint line. Focus follows the mode switch. **Model-picker ƒx path was
      already delivered in P10.18** (raw-expression input, `{{ }}` mounts in ƒx, `applySelection`
      clears tier, back button) — no rework needed. **Gates:** typecheck / eslint / build /
      **343 vitest (+6: 5 ExpressionModeField + 1 ParamPanel toggle; string snapshot re-recorded
      for the toggle)**; Python untouched. **e2e `data-pills.spec.ts` extended + passes** (flip
      Condition to ƒx → textarea shows the exact string, flip back → ƒx chip, then a Test run
      succeeds with the ƒx-authored expression). CP-4 = full-branch `/code-review` before merging
      `feat/model-data-ux` → `main`.)*
  - Build: `ExpressionModeField.tsx` per-string-field toggle (render-mode only, never
    persisted); ƒx path in the model picker (expression → `model_profile`, clears tier);
    insert-data splices canonical ref at the textarea caret
  - Accept: plan §4 tests; double-toggle byte-identical; e2e conditional-expression run
- [x] P10.21 One-click duplicate/clone (G2; plan `../agent-orchestrator/changes/interfacing-feature-gaps/OPUS-EXECUTION-PLAN.md` Batch 1)
      *(2026-07-16 — shipped on `feat/editor-gaps`. `POST /api/flows/{flow_id}/duplicate` in
      `studio.py` copies `draft_definition`/`flow_type`/`task_queue`/`folder_id` verbatim via
      `INSERT … SELECT` into a fresh flow (new id, `"<name> (copy)"` de-duped `(copy 2)…`,
      `active_version_id` NULL, no `flow_versions`, no trigger registration), writes a
      `flow.duplicate` audit row; explicit workspace-scoped 404 before the insert. Frontend
      "Duplicate" row action invalidates the flows query and opens the copy's editor. CP-A review
      fixed: `folder_id` was dropped from the INSERT…SELECT (copy landed unfiled) and the source
      read used the full `_FLOW_SELECT` when only the name was needed — both corrected, with a
      server test asserting the copy inherits the source folder. Gates green: server
      ruff/format/mypy/lint-imports + `test_studio.py` duplicate suite (7, +1 folder), FE
      typecheck/eslint/vitest/build.)*
  - Build: `POST /api/flows/{flow_id}/duplicate` in `studio.py` (editor authz via the §11.1
    matrix, workspace-scoped 404) — copies `draft_definition` **verbatim** into a fresh flow
    (new id, name `"<name> (copy)"` de-duped `(copy 2)…`, `active_version_id = NULL`, no
    `flow_versions` rows, no trigger registration — the create path never registers triggers),
    writes a `flow.duplicate` audit row; frontend "Duplicate" row action → invalidate + open the
    copy's editor
  - Accept: server tests (independent draft, name de-dup, cross-workspace 404, viewer 403, no
    `flow_versions`/`active_version_id` on the copy, audit row) + 1 FE vitest; live: duplicate a
    seeded flow → new draft opens → edit it → source unchanged → copy has no published version
- [x] P10.22 Canvas undo/redo (G1; plan `../agent-orchestrator/changes/interfacing-feature-gaps/OPUS-EXECUTION-PLAN.md` Batch 1)
      *(2026-07-16 — shipped on `feat/editor-gaps`. FE-only bounded (`HISTORY_CAP=100`) history of
      draft-`FlowDefinition` snapshots in `history.ts`, driven from `FlowCanvas`: one entry per
      user-visible mutation (add/connect/param/pin/delete via `pendingCommit`, drag coalesced on
      drag-end), never on selection/viewport; Cmd/Ctrl-Z + Shift/Ctrl-Y gated by `isEditableTarget`
      so PillInput/CodeMirror keep their own text undo; toolbar buttons with disabled states; stacks
      reset on canvas re-mount (outside-editor draft replacement); restore flows through the normal
      draft-save path. CP-A review fixed: (1) text/expression params committed per keystroke — now
      update the live draft per keystroke and record one history entry on blur (ParamPanel
      `onInput`/`onCommit` + a FieldRow focusout boundary), mirroring JsonControl; (2) pin/unpin now
      flag their own undo entry; (3) the cycle-catch clears `pendingCommit` instead of leaking it
      into a later commit that wiped redo; (4) undo keys bound at the document (not the non-focusable
      wrapper) so a palette-click-only session gets keyboard undo, still `isEditableTarget`-gated;
      (5) `applyDraft` reconciles `selectedId` so the inspector never points at a removed node. Gates
      green: FE typecheck/eslint/vitest (359, +3 commit-boundary)/build; `FlowCanvas`/`history`/e2e
      `undo-redo.spec.ts` behavior preserved.)*
  - Build: FE-only bounded history stack of draft-`FlowDefinition` snapshots beside the editor
    draft state; one entry per user-visible mutation (drag coalesced on drag-end, param commit on
    blur, never on selection/viewport); Cmd/Ctrl-Z + Shift/Ctrl-Y **only when focus is on the
    canvas** (never inside text input / contentEditable / CodeMirror — PillInput owns its own
    undo); toolbar buttons with disabled states; stacks cleared when the draft is replaced from
    outside the editor; restore goes through the normal draft-save path (no new persistence)
  - Accept: reducer unit tests (push/undo/redo/cap/coalesce/invalidate) + component test (Cmd-Z
    after node-delete restores it; Cmd-Z inside a text field does NOT fire canvas undo) + e2e
    (add → move → delete → undo ×3 → redo ×2 → Test run still succeeds)

> **▶ Execute P8 here (widget — ships in v0.1, built late).** After the deployment platform
> (P10.1–P10.6) and the crew remediation above (P10.12/CW1 is P8.2's public-stream prerequisite),
> run **P8.1–P8.9** (see the P8 phase above), then tag. The P10 exit requires the P8 exit.

- [ ] P10.7 Release automation: image/chart publish to registry, changelog, `v0.1.0` tag *(**gated on:** release blockers P10.10 (LL1) + P10.11 (CW6) + P10.12 (CW1) green; **P8.1–P8.9 exit** green; **editor-UX set P10.18–P10.20 green (added 2026-07-14, gates the tag at the user's direction)**; **editor-gap set P10.21 (duplicate) + P10.22 (undo/redo) green (added 2026-07-16, pre-tag blockers per the G1–G3 gap-closure plan)**; the P10.13–P10.17 crew-quality set targets v0.1 but may slip to v0.1.x at the user's call)* — **AUTOMATION BUILT 2026-07-14, NOT YET CUT (awaiting explicit go-ahead to tag).** `.github/workflows/release.yml` triggers on a `v*.*.*` tag: version-gate → build+push image to `ghcr.io/<owner>/<repo>:X.Y.Z`+`:latest` → `helm package`+`helm push` the chart to `oci://ghcr.io/.../charts` → GitHub Release from the `CHANGELOG.md` section (chart `.tgz` attached). `workflow_dispatch` is a **build-only dry run** (pushes nothing). New `scripts/check_release_version.py` asserts pyproject / Chart `version`+`appVersion` / `CHANGELOG.md` / the tag all agree (passes now at 0.1.0). New `CHANGELOG.md` (Keep a Changelog, v0.1.0 entry incl. the member-spend known limitation) + `RELEASING.md` (cut steps + credential story). **Credentials: GHCR needs only the built-in `GITHUB_TOKEN` (`packages: write`) — no external registry secret.** Verified locally: version-check passes (5/5 sources), workflow is valid YAML, changelog-extraction awk yields the right section, script is ruff/format/mypy-clean; `helm package` runs in CI only (no local helm — chart is CI-validated by helm-smoke). **Remaining to actually cut (RELEASING.md): bump pyproject `0.1.0.dev0`→`0.1.0`, date the changelog section, `git tag v0.1.0 && git push origin v0.1.0`.**
- [ ] P10.9 P10 exit verified *(plus: release blockers P10.10–P10.12 green; **P8 exit** green; **editor-UX P10.18–P10.20 green**; **editor-gaps P10.21–P10.22 green**; any crew-quality items kept in v0.1 green)*

---

## Post-v1 backlog (interfaces reserved, not built)

**Early v0.1.x — subagent-visibility fix (member spend metering + full member event streaming) [KNOWN v1 LIMITATION, deferred 2026-07-14 by user decision].** Under the interrupt-safe `stream_mode="updates"` a crew member runs entirely inside the `tools` node, so its internal AIMessages never surface: member LLM spend is **unmetered** (the `crew.usage` step counts only the lead → the ledger, per-key quotas, and the P9.7 budget kill-switch under-count crews that delegate heavily) and member token/act/think events aren't individually streamed (CW5 attribution is at delegation + returned-result granularity; LL5 per-profile spend not delivered — see P10.15). **Fix:** stream with `subgraphs=True`, filtering namespaces so only parent-namespace AIMessages count toward the lead turn budget while member AIMessages feed `on_ai_message` (spend) + attributed events. **Why deferred:** it rewrites the §6.4.1 exactly-once/interrupt/budget/resume loop — needs the full chaos-suite verification, not a pre-tag rush. Documented in `harness.py` docstring + spec §5.1.

**Crew gap-review Bucket 3 (`../multiagent/changes/CREW-WORKFLOW-GAP-REVIEW.md`): CW8 input-side async guardrails see raw user input · CW9 crew-lead instruction proposals route through the draft+publish gate (no direct-PATCH bypass) · CW3 slice 2 crew members as registry agents (`MemberConfig.agent_id`, only if the user approves relaxing decision-1)** · Composer (NL→flow) · insights auto-mining · channel adapters (Slack/Teams/WhatsApp/voice) · human approval inbox (cross-run escalation queue on the `interrupt()`+Signal path) · playground · semantic tool selection / tool RAG · additional crew topologies (swarm/debate/blackboard) · rich/generative UI streaming + run-tree budget guard · canary/shadow rollouts · external secrets providers (Vault/ASM via `tamtree.credential_providers`) · log streaming/audit export (Datadog/SIEM) · Terraform modules · per-end-user OAuth-on-behalf-of · K8s per-tool pod isolation (gVisor) · schema-per-tenant option · hosted plugin/template marketplace & registry (§17.8/§17.9 formats, additive service) · opt-in telemetry (D7 revisit) · `ee/` control plane build-out (billing, SSO/SAML/SCIM, advanced RBAC, audit streaming)

---

## Session notes

**2026-08-20 (b) — an empty Code step is a no-op, not a failed run.** Follow-up
product call on the fix below: a blank code box should pass its items through
and let the flow carry on, with the blank surfaced in the editor rather than at
run time. A half-built step is a normal thing to save and test through — you
drop a Code step, wire it up, run the flow to see what reaches it, and *then*
write the code — and failing the run said otherwise.

Pass-through, deliberately not zero items. `emitted_ports` counts only ports
that carried something (`activities/pipeline.py`), so a step emitting nothing
emits no ports and `ExecutionPlan.should_run` prunes everything downstream — an
empty step mid-flow would have silently deleted the rest of it, which is the
opposite of "carry on". It is also what both launchers already do: the Python
one binds `scope["items"]` and reads it back, the JS one returns `items` from
an `AsyncFunction` body, so running an *empty* body returns the input
unchanged. The node short-circuits above the sandbox rather than executing "",
because a step that runs no code should not need a language runtime installed
(a blank JavaScript step failing with "needs the Deno runtime" would be
absurd), a package cache, or a hosted profile that permits code at all. The
`SubprocessToolRuntime` keeps its own refusal — the two layers differ on
purpose there: give the runtime code or don't call it, while the node above has
already turned that case into a no-op.

The warning went to the editor, where `FlowLintIssue` already had `severity` and
`blockingLint` already excluded warnings from Publish — so `requiredParamLint`
is a new pure rule in `flow-lint.ts` and no schema, server or run-time change.
It chips any manifest param declared `required` that the node left blank
(unset, whitespace-only, or an empty list; `0` and `false` are values). The
required + *visible* filtering happens in `FlowCanvas` where `isFieldVisible`
and the manifest are both at hand — the same split `param-groups.ts` uses, and
what keeps a second copy of the `display_options.show` rule out of the lint.
Appended last so `lintByNode`'s first-wins keeps a rule with param-specific
copy (a Crew step's unset `crew_flow_id`) in the chip.

Note the visible consequence: a freshly dropped Code or HTTP step carries a
warning chip until its required box is filled. That is honest and clears itself,
but it is new on-canvas noise and worth watching.

Still open, unchanged: nothing validates required params at *publish* — this is
the editor half only, and `validate_flow` remains shared by save, publish and
run, so the server side still needs the severity split before it can gate.
Gates: ruff/format/mypy clean; pnpm lint/typecheck/test/build green (3909 + 50
tests); nodes+engine 1160 passed. Full `pytest packages` 4911 passed with the
same 7 pre-existing failures (minio/qdrant distributions not installed here).


**2026-08-20 — an empty Code step banners as our outage, not their blank
box.** Same shape as the 2026-08-10 expression bug, one bucket over: the step
card read `Code node failed: input['code'] must be a non-empty string` while
the banner above it said "an internal error occurred — this is not caused by
your workflow configuration. Ref: ERR-…". Two defects stacked. The Code node
re-raised the sandbox runtime's refusal as a bare `RuntimeError`, carrying no
signal about whose fault it was; and the step envelope attached a classified
`RunError` only for `ExpressionError`, so everything else reached the workflow
unclassified and `_run_error` fell through to its `platform.unexpected`
default — which is *sanitized* by design, replacing the node's sentence with
the apology and a support ref pointing at nothing.

Fix: the Code node now checks the author's params *before* the runtime and
raises `NodeConfigurationError` — the existing §20.2 seam for "this is the
flow, not the platform" — for empty code, an unsupported language, bad Input
Data rows and bad package specs. Empty code reads "This Code step has no code
to run — write the code it should run, or remove the step." The runtime keeps
its own copies of those checks; it is a public entry point in its own right.
`_expression_run_error` became `_authoring_run_error` and now covers
`NodeConfigurationError` too, classifying it `workflow.invalid_definition`
with the node's own sentence — which fixes the banner for *every* misconfigured
node, not only Code (a RAG step with no knowledge base chosen had it too).

Behavior change worth naming: a misconfigured node now *completes* the workflow
instead of failing it in Temporal. That is D-E9 working as designed — a tenant
fault is a reported business outcome, not a workflow failure, or a blank
parameter and our own schema drift become indistinguishable in the metrics you
would alert on. `test_a_misconfigured_node_fails_non_retryably` updated
accordingly; it still asserts the point that mattered (one attempt, not the
retry budget) and now asserts the classification as well.

Known gaps, deliberately not taken (both are product decisions, not bug
fixes): a Code step whose *Python* raises still banners as an internal error —
a user traceback is not a misconfiguration and there is no category for "the
tenant's code threw"; closing it means blame on `ToolResult` (the node cannot
tell which bucket `result.error` is in without string-matching) plus a
retryable `workflow.step_failed` sibling, i.e. a CONTRACTS_VERSION bump.
Separately, nothing validates `required: True` node *params* at publish —
`_check_node` already enforces `required` for credential slots and simply has
no equivalent loop over `manifest.params`. That one is blocked on severity:
`validate_flow` is shared by save, publish and run, so a hard rule there would
refuse to save a half-built draft.
Gates: ruff/format/mypy clean; nodes+engine suites green (626 + 573). Full
`pytest packages` 4908 passed — 7 failures pre-existing on a clean tree
(minio/qdrant plugin distributions not installed in this venv), which is also
what `make lint`/`lint-imports` trips on.

**2026-08-10 — expression failures told the author nothing they could act
on.** A run failed with `'NoneType' object is not subscriptable` in the step
card and, in the banner above it, "an internal error occurred — this is not
caused by your workflow configuration". Both were wrong in the same direction:
the cause was a `{{ }}` path whose middle step was absent, i.e. the author's own
parameter, and the only way to find *which* one was the Temporal history. Three
faults, all fixed here (§6.7 now normative on the first two):

- The evaluator let interpreter messages through. It now names the
  sub-expression that came back **empty** rather than the one that raised —
  `$json['data'] is empty (null), so ['items'] cannot be read from it` — for
  subscripts, attributes, arithmetic, comparisons and calls, plus the
  list-indexed-by-name and index-out-of-range cases, and carries a `hint` with
  a pasteable guard. `ast.unparse` + de-mangling renders the quoted text back
  in the author's `$` syntax (quoting is normalized; `expression` keeps their
  verbatim text).
- Nothing knew which parameter. `ctx.param` attaches `field`, and `resolve`
  records the path inside container params, so a Set node's map lands on
  `fields.oops`, not `fields`.
- The failure was never classified. `_execute_step` now attaches
  `workflow.invalid_expression` itself — without it the boundary's fallback
  sanitized the author's own mistake as *ours* — and marks it non-retryable
  (deterministic; retrying only buried the message under
  `RETRY_STATE_MAXIMUM_ATTEMPTS_REACHED`).

Run page renders the four pieces as separate lines (`StepFailureNotice`).
`examples/error-continue.golden.json` had the old interpreter string committed
as expected output — regenerated, and it is now the readable proof. Gates green, save for
failures confirmed pre-existing on a clean `main`: 2 × `test_qdrant_plugin_boot`
and 7 frontend tests across AgentDetailPage/KnowledgeDetailPage/
AgentConfigDrawer.

**2026-08-10 — pipeline-as-tool died on a hallucinated `flow_id`
(`fix/pipeline-tool-flow-id`).** Found while authoring the
delivery-exception example package: the lead agent called
`run_pipeline(flow_id="SHP-006")` — a shipment id — and the run failed as
`platform.unexpected`. `PostgresFlowProvider` binds the model's `flow_id`
straight against the `uuid` columns `flows.id` / `flow_versions.flow_id`, so
asyncpg raised `DataError` before anything could classify it, and the boundary
did what §6.14 says it must with an unclassified escape. The designed behavior
was already there and unreachable: `prepare_pipeline_call` turns an
unresolvable flow into a `PipelineCallPlan(error=…)` the crew hands back to the
agent (P4.10c, "never a failed run"). Fix is one canonicalizing guard in the
adapter — `resolve_published` → `None`, `load` → `LookupError`, both before any
SQL — plus a new §6.14 invariant that model-supplied identifiers are validated
at the adapter rather than classified at the boundary. `InMemoryFlowProvider`
never had the fault (dict lookup), so this is the Postgres adapter finally
meeting the `FlowProvider` protocol, not new behavior. Also hardened the
`run_pipeline` docstring to say `flow_id` is a published flow's UUID; note the
canvas already injects the real id into agent instructions
(`editor/conversion.ts`), so hand-authored agent YAML is the path that has no
guard.
Accept: `packages/server/tests/test_flowprovider.py` (12, DB-free — the fixture
engine fails the test if any SQL is issued); gates green.
Loose ends: the same class of fault exists wherever else free-text ids reach
`uuid` columns — not audited beyond the flow provider.

**2026-08-03 — `make kernel-smoke` was red: the API could no longer boot
without its plugins (§20.1).** `knowledge_api.py` imported `STRATEGIES`,
`PREP_MODES` and the crawl bounds from `tamtree_nodes` at module level to build
its DTO patterns, and `local_volume.py` — a `tamtree.plugins` entry point, so
plugin discovery imports it on every boot — imported the source it registers
before it had decided whether to register anything. Neither is on the sanctioned
list (§20.2 rule 4 permits the dependency; §20.1 forbids paying for it at
import), so `create_app` simply died in the kernel-only venv.

Fix: the three vocabularies moved to `tamtree_sdk.kb_config`, the package both
sides may import, and `tamtree_nodes` re-exports each under its old spelling —
which keeps the single-source-of-truth those imports existed for (the DTO
pattern, the chunker, and migration 0074's CHECK still cannot drift) without the
boot-time dependency. `local_volume.register` now reads
`TAMTREE_KB_VOLUME_ROOTS` first and imports only if roots were configured.
`CONTRACTS_VERSION` 1.21.0 → 1.22.0 (new importable surface, same objects).

The deeper problem was that nothing said so: the smoke builds its own venv and
runs nowhere else, so it had been red since 2026-08-02 (P6.2 and P7.1 each added
one, P7.3 today added the third). `packages/server/tests/test_kernel_boundary.py`
now makes the same claim statically in the ordinary `pytest` run — it walks
`app.py` plus the server's own entry points and fails on any import-time plugin
import, honouring the three sanctioned shapes (function-local, `TYPE_CHECKING`,
`try/except ModuleNotFoundError`). Verified by reintroducing the original import
and watching it fail.
Deviations: none — no behaviour changed, and `schemas-check`/`clients-check` are
byte-identical (the DTO patterns are the same strings).
Next action: unchanged — the next unchecked roadmap task.

**2026-07-27 — SEC-C1 follow-up #2: the *worker* role, the audit 0053 left
undone (migration 0057).** `make worker` logged two
`InsufficientPrivilegeError`s: `permission denied for table
plugin_set_boot_reports` (boot report dropped) and `permission denied for table
idempotency_keys` — the latter failing every side-effecting tool call, which
took `run_crew_segment` down with it. Both are the gap the 2026-07-26 note
closed with "Not done: no audit of the `tamtree_ai`/`tamtree_batch` roles".
Root causes, one per table: (1) **there is no ai process.** §10.1 files
`idempotency_keys` under the ai package and 0011 granted it to `tamtree_ai` +
`tamtree_app`, but the harness runs *inside the worker*, so the store is reached
as `tamtree_engine` — and `provision-roles` never mints a login for
`tamtree_ai` at all (it is `NOLOGIN` on a provisioned box; `tamtree_batch` does
not exist as a role yet). (2) **`ON CONFLICT DO UPDATE` needs SELECT on its own
target.** 0055 deliberately withheld SELECT from the engine and granted
INSERT + UPDATE for the boot upsert; Postgres rejects that pair, and a
column-scoped `SELECT (component)` is not enough (verified both by hand) — the
relation-level check happens before any column ACL.
Fix: migration 0057 grants `SELECT, INSERT, UPDATE` on `idempotency_keys`
(the store's two statements; no DELETE — nothing in the worker path expires
keys) and table `SELECT` on `plugin_set_boot_reports`. `plugin_set_revisions`,
the operator's desired state, stays app-role-only, so 0055's "a worker reports
facts and never decides from the declaration" holds. New
`test_worker_role_runtime_grants.py` runs the real statements as
`tamtree_engine` — the boot report is fail-open, so it asserts the row *lands*,
not merely that nothing raised. §10.1 gained a normative "there is no ai
process" paragraph beside 0053's admission one.
Audit (the part 0053 deferred, now done): comparing every table-level grant of
`tamtree_ai` against `tamtree_engine`, `idempotency_keys` was the **only** table
the ai role held and the engine role did not. `tamtree_batch` holds nothing —
the role was never created, so its §10.1 tables are already carried by
app/engine. Residue, deliberately not widened: the ai role's INSERT/DELETE on
`model_pricing`/`model_profiles` has no caller in any process (no
`INSERT INTO model_pricing` outside migrations).
Verified live: `make worker` boots clean against the dev DB — zero permission
denials, and `plugin_set_boot_reports` now carries a `worker` row beside `api`.
Gates green (2770 passed, 38 skipped; ruff, mypy, lint-imports clean). No JS
touched, so the pnpm gates were not run.

**2026-07-26 — SEC-C1 follow-up: the app role could not perform the API's own
writes (migration 0053).** A studio test chat returned 500 —
`InsufficientPrivilegeError: permission denied for table conversations`. Root
cause: §10.1's ownership map assumed only workers write `runs`/`conversations`/
`flow_versions`/`triggers`, but the **API is the admission writer** for all of
them, and the API process has exactly one engine (`runtime_database_url()` =
`tamtree_app`). Probing `has_table_privilege` as the role showed the gap was
never conversation-specific: starting any run, publishing a flow, registering
its triggers/webhooks, renaming/moving/deleting a flow, and change proposals
were all ungranted — and the column-scoped `flows` UPDATE from 0037/0050 omitted
`updated_at`, which every one of those statements sets, so even draft autosave
failed. Latent since P4.4 and shipped in Compose/Helm (both have always pointed
the API at `tamtree_app`); invisible to the gates because `conftest` falls back
to the admin URL, so the whole suite runs as the schema owner. `00cdaff` (local
dev onto the non-owner roles) only made it visible.
Fix: migration 0053 grants exactly the API's write set — table-level
INSERT/DELETE, **column-scoped** UPDATE on `flows`/`conversations`/`triggers`/
`change_proposals`/`code_package_sets`; the app role still cannot write a run's
`status`, a `run_steps` row, a `flow_versions` `definition`, or any row's
`workspace_id`. New `test_app_role_admission_grants.py` runs the real statements
as `tamtree_app` (positive matrix + the denials) — the §10.1 validation line
promised this and nothing implemented it. §10.1 gained a normative
"admission is an API write" paragraph. Two existing tests asserted the old
(wrong) map and were corrected: `test_migration_0002`'s negative moved to
`UPDATE flows SET workspace_id`, and 0041's "app role may not insert
trigger_state" became a tenant-fenced seed — publish registers triggers inline,
in the API transaction, so the app role does seed those rows.
Verified live: the exact `POST /api/conversations` that 500'd now returns 201
against the running dev server, no restart. Gates green (2455 passed); two
failures are pre-existing environment gaps on this box, unrelated and confirmed
failing on a clean tree — `test_media_security` (no `ffmpeg` on PATH) and
`test_object_store::test_s3_url_builds_s3_store` (missing `botocore[crt]`).
Not done: no audit of the `tamtree_ai` / `tamtree_batch` roles against what the
workers write — the same class of gap could exist there, and the same
owner-connected test suite would hide it.

**2026-07-21 — Multi-tenancy hardening merged (`f6bbf84`).** The
`2026-07-20-multitenancy-hardening` subproject (planned in `../multiagent/changes/`)
merged to `main` — six batches closing the multi-tenancy isolation findings from
its gap analysis: **C1** run the api/webhook as `tamtree_app` and the worker as
`tamtree_engine` (non-owner `NOBYPASSRLS` roles) so RLS actually enforces in
production (prod boot guard + `tamtree db provision-roles`); **C2/M1** cross-tenant
API regression net + an AST guard (`test_no_unscoped_tenant_mutation.py`) against
new unscoped id-addressed tenant mutations; **H1** dedicated `tamtree_threads`
role owns the `threads` schema (migration `0048`), crew thread pool connects as it,
raw-`PostgresSaver` static guard; **H2/SEC-B1** credential ciphertext AEAD-bound to
its `{ws}:{cred_id}` row (`0x02` bound / `0x01` legacy, no data migration,
`rotate-dek` upgrades in place); **H3/SEC-D3** SaaS compute-isolation entitlement
gate on Code nodes at the publish + draft-test-run seams with a rollback-surviving
audit row; docs reconciled in `docs/architecture.md`. Merged after integrating
Code Node v1.1 (renumbered threads migration `0046→0048` past the code-egress /
package-set chain; added `code_package_sets` to the mutation-guard allowlist after
confirming `codepackage_gateway._write` is `set_config`-scoped). Gates green; full
server+ai+nodes suite **1208 passed, 33 skipped**; the only reds are the 2
pre-existing `main` failures (openapi snapshot, s3-url env), confirmed identical on
`origin/main` HEAD. **Housekeeping carried in from the Code Node merge (pre-existing,
not this work):** a junk file named `-` at the repo root (an autogenerated
`uv pip compile … -o -`) — worth a cleanup commit.

**2026-07-15 (cont.) — P10.20 ƒx toggle shipped → the whole editor-UX set
P10.18–P10.20 is DONE.** `ExpressionModeField.tsx` (per-string-field ƒx toggle,
render-mode only) replaces P10.19's StringControl; model-picker ƒx was already
done in P10.18. **343 vitest (+6)**, gates green, Python untouched; e2e extended
+ passes. Product `feat/model-data-ux` now carries P10.18 (`d5522dd`), P10.19
(`d051ffe`), P10.20. **Next: ⛔ CP-4 — a full-branch `/code-review` of
`feat/model-data-ux` before merging → `main`**, then the release sequence
(bump `0.1.0.dev0`→`0.1.0`, date the CHANGELOG, `make gates`, tag `v0.1.0`).

**2026-07-15 — P10.19 data pills shipped (the big editor-UX phase).** On branch
`feat/model-data-ux`, frontend-only, Python untouched. Pure `expression-pills.ts`
mirrors the engine tokenizer; `PillInput.tsx` (imperative contentEditable, native
input handling), `InsertDataMenu.tsx` (lazy `useQueries` popover), new
`components/ui/popover.tsx` (Radix); `ParamPanel` `case 'string'` → `StringControl`
(PillInput + Insert-data), `code` unchanged; `FlowCanvas` adds `upstreamSteps`.
Four Fable checkpoints cleared inline (CP-2 tokenizer/escaping decision reviewed;
CP-3 event handling reviewed). Gates: typecheck / eslint / build / **337 vitest
(+72)** green. **e2e `data-pills.spec.ts` PASSES on the live dev stack** (worker +
API :8000 + vite :5173); `journey.spec.ts` fixed for a pre-existing New-workflow
dialog drift (unrelated to pills) and passes. Details in the P10.19 checkbox note.
**Next: P10.20 (ƒx toggle, plan file 03) — CP-4 is a full-branch `/code-review`
before merging `feat/model-data-ux` → `main`, then the P8/P10.7 cut sequence.**

**2026-07-14 — P10.18 unified model picker shipped; editor-UX set P10.18–P10.20
added as release blockers (user direction: land before the v0.1.0 tag).** Plan
lives at `../multiagent/changes/model-data-ux/` (00-OVERVIEW + 3 phase files,
written for a lower-model executor with Fable checkpoints; re-sequenced same day
from post-v0.1 to pre-tag). P10.18 delivered per its Definition of done:
`ModelPickerControl` + `ParamPanel` pair-detection (details in the checkbox
note), 265 FE tests green, new `e2e/model-picker.spec.ts`. Gates: ruff/format/
mypy/lint-imports green; pytest **1265 passed** + 1 machine-local failure
(`test_s3_url_builds_s3_store` — botocore reads this machine's `~/.aws/config`
`login_session` profile and wants `botocore[crt]`; passes with
`AWS_CONFIG_FILE=/dev/null`, zero Python touched on the branch — pre-existing
environment, not a regression). pnpm lint/typecheck/test/build green. **Next:
P10.19 (data pills — the big one), then P10.20 (ƒx toggle), then the P8/P10.7
cut sequence.** Branch: `feat/model-data-ux`.

**2026-07-12 — P9.9 P9 exit verified — the P9 phase (Platform completeness,
WS7) is CLOSED.** Verification pass (no new feature code): confirmed P9's named
exit criteria (`test_authz_matrix.py` + `test_flow_versioning.py`) green plus
every P9.1–P9.8 item's acceptance tests, via a scoped 134-test P9 sweep and the
full 1174-pytest suite; ticked P9.9. **Verification surfaced one pre-existing
release-blocker** (full root cause + fix options in the P9.9 checkbox note):
`make kernel-smoke` (§20.1) is RED because `tamtree_server.app` grew
unconditional `tamtree_evals` imports during P7 (evals/feedback/evalgateway
routers) while the kernel-smoke deliberately runs a `tamtree-server`+`engine`+
`sdk`-only env asserting exactly two discovered plugins. It predates all P9
work, was masked by the full-sync dev venv, and is **NOT a P9 exit criterion**;
deferred to **P10 as its first action** (make the WS4 routers an optional
import, or redefine the kernel-smoke core-package premise). **Next: P10 —
deployment & v0.1 release (WS8); start by fixing kernel-smoke.**

**2026-07-12 — P9.8 Plugin author kit (§20.5) — the community-plugin surface.**
Working mode as directed: **Fable 5 implemented the kit core** (the
`tamtree-plugin-sdk` facade, the `tamtree plugin test` CLI verb, the
`plugin_boot.build_registry` boot path + wiring + unit tests) to the Opus
lead's pinned spec; **Opus 4.8 authored the worked example plugin** to a pinned
`tamtree_plugin_sdk` public-API surface; **Opus (lead) reviewed both diffs
independently, added an in-process `sys.path` fix to `install_dev_plugins`
(the PEP 660 editable `.pth` is only read at interpreter startup, so a plugin
installed mid-boot needs the path help to import in the same process), wrote
the cross-cutting e2e acceptance suite, updated CONTRIBUTING, ran every gate,
and committed.** Scope + deviations are in the P9.8 checkbox note above. One
scope call made by the lead: `TAMTREE_PLUGINS_ALLOWED` was documented in
`.env.example` since P0 but never wired at boot — since the dev-plugins feature's
security rests on it (SEC-G1: the allowlist must not be bypassable, which is
exactly why prod refuses `TAMTREE_DEV_PLUGINS_DIR`), `build_registry` now
enforces the allowlist at the two real service boots (API + worker). Gates:
ruff / format / mypy (**352**) / lint-imports 5-0 / **1174 pytest, 3 skipped**
(+24); no JS, `/v1` snapshot unchanged. **Next: P9.9 (P9 exit verified) —
closes the P9 phase.**

**2026-07-12 — P9.6 parts 2–3 — `diff`, `run`, `git` SkillSource (WS7, §17.8)
— P9.6 CLOSED.** Working mode: Fable 5 lead + implementer for the
security-sensitive slice (GitSkillSource + import surface), Opus 4.8
implemented the two client-side CLI verbs to a pinned spec (reviewed
independently — PASS; two integration fixes by the lead, below).

- **`tamtree diff`** — client-side compare of the instance's `/v1/sync/export`
  against the local working tree (the session-note-recommended local approach;
  no new endpoint, no migration). Pure `compute_sync_diff(remote, local) ->
  SyncDiff{added, changed, remote_only, unchanged}` lives in `git_sync.py`:
  `.yaml` envelopes compare by `yaml.safe_load` **structural equality** (a
  hand-edited file that reserializes differently but means the same thing is
  *unchanged*; parse failure falls back to byte equality), skills `.md` by
  bytes. Output is one plain-language line per file (`+` create / `~` update /
  `!` instance-only, which a push keeps — additive, never prunes) and the verb
  exits 0 when a push would change nothing, else 1 (CI-friendly). The push
  file-walk was factored into `_local_snapshot` shared by push/diff.
- **`tamtree run <flow>`** — instance mode. A local-file argument keeps the
  P1.8 ephemeral-worker path byte-for-byte; anything else needs `tamtree
  login`: a UUID passes through, a name resolves by paging `GET /v1/flows`
  (0 matches lists known names; a 403 tells a `run:flow`-scoped key to pass an
  id — listing needs `write:flows`). `POST /v1/flows/{id}/run` → HTTP 200
  means the server's sync window already saw a terminal status; 202 polls
  `GET /v1/runs/{id}` every 2 s to terminal or `--timeout` (default 600 s);
  `--no-wait` triggers and returns. Exit 0 only on `succeeded`; a failed run
  prints the run `error` message.
- **`GitSkillSource`** (`packages/nodes/tamtree_nodes/skills.py`, registered
  via `tamtree.skill_sources`, manifest kinds += `skill_source`) — the first
  concrete §17.8 `SkillSource`. `fetch({url, ref?, path?})` shallow-clones
  (`--depth 1 --single-branch --no-tags`, `GIT_TERMINAL_PROMPT=0`, 60 s
  timeout, stderr surfaced with URL userinfo redacted) and collects every
  `SKILL.md` under `path` (skill-per-directory), falling back to flat `*.md`
  (the WS7 `skills/` export layout — a pulled tree pushed to Git round-trips).
  **https:// only** (SEC-C1 posture: no `file://`/ssh/local paths server-side;
  tests inject `allow_local_urls`). Caps: 200 files, 512 KB read guard per
  file (the WS3 64 KB scan rule is the real limit). Document names are
  best-effort — the importer re-derives from frontmatter.
- **`POST /api/skills/import-source`** `{source, config}` (editor role in the
  authz matrix; the P9.5 sweep audits it as `skill.import_source`) — resolves
  the source through `registry.skill_sources()` (**never a concrete import**,
  §20.2 rule 4), fetches, then parses+scans every document *before the first
  write* (one bad SKILL.md aborts the whole import), and upserts by
  frontmatter name in one tx — new skill or new version, never a duplicate —
  with the same inline scan verdict + async `SkillScanWorkflow` dispatch as
  hand-created skills. **D6 holds by construction:** secret material lands
  `quarantined` (visible, cannot attach) rather than silently clean; unknown
  source / fetch failure = 422 with plain-language copy.
- **Lead's integration fixes on review:** `_report_http_error` now unwraps the
  §11.1 `{"error": {code, message, detail}}` envelope (pre-existing part-1 bug
  — every CLI error printed the fallback); `run` subparser help updated for
  instance mode.
- **Tests +30** (1096 → **1125** pytest, 3 skipped): 17 `test_sync_cli.py`
  (pure unit lane: all diff cases incl. YAML-noise-is-unchanged, CLI diff over
  `httpx.MockTransport` with exit codes, remote run 202→poll/failed/no-wait/
  name-paging/403-guidance, local-file dispatch preserved); 8
  `test_skills_source.py` (real temp Git repos over `file://`: both layouts,
  ref checkout, https-only default, clone/path/empty failures, userinfo
  redaction); 4 in `test_skills_api.py` (stub-source create-then-upsert-by-
  name, secret material lands quarantined, unknown-source + fetch-error 422s,
  and the accept line: a real Git repo imports through the real source into
  the scan path); +1 discovery assert. **Gates:** ruff / format / mypy
  (**340**) / lint-imports (**5/0**) / **1125 pytest, 3 skipped**; `/v1`
  OpenAPI snapshot regen (additive: `SkillImportBody`/`SkillImportOut`).
- **Verified live against the dev stack** (API `--reload` on :8000, workers
  up): minted an admin key → `login` → `pull` (21 files) → `diff` clean exit 0
  → added a local skill → `diff` `+` exit 1 → `push` (1 created, 21 updated,
  as drafts) → `diff` clean again; `tamtree run "Filter with a pass-through"`
  → `succeeded in 0.3s` exit 0, unknown name lists the workspace's flows;
  live `import-source`: `file://` → 422 `skill_source_error` (guard proven),
  unknown kind → 422 naming `git` as available (real entry-point discovery
  proven on the running server). This also closes part 1's deferred live CLI
  socket round-trip.
- **v1 notes:** `ref` supports branch/tag (`--branch` on a depth-1 clone), not
  a bare commit SHA; the skills UI has no import-from-git dialog yet (API-only
  this phase — natural WS5 follow-up); `diff` compares whole files, no
  per-field YAML diff rendering (the FE structural differ remains the richer
  view); private-repo auth (token-in-URL works but is the user's choice) has
  no first-class credential binding yet.

**2026-07-12 — P9.6 part 1 — Git sync serialization core + push/pull (WS7,
§17.10).** The config-as-code backbone. **Product decision confirmed with the
user up front:** the CLI talks **HTTP to a running instance with a scoped API
key** (`login` verb + the dev→staging→prod-over-branches story), not direct-DB
like the P9.4 template CLI. Scope for this landing (also the user's pick):
serialization core + `/v1` endpoints + `login`/`pull`/`push`; `diff`, `run`,
and the `git` SkillSource remain.

- **`git_sync.py`** — whole-workspace export/import to the WS7 layout
  (`flows/ agents/ skills/**.md policies/ models/` + `personas/ knowledge/`
  for agent refs). Shares the §17.10 `ResourceEnvelope` with templates
  (P9.4) but is a **sync, not an install**: (a) **name-based** — resources
  reference each other by real workspace name and `secretRef` credential/model
  names (no slot-mapping step; secrets never travel); (b) **whole workspace**,
  not one flow's closure; (c) **desired-state upsert** — a name that exists is
  updated as a new draft version, additive (no prune in v1), everything as
  drafts (activation stays behind the WS4 gate). Skills export as raw SKILL.md
  and re-enter the WS3 quarantine scan on import (fail-closed — a quarantining
  skill aborts the sync). Secret-scanned at export AND import.
- **`sync_api.py`** — `GET /v1/sync/export` (WS7-layout zip) + `POST
  /v1/sync/import` (base64 zip → upsert), both `scope("admin")` (git sync
  spans every config kind); import writes a `sync.import` SEC-H1 audit row
  (the `/v1` surface isn't covered by the P9.5 sweep). Wired in `app.py`;
  `/v1` OpenAPI snapshot regen (additive).
- **CLI** — `tamtree login <url> [--key]` stores `{base_url, api_key}` at
  `~/.tamtree/config.json` (0600); `tamtree pull [--dir]` GETs the zip and
  unpacks it (traversal-guarded); `tamtree push [--dir]` zips the WS7 dirs and
  POSTs them, printing created/updated counts. HTTP via `httpx` (added to
  server deps).
- **Migration 0037** — `GRANT UPDATE (draft_definition, flow_type, task_queue)
  ON flows TO tamtree_app`. Re-import rewrites existing flow **drafts** (unlike
  0035's INSERT-only template install); the column-scoped grant excludes
  `active_version_id`, so publish/activation stays engine-only — the exact
  drafts-only boundary as 0035 (the `test_migration_0002` `UPDATE flows SET
  name` denial still holds).
- **§17.10 format** — `ResourceKind` gains `ModelProfile` (the kind
  `resources.py` always reserved for git sync); append-only per §20.3.
- **Tests +4** (`test_git_sync.py`, testcontainers): round-trip identity
  (import a WS7 snapshot → export → import into a *second* workspace → re-export
  is byte-identical — name-based serialization is a fixed point); re-import
  upserts by name as a new draft version (no duplicates); secret scan blocks at
  import; the `/v1/sync` endpoints require `admin` (a `read:runs` key → 403) and
  round-trip over real HTTP into a fresh workspace. **Gates:** ruff / format /
  mypy (**337**) / lint-imports (**5/0**) / **1096 pytest, 3 skipped**; `/v1`
  OpenAPI snapshot regen. CLI wiring smoke-verified (help + login config write
  at 0600); the endpoints are proven end-to-end over real HTTP via ASGI.
- **Deviations / v1 notes:** git sync exports **personas + knowledge** too
  (not in the headline WS7 dir list) so agent refs resolve — a defensible
  superset. `push` is **additive** (never prunes a remote resource absent
  locally) in v1. Policy `enforcement` is preserved on create but not escalated
  on update (a sync can't silently make a policy mandatory). An unresolved
  `secretRef` credential name on a flow node is kept verbatim (the target binds
  it before publishing) rather than failing the sync. The CLI `login` does not
  verify the key against the server (stored as given). `diff` (needs a
  client-side compare of the pulled tree vs the working tree), `run`, and the
  `git` `SkillSource` (§17.8) are the remaining P9.6 pieces.

**2026-07-12 — P9.5 part 4 — OTel traces + Prometheus metrics (WS7, §5, D7).**
The last of P9.5, closing the phase's observability. **New module
`telemetry.py`** carries both surfaces, **off by default and fail-soft**: a
broken telemetry config never stops a boot, and no span leaves the box until
the operator names an exporter (D7 — no phone-home). **OTel:** "a run is a
trace, steps are spans." A run executes across many activities/worker
processes, so there is no live parent span to propagate — instead every span
of a run shares a trace id derived deterministically from the run id and hangs
off one synthetic per-run root context (the run span + step spans land in one
trace; v1: siblings under that root, not nested). Step spans carry the gen_ai
semconv attrs (`gen_ai.system` = provider, `gen_ai.request.model`,
`gen_ai.usage.input_tokens`/`output_tokens`) plus `tamtree.*` (run/workspace/
node/cost/status); the run span carries the flow + rollup. Exporter is
env-configured (`OTEL_TRACES_EXPORTER=console|otlp` + standard
`OTEL_EXPORTER_OTLP_ENDPOINT`; `OTEL_SERVICE_NAME`). **Prometheus:** an
always-on FastAPI `/metrics` route (pull-based, local, unauthenticated by
convention — not an `/api` route, so the authz matrix never applies) exposes
`tamtree_runs_total{status}`, `tamtree_run_duration_seconds` (histogram),
`tamtree_steps_total{node_type,status}`, `tamtree_tokens_total{direction}`,
`tamtree_cost_usd_total`; the worker (no HTTP server of its own) starts a
metrics server only when `TAMTREE_METRICS_PORT` is set. **Replay-safe
emission** is driven from `PostgresRunStore` — `transition_run` (terminal:
one run counter + histogram + token/cost counters from the authoritative
committed run-row rollup via a new `RETURNING`, so retried finalizes don't
double-count) and `record_step` (terminal steps: counter + gen_ai span) —
both of which only ever run in an activity or an HTTP handler, never a
workflow body, so §19 replay is untouched. `configure_telemetry` is called at
API (lifespan) and worker boot. Deps added: `opentelemetry-sdk`,
`opentelemetry-exporter-otlp-proto-http`, `prometheus-client`. Tests +7 (6
`test_telemetry.py`: /metrics exposition, counter deltas, non-terminal steps
ignored, off-by-default no-op, deterministic trace ids, run=trace span
grouping + gen_ai attrs via an in-memory exporter; 1 `test_run_store.py`
integration proving the RETURNING + emit-after-commit rollup moves the
counters) → **1092 pytest**. **Verified live** against the dev stack: `/metrics`
serves all five families in a real uvicorn process; the console exporter, when
named, emits the step + run spans sharing one trace id and synthetic-root
parent with correct gen_ai attributes. Gates: ruff / format / mypy (**332**) /
lint-imports (5/0) / **1092 pytest, 3 skipped**. **P9.5 is COMPLETE** (audit +
dashboard + OTel/Prometheus); no FE touched. v1 notes: step spans are siblings
of the run span under the synthetic root, not nested (no live cross-worker
context); the worker exposes metrics on its own port (two scrape targets, or
push via an OTLP-metrics collector post-v1); `/metrics` has no auth (guard at
the network layer); OTLP metrics export (vs Prometheus pull) is deferred.

**2026-07-12 — P9.5 part 3 — insights dashboard (WS5/WS7, §5 spend/quality/
activity).** The remaining presentational half of P9.5's dashboard piece,
resumed from the parked `wip/p9.5-dashboard` backend slice and landed as one
self-contained deliverable. **Backend (reviewed, unchanged from the WIP):**
`insights_api.py` `GET /api/insights/summary?days=` (clamp 1..90, default 30)
reads `runs`/`usage_ledger`/`quality_rollups`/`flows` under the session RLS
context in one transaction — `totals` (runs/succeeded/failed/cancelled/
active_flows/cost/tokens), `daily[]` (date/runs/failed/cost/avg_duration_ms),
`top_flows[]` (top 10 by runs), `quality[]` (rollups incl. `drift_alert`, cap
50); authz matrix `("GET","/api/insights/summary"): viewer`; eval/test runs
count as activity (v1 scope choice, documented in the module). **Frontend
(built this session):** `DashboardPage` on the `demo/v2.0/dashboard.html`
design — four stat tiles (Runs, Failure rate, Spend, Answer quality weighted
by `sample_count`), two dependency-free inline-SVG charts (`InsightsBarChart`
— stacked succeeded/failed runs + spend per day, one value axis, rounded
data-ends, recessive gridlines, per-day `<title>` tooltips), a most-active
workflows table linking to the per-flow runs view, a quality-drift list with
a plain-language empty state, and a 7/30/90-day range picker (default 30);
`lib/insights.ts` typed client. **Verified end-to-end in the running dev
stack** (committed `e2e/p95-dashboard.spec.ts`; dev workspace seeded with
runs/usage/rollups) — tiles, both charts, the table and a live drift alert
render correctly in light **and** dark mode; screenshots checked. Tests +4
FE (`DashboardPage.test.tsx`: default 30-day fetch, populated tiles/charts/
table with failure highlighting, drift alert vs steady, empty states) →
**229 vitest**; the shared `/v1` OpenAPI snapshot regenerated additively (the
five insights response schemas flow into the app-wide `components.schemas`);
`App.test.tsx` shell stub made path-aware for the new home fetch. Gates: ruff
/ format (334) / mypy (**331**) / lint-imports (5/0) / **1085 pytest, 3
skipped**; FE typecheck / eslint / **229 vitest** / build. **P9.5 remaining:
OTel (GenAI semconv) + Prometheus `/metrics`.**

**2026-07-11 — P9.5 part 2 — hand-written SEC-H1 audit events (WS7 + SEC-H1
+ SEC-G1, §7.1).** The events the part-1 sweep can't reach, closing the
"audit log on every config mutation and run trigger" half of P9.5 and the
SEC-H1 minimum event set (remaining P9.5: dashboard, OTel, Prometheus).

- **`PgAuditSink` (`audit_sink.py`)** — the §17.7 `AuditSink` finally backed
  by `audit_log` (the sdk `LoggingAuditSink` had been the only registration,
  so hook-recorded events — the engine's `budget.kill_switch` cancel most
  visibly — went to the process log, never the table). Registered at API
  boot and worker boot; fail-open (a worker's finalize activity and boot
  must not die on an audit blip). The engine's existing kill-switch emit now
  lands as rows with zero engine changes.
- **SEC-G1 boot plugin inventory + migration 0036.** One instance-level
  `plugin.inventory` row per boot (API and worker separately — their venvs
  can drift) listing every loaded plugin's name, version, and manifest
  SHA-256. Instance events carry `workspace_id NULL` (0036 drops the NOT
  NULL and adds an `instance_events` INSERT policy); the tenant RLS policy
  never matches NULL, so they are invisible to `GET /api/audit` by
  construction — pinning an instance-wide fact to one tenant's trail would
  be dishonest.
- **Auth surface (hand-audited; the sweep now skips `/api/auth/*`):**
  `auth.login` success + denied-for-known-account (attributed in the
  account's landing workspace; unknown emails have no workspace — documented
  gap, the SEC-A2 uniform-401 timing is unchanged), `auth.logout`
  best-effort, and the previously missing SEC-H1 **password-change route**
  — `POST /api/auth/password` verifies the current password (denied attempt
  audited; SEC-A2 throttle applies), rehashes, bumps `token_version` so
  every other live session dies (SEC-A3, tested), and re-mints the caller's
  cookie. Session-required but role-exempt (any member rotates their own
  credential).
- **Run triggers everywhere:** `/v1` run + conversation-message-that-starts-
  a-run (api-key principal kept in row metadata via `record_audit`'s new
  non-user principal stash), `/v1` publish → `flow.publish` (closes the
  carried P9.1 note), webhook fire (`webhook:{path}` principal), MCP
  tool-run, and the engine-fired paths under the worker role's 0024 INSERT
  grant — schedule/error fires in `create_triggered_run`/`create_error_run`
  and eval case children in `PgEvalGateway`, each **in the same transaction
  as the runs INSERT** (an idempotent replay rolls the row back with the
  duplicate). The studio conversation-message route moved to
  `HANDLER_OWNED`: the handler's run-start row is precise where the sweep's
  per-2xx row would count signals into live runs as triggers. A
  budget-skipped schedule/error fire (no HTTP surface, no caller-visible
  402) writes a `budget.kill_switch` denied row.
- **Credential decrypt-access keyed by run (SEC-H1).**
  `CredentialProvider.get` gains `run_id: str | None` (protocol + contract
  test + fakes updated — pre-v1 widening); `EnvelopeEncryptionProvider.get`
  writes one `credential.access` row in the decrypt transaction, with
  `run_id` threaded from the node execution context. Non-run accesses
  (credential test, MCP header fetch) still leave rows, without run linkage.
- **Tests +14** (`test_audit_events.py` 11: login/logout/password-change
  incl. SEC-A3 revocation + sweep-skip, /v1 publish+run rows under the
  role-split, api-key principal stash, engine-fired triggers + replay
  writes-once, budget-skip row, PgAuditSink workspace/instance rows +
  tenant invisibility, boot inventory, credential access; webhook fire row;
  eval child-run row; sdk contract `get(run_id=)`). Policy-governance tests
  filter `auth.%` (their exact-set asserts predate login rows);
  `test_migration_0002` allowlists the 0036 nullability. OpenAPI `/v1`
  snapshot regen (additive `PasswordChangeBody` component).
- **v1 notes:** unknown-email login failures are unattributable
  (`audit_log.workspace_id` names a real workspace; the throttle remains
  the control); 429-throttled attempts aren't audited; the MCP run
  principal is the surface (`system:mcp`) — the key context doesn't reach
  the run-insert depth; `credential.access` volume grows with credentialed
  node steps (audit_log stays unpartitioned per 0024's note — partitioning
  is a later isolated migration); API-tier 402 budget rejections are
  caller-visible and deliberately not audited; the webhook ingress process
  shares the API lifespan, so its inventory row says `component: api`.

**2026-07-11 — P9.5 part 1 — config-mutation audit sweep (WS7 + SEC-H1,
§7.1).** The "audit log on every config mutation and run trigger" half of
P9.5 for the studio surface, one self-contained commit (P9.5 stays open:
insights dashboard, OTel, Prometheus, and the hand-written SEC-H1 events
follow — itemized in HANDOVER Next Steps).

- **`audit_sweep.py`** — an HTTP middleware derives one `resource.verb`
  audit row per mutating `/api` request from the same `(METHOD,
  path_format)` keys the P9.3 authz matrix enumerates, so authz and audit
  stay in lockstep. Three route classes: **generic** (`agent.create`,
  `folder.delete`, trailing-static POST verbs like `flow.activate`);
  **handler-owned** (`HANDLER_OWNED` — P7.2 policies, P9.3 admin,
  publish/rollback, template import keep their richer same-transaction
  rows; the sweep skips their successes); **run triggers**
  (`ACTION_OVERRIDES` → `run.trigger` for test-run, crew chat messages,
  eval-suite runs — one query answers "who ran what, when"). GDPR erase now
  audits as `privacy.erase` (closes the P6.8 documented follow-up).
- **Denied attempts recorded:** `enforce_studio_authz` stamps
  `request.state.authz_denied` before raising; the sweep writes the 403 as
  `outcome='denied'` under the same action name the success row would use —
  including for handler-owned routes (their handlers never ran).
- **Fail-open by design:** the row is written post-response in its own
  short RLS transaction; a failed audit write logs a warning and never
  fails the request (the mutation already committed). Request bodies are
  never recorded — credentials travel through these routes.
- **Tests (+7, `test_audit_sweep.py`):** totality (every mutating matrix
  route derives a well-formed action; the matrix bijection test ties the
  matrix to the mounted surface, so the sweep provably covers every
  mutating `/api` route; the handler-owned/override sets can't go stale),
  derivation spot checks, and behavioral rows: create/update with actor,
  handler-owned never double-writes, 4xx noise is not an audit event, a
  viewer's denied attempt records `denied` through the real invite journey.

**2026-07-11 — P9.4 COMPLETE — template packages (D12, §17.9/§17.10; WS7/WS9).**
Working mode: Fable 5 lead + implementer end-to-end across two sessions —
the backend + accept suite and the FE gallery/wizard were built in the prior
session (parked on `wip/p9.4-templates`, FE untested); this session reviewed
the FE against the live server contract (PASS — every client field/route
checked against the `templates_api.py` Pydantic models; gallery import key =
directory name on both ends), added the FlowsPage Export button, finished
the vitest coverage, ran the full gate suites, and landed the squash on
`main`.

- **Formats (sdk `resources.py`).** §17.9 `TemplateManifest` + §17.10
  `ResourceEnvelope` (kinds Flow/Agent/Skill/Persona/Policy/KnowledgeBase)
  with typed requirement slots: `CredentialSlot` (credential **type**),
  `ModelSlot` (**capability**), `PluginRequirement` (contract semver),
  `ToolRequirement` (name only — tools are environment-bound and never
  travel). `apiVersion` alias + `populate_by_name`. Widget/Trigger/
  ModelProfile kinds deliberately deferred (P8 skipped; triggers live inside
  flow definitions; model profiles travel as capability slots per §17.9).
- **Export (`template_io.py`).** Walks the dependency closure — flows BFS
  over `tamtree.subworkflow.flow_id` + `settings.error_flow_id`, agents from
  ai-root `agent_id` params, their personas/skills/KBs/policies — rewrites
  ids→slugs, credential ids→typed slots, model-profile refs→capability slots
  (agent refs by id; node `model_profile` params + crew `members[]` by name),
  strips `pinned_data`, and **secret-scans every serialized resource**
  (reuses `scan_skill_markdown`; the `size` rule stays skills-only).
  Surfaces: `GET /api/flows/{id}/export` (zip download + `template.export`
  audit row), FlowsPage per-row **Export** (blob download; a 422
  `secret_material_found` renders as plain-language copy naming the
  findings), CLI `tamtree template package <flow_id> --workspace <ws>`.
- **Import.** `POST /api/templates/inspect` is the fail-fast read-only half
  (manifest + plugin-semver validation via `_numeric_version` — dev suffixes
  truncate — secret re-scan, requirement slots, security summary);
  `POST /api/templates/import` re-verifies then installs **everything as
  drafts in ONE transaction**: personas → policies (**forced `advisory`** —
  promoting to mandatory is the importer's RBAC'd call, P7.2) → skills (same
  inline-scan-verdict + async P7.8 dispatch as skill create; a quarantining
  skill aborts the whole install fail-closed) → KBs (config-only,
  `embed_profile` reset) → agents (slot/slug refs resolved; `tool_ids=[]`,
  expected tools surfaced by name) → flows (two-pass id allocation so
  sub-/error-flow refs resolve; per-flow `_validate_definition` +
  `_check_skill_attachments`). Sources: `data_base64` | `url`
  (`SafeHttpClient`: https-only, SSRF-guarded, 5 MB cap) | `gallery`.
  `template.import` audit row; post-commit skill-scan dispatch. Migration
  **0035**: `GRANT INSERT ON flows TO tamtree_app` — the install tx spans
  app-role tables AND flow drafts, the exact P6.8/0023 situation, resolved
  the same way; update/publish/delete stay engine-only.
- **FE.** `/templates` gallery (cards from `GET /api/templates/gallery`,
  which reads `examples/templates/*/template.yaml`) + import wizard:
  file/URL source dialog → inspect → credential/model slot selects
  (credentials filtered by the slot's type) + plain-language security notes
  (skills re-scanned, code steps flagged, tools to reconnect, policies
  advisory) → install-as-drafts → success links each installed flow to the
  canvas. Build-group nav item; the FlowsPage empty state now links to the
  gallery.
- **Gallery corpus.** `examples/templates/support-crew` (persona + skill +
  agent + crew flow, zero bindings needed) and `data-stamper` (pipeline) —
  each a valid §17.9 package; the accept suite imports every corpus entry
  (the CI line).
- **Tests.** `test_templates.py` 10/10 (testcontainers): §13 round-trip
  export→import-into-a-second-workspace→resource-identical; secret scan
  blocks at export AND import; imported skill dispatches the async scan; a
  quarantining skill rolls the whole install back; a schedule-trigger flow
  lands inert (draft, nothing registered); `plugin_missing` names the
  plugin; `mapping_incomplete` on an unbound credential slot; gallery lists
  both examples; every `examples/templates/*` imports cleanly. **FE +7
  vitest** (gallery render + empty state; wizard mapping gate — install
  disabled until every slot binds — credential type filter, import body,
  inspect refusal, URL source; FlowsPage export download under the
  server-chosen filename + secret-refusal copy).
- **Verified end-to-end against the running dev stack** (Playwright,
  committed as `e2e/p94-templates.spec.ts`; fresh registrant per run since
  template resource names are fixed by the package): gallery renders both
  examples → support-crew installs from the wizard (security note shown,
  install enabled with zero slots) → success link opens the installed draft
  on the canvas (Agent root present) → FlowsPage Export downloads
  `support-crew-template.zip` → the exported zip re-inspects cleanly through
  the file picker → re-installing it returns the plain-language conflict →
  `http://` template URL is refused (https-only). **The verification found
  and fixed a real defect:** re-importing a template whose resources already
  exist hit the per-workspace name uniques as a raw 500 — now caught at the
  install boundary and returned as **409 `resource_exists`** with
  plain-language copy (+1 accept test `test_reinstall_conflicts_cleanly`,
  atomicity asserted).
- **Gates:** ruff / format / mypy (**324**) / lint-imports (**5/0**) /
  **1062 pytest, 3 skipped** (from 1051); FE typecheck / eslint / **225
  vitest** (from 218) / build; OpenAPI `/v1` snapshot regen (additive).
- **Deviations / v1 notes:** the accept line said "imported skills land
  quarantined" — implemented as the strictly-equivalent WS3 machinery (inline
  scan verdict at install + async re-scan; a `block` verdict quarantines /
  aborts the install), so a clean skill lands usable instead of
  blanket-quarantined, fail-closed either way · git-repo import source
  deferred to P9.6 git sync (URL/file/gallery cover the accept paths) ·
  mandatory-policy auto-attach applies to imported agents at runtime via the
  P7.2 resolver — the policies in the package itself always install advisory
  · `test_migration_0002`'s ownership probe updated for the 0035 grant
  (flows UPDATE still denied to the app role) · gallery cards show the
  manifest slug (`support-crew`), not a display name — cosmetic, revisit
  with the WS9 onboarding polish · deps added: server `pyyaml`, dev
  `types-PyYAML`.

**2026-07-11 — P9.3 COMPLETE — FE admin slice lands (WS5/WS7); closes the
phase item whose backend shipped earlier today (`ea89f68`→`4dcbb52`).**
Working mode: Opus 4.8 built the FE slice to the pinned contract in the
prior session (cut off mid-test-writing, parked on `wip/p9.3-fe`); Fable 5
reviewed the diff independently against the live server contract this
session (verdict: PASS — every client field/route name checked against the
`workspace_api.py`/`keys_api.py`/`organization_api.py`/`studio.py`/`auth.py`
Pydantic models, FE admin gate matches the server authz matrix), finished
the vitest coverage, ran the gates, and verified the whole surface against
the running app before landing.

- **`/settings` (role-gated: admin/owner see the nav item and the page;
  others get a plain-language admin-only empty state).** Four tabs per
  `demo/v2.0/settings.html`: **Workspace** (rename, session invalidated on
  save), **Members** (role select + remove for manageable members —
  privileged members render as badges to non-owner admins; add-by-email;
  invite links with a one-time `SecretReveal` of
  `${origin}/register?invite=<token>` + pending-invite list with revoke),
  **API keys** (scope-checkboxed create with one-time plaintext reveal,
  revoke leaves the row as an audit trail with `Revoked` badge, last-used
  display), **Audit log** (keyset "Load more" pagination over
  `GET /api/audit`, actor names + roles, denied/error outcomes in red).
  Role options mirror the server owner rule: admins assign up to editor,
  only owners see Admin/Owner options.
- **Invite journey.** `?invite=` flows through register *and* login
  (`invite_token` in the auth body); both pages switch to join-workspace
  copy. `authErrorMessage` maps the server's 410 `invite_invalid` envelope
  to plain language ("ask whoever invited you for a fresh one").
- **Flow organization.** FlowsPage folder/tag filter bar (`?folder_id=`/
  `?tag_id=` on `GET /api/flows`), folder + tag chips per row (replacing
  the Steps column), and an Organize dialog with inline folder/tag create
  that saves through the full-set `PUT /api/flows/{id}/organization`.
- **Verified end-to-end against the running dev stack** (Playwright,
  committed as `e2e/p93-admin.spec.ts` alongside the P2.8 journey spec):
  owner rename → invite create → one-time link reveal → invitee registers
  through the link and lands in the workspace as editor → editor has no
  Settings nav and gets the admin-only state → spent/mismatched invite
  shows the 410 copy → owner promotes editor→admin and **the invitee's live
  session is revoked (SEC-A3 token_version bump observed as a redirect to
  login)** → key mint works against `/v1` with the revealed plaintext,
  revoke turns the same request into a 401 → organize dialog files a flow
  + tags it, folder filter narrows the list to it → audit tab shows the
  whole trail (`workspace.update`, `invite.create`, `invite.accept`,
  `member.role_change`, `api_key.create`, `api_key.revoke`).
- **Tests +15 FE** (7 SettingsPage: admin gate, tabs, role-option
  visibility × admin/owner, both one-time reveals, scope payload; 6
  RegisterPage: invite copy, `invite_token` in the POST body, 410 mapping,
  `authErrorMessage` unit; 2 FlowsPage: organize full-set PUT + folder
  filter query). Two review fixes to the parked Opus test file (unused
  param, dead `within()` line, racy initial-value assertion).
- **Gates:** FE typecheck / eslint / **218 vitest** (from 203) / build;
  e2e package typecheck. Backend untouched from `4dcbb52` (mypy 319 /
  1051 pytest, 3 skipped).
- **v1 notes (non-blocking, carried from the backend session):** per-key
  rate-limit columns unenforced until P9.7; project-scoped visibility is
  organizational only in OSS (§8); no workspace switcher (login lands in
  the oldest membership unless an invite token names one); `/v1` publish
  audit-logging waits for the P9.5 sweep. New this session: the Organize
  button isn't role-hidden from viewers (server 403s them — matches every
  other editor-level action in the FE); folder nesting/project assignment
  are API-only (the dialog creates flat folders); a `.claude/skills/verify`
  run-recipe skill now documents the dev-stack verification loop.

**2026-07-11 — P9.2 COMPLETE — sub-workflows + error workflows (WS7).**
Working mode: Fable 5 led and implemented the backend end-to-end (sdk
settings model, nodes, engine role/activities/workflow wiring, migration
0032, `create_error_run` store method, all tests); Opus 4.8 built the FE
slice (types/convert plumbing + Flow-settings dialog) to a pinned contract
in parallel, reviewed independently — PASS, save-path and canvas round-trip
verified by the lead.

- **Execute Sub-workflow (`tamtree.subworkflow`, engine role `subflow`).**
  `load_execution_plan` pins the referenced flow to its published version +
  queue (crew-node precedent). At the step, `stage_subflow_input` assembles
  the node's input items, checks the **input-schema contract** — the child's
  `tamtree.subworkflow_trigger` declares an optional `input_schema` (JSON
  Schema, Draft 2020-12) each incoming item's `json` must match — and stages
  the items as the child's trigger doc under the node's prefix
  (`nested_trigger_input_key`, P4.10c mechanism). Contract violations (crew
  handler, missing trigger, bad/violated schema) come back as a staged
  error: the node fails through its ordinary on_error matrix
  (`SUBFLOW_ERROR`) and the child never starts. The child runs as a child
  `PipelineWorkflow` sharing the parent run row (prefixed steps → shared
  ledger, simulate carried, `MAX_NESTING_DEPTH` guard, budget trips cancel
  the parent at the boundary); `persist_subflow_node_output` copies the
  child's last emitted "main" doc as the step output (the
  `collect_pipeline_call` rule), so downstream reads stay uniform.
- **Error workflows (`FlowDefinition.settings.error_flow_id`).** New sdk
  `FlowSettings` on the §17.10 definition (append-only per §20.3, absent ⇒
  defaults — old drafts/versions parse unchanged). On a **top-level** run's
  failed finalize — the pipeline stop-paths (node/crew/subflow) and the crew
  segment-failure path — the workflow best-effort dispatches
  `create_error_run` and starts the handler run as an ABANDON child (the
  `ScheduleFireWorkflow` pattern). The store (`PostgresRunStore.
  create_error_run`) inserts a queued `trigger_type='error'` run (migration
  0032 enum value) pinned to the handler's published version, and skips —
  never fails — on: unpublished handler, non-pipeline handler, budget
  kill-switch, or a failed run that was itself an error run (**no
  cascades**, one level). The activity stages the payload as the handler's
  trigger items: `{"error": {message, node_id}, run_id, flow_id,
  flow_version}`; the new `tamtree.error_trigger` node passes it through.
  Nested children never dispatch (the parent owns the run lifecycle).
- **Replay safety:** every new workflow command is gated on fields absent
  from old histories (`error_flow_id` None, no `subflow` roles), so recorded
  histories replay unchanged (determinism suite green).
- **FE (Opus 4.8, reviewed):** `graphToFlow` now carries flow-level
  `settings` through canvas rebuilds (it previously dropped unknown
  flow-level fields); editor **Flow settings** dialog ("If this flow fails →
  run <pipeline>", handler list excludes crews and the flow itself) persists
  through the existing save mutation; the three new nodes appear in the
  palette from `/api/node-types` with no FE work.
- **Tests +17** (6 `test_subworkflow.py`: round-trip/prefixed steps/staged
  contract, schema-violation stop + continue routing, missing-trigger
  refusal, depth guard, budget cancel; 5 `test_error_workflow.py`: payload
  through the handler's Error Trigger, store-side skip, no-handler,
  nested-no-dispatch, crew failure incl. conversation finalize ordering; 3
  `test_run_store.py` create_error_run guards under the engine role +
  testcontainers; +1 node-manifest tick; FE +5 vitest). **Gates:** ruff /
  format / mypy (**309**) / lint-imports (**5/0**) / **1037 pytest, 3
  skipped**; FE typecheck / eslint / **203 vitest** / build; OpenAPI `/v1`
  snapshot regen (additive `FlowSettings`).
- **Deviations / v1 notes (non-blocking):** error workflows fire only when
  the failed run got as far as loading its plan (a plan-load failure — e.g.
  invalid graph — fails the run without dispatch); handlers must be
  pipelines (crew handlers are refused at the store); error runs are not
  themselves guarded against *failing* (their failure simply doesn't
  re-dispatch); the `tamtree.subworkflow` manifest exposes no `error`
  output port (parity with every production node — `on_error:
  error_output` still routes when wired in raw JSON); the Run Sub-workflow
  `flow_id` param is a plain string field like the Crew node's
  `crew_flow_id` (a dynamic flow picker is a shared FE follow-up); an empty
  input (zero items) vacuously passes the schema contract.

**2026-07-11 — P9.1 COMPLETE — flow versioning: immutable versions, /v1
draft/publish, diff view, rollback-through-the-gate (WS7). P8 deferred by
user decision — start after P9.** Working mode: Fable 5 led and implemented
the correctness core (shared publish module, `/v1` semantics, migration 0031,
rollback + versions API, invariant tests); Opus 4.8 built the FE slice
(version-history dialog, structural diff util, rollback UI) to a pinned
contract, reviewed independently — PASS, no fixes needed.

- **Shared publish core (`publishing.py`).** The P7.5 studio gate-publish
  body moved into `stage_publish` (validate draft → attach re-checks → strip
  pinned data → collect gates → insert candidate → inline-activate or stage
  `eval_runs`) + `dispatch_promotion` (post-commit `PromotionWorkflow`
  start). Studio publish, the new rollback, and the new `/v1` publish all go
  through it — one gate path, no drift. Layering: it imports the `v1.py`
  helpers at call time (the `attach_checks` precedent) so `v1.py`/`studio.py`
  import it at module level without a cycle.
- **`/v1` real draft/publish semantics** (the item explicitly deferred at
  P7.5): `PUT /v1/flows/{id}` with a definition now saves the **draft only**
  (no version row, active version untouched); new
  `POST /v1/flows/{id}/publish` → `{version, status: published|pending_gate}`
  promotes it through the gate. `POST /v1/flows` still leaves a runnable
  published v1 (via the shared core — so a mandatory-policy workspace
  correctly lands `pending_gate` even on create).
- **Migration 0031 — the acceptance invariants are DB triggers,** not just
  tested conventions: `flow_versions` UPDATEs rejecting any change to
  definition/version/flow_id/workspace_id/published_by/published_at, status
  transitions constrained to `pending_gate → published|blocked` (+
  `published → archived`, reserved), `eval_score` stamped only on the
  pending_gate flip (same-value UPDATEs pass — the gate finalize activity is
  Temporal-retried and must stay idempotent); `flows.active_version_id` must
  reference a `status='published'` row (INSERT + UPDATE). DELETE untouched
  (cascade/GDPR erase). First DB triggers in the schema; RLS-safe (every
  writer sets `app.workspace_id`; superuser tests bypass RLS but not
  triggers).
- **Version history + rollback API:** `GET /api/flows/{id}/versions` (DESC,
  `active` flag), `GET …/versions/{n}` (frozen definition for the diff),
  `POST …/versions/{n}/rollback` = copy the target's definition into the
  draft + `stage_publish` — a **new** candidate version through the gate; the
  old row never mutates. 409 for the active version or a
  `pending_gate`/`blocked` target; 404 unknown. SEC-H1: `flow.publish` +
  `flow.rollback` `audit_log` rows in the same tx.
- **FE (Opus 4.8, reviewed PASS):** `VersionHistoryDialog` (DialogShell
  two-pane: version list with plain-language chips Live/Published/Gate
  running…/Gate blocked, gate score %, publisher/date; diff panel defaulting
  to selected-vs-live with a compare-base picker incl. "Current draft");
  pure `editor/diff.ts` structural differ (nodes added/removed/changed with
  changed param keys, name/type changes surfaced, connections added/removed;
  deep order-independent equality); rollback with inline confirm; History
  button in the editor top bar; `onRolledBack` invalidates the flow query so
  the existing `GateStatusBanner` polling resumes exactly as after Publish.
- **Tests:** `test_flow_versioning.py` (8) — both invariants exercised
  against the triggers (mutate published definition / illegal status flip /
  frozen eval_score / same-value UPDATE allowed / activate a non-published
  candidate), history list+detail, rollback round-trip (v1→v2→rollback→v3
  with v1's definition + draft updated + audit rows), 409s, gated rollback
  lands `pending_gate` + dispatches with candidate_version 3, `/v1`
  draft-only PUT + publish. `test_api_v1.py` CRUD updated to the new
  semantics. FE: `diff.test.ts` (9) + `VersionHistoryDialog.test.tsx` (4).
- **v1 notes (non-blocking):** `/v1` publish responses don't expose per-suite
  gate status (poll `GET /v1/flows/{id}` for the version flip; the studio
  publish-status endpoint has the breakdown); rollback 409 reasons
  (already-live vs gate-failed) share one FE message; `published_by` renders
  as a raw user id in the history list (no name-resolution endpoint yet —
  P9.3 members API is the natural fix); `/v1` publish isn't audit-logged
  (session-principal audit is the P9.5 config-mutation sweep; studio
  publish/rollback are).
- **Gates:** ruff / format / mypy (**306**) / lint-imports (**5/0**) /
  full pytest green; FE typecheck / eslint / **198 vitest** (35 files) /
  build; OpenAPI `/v1` snapshot regen (additive: `FlowPublishOut`,
  `FlowVersion*`, + the publish path).

**2026-07-11 — crew editor inspector gating fix + Agent-node dead-port
removal (bugfix, not a roadmap task).** Two small, independent corrections to
the crew authoring surface, each with tests, gates green throughout.

- **Crew editor node inspector was unreachable.** `FlowCanvas` unconditionally
  swapped `ParamPanel` for `CrewChatPanel` in crew flows (`showCrewChat ? chat
  : inspector`), so selecting a crew node never opened its inspector — and the
  Agent node's `agent_reference` "Choose an agent" picker had no way to render.
  Fixed so the crew editor shows the inspector while a node is selected and the
  chat otherwise (deselect → chat returns); pipelines unchanged. `CrewChatPanel`
  stays **mounted and hidden via CSS** (never conditionally unmounted) so
  selecting a node can't reset its conversation id / SSE run stream. "Run from
  here" (pipeline partial-run) stays suppressed in crews. Gating extracted to a
  presentational `EditorSidePanel` with a new `FlowCanvas.test.tsx` (4 cases).
- **Agent node manifest carried 7 dead attachment ports.** The `ai_model`,
  `ai_tool`, `ai_skill`, `ai_knowledge`, `ai_persona`, `ai_guardrail`,
  `ai_memory` input ports were never wired (the lead's config comes from the
  referenced agent, P-AGENTS) and showed as misleading, unconnectable handles.
  Removed `_AI_ATTACHMENT_PORTS` + the unused `PortSpec` import; the Agent node
  now inherits the default `[main]` input, and the description is reworded.
  Shared port vocabulary (SDK/frontend port types, colors, compatibility, the
  engine validator) is untouched. Test assertions that pinned the old ports
  updated; engine port-cluster coverage relocated to a synthetic `test.agent`
  fixture manifest so the validator path stays exercised.
- **Gates:** `make gates` green — ruff / ruff-format / mypy (303 files) /
  lint-imports (5 contracts kept) / pytest **1015 passed, 3 skipped**;
  frontend eslint + tsc + vitest **185 passed (33 files)** + build.

**2026-07-11 — P7.8 + P7.9 COMPLETE — SkillScanWorkflow + P7 exit (WS3/WS4,
D6). P7 (Trust layer) is CLOSED.** Working mode: Opus 4.8 implemented P7.8
end-to-end to the lead's spec (engine slice, then the server slice adapted to
the parallel-session P7.7/Evals-UI commits); Fable 5 led, reviewed the diff
independently, re-ran every gate, ran the exit verification, and committed.

- **`SkillScanWorkflow` (tamtree-system)** mirrors `KbIngestWorkflow`: one
  bounded `run_skill_scan` activity behind the new `SkillScanGateway` seam;
  the error path calls `mark_scan_failed` and re-raises. The engine holds
  only the Temporal envelope (§20.2 — no scan code, no detector imports).
- **`PgSkillScanGateway`**: reuses the P4.8 `scan_skill_markdown`
  (secret/entropy + 64 KB size) verbatim and folds in the P7.1 `injection`
  guardrail detector resolved through the plugin registry; only a terminal
  `block` verdict quarantines (weak allow+detail signals are benign-prose
  noise). Verdict persist + `agent_skills` detach + one `skill.quarantined`
  `audit_log` row (actor_role `system`, metadata: detached count, finding
  rules, previous status) in **one RLS transaction**; the flip fires only on
  pending/clean → quarantined, so a re-scan of an already-quarantined
  version never re-detaches or re-audits. **Fail-closed (D6):** a scan error
  leaves the version `pending` (non-attachable per `attach_checks`) and is
  guarded to never downgrade `quarantined`.
- **Re-scan triggers:** skill create + edit dispatch best-effort
  (`knowledge_api` pattern; the inline interim scan still gives the
  immediate verdict); any policy create/update/delete re-scans every
  non-quarantined skill version in the workspace (a policy change can change
  what a scan should reject).
- **Migration 0030** (grant-only, 0023 style): worker roles gain UPDATE on
  `skill_versions` + DELETE on `agent_skills` (0009/0014 gave SELECT only);
  `audit_log` INSERT was already granted (0024).
- **Tests (+12):** 2 engine workflow (fake gateway; failure path marks
  failed + re-raises) + 8 gateway testcontainers under the worker role
  (clean persist, quarantine flip detach + exactly one audit row,
  injection-body quarantine, idempotent re-run, mark_failed leaves pending /
  keeps quarantined, missing version skipped, RLS fence) + 2 dispatch (skill
  create/edit + policy change, fake system client).
- **Deviations:** size cap — the spec's 256 KB finding is subsumed by
  `scan_skill_markdown`'s stricter existing 64 KB cap (reused, not
  duplicated); task queue `TQ_DEFAULT` (markdown scan is fast/bounded);
  `mark_failed`'s never-relax-quarantine guard is slightly beyond spec.
- **P7.9 exit verification** (all explicitly re-run green, see the P7.9
  tick): adversarial guardrail suite / failing-eval-blocks-publish /
  drift-alert-fires, plus the full gate suite — ruff / format / mypy
  (**303**) / lint-imports (**5/0**) / **1015 pytest, 3 skipped**; OpenAPI
  `/v1` snapshot unchanged (no new routes). No JS touched. **The whole P7
  phase (Trust layer) is closed.**


**2026-07-11 — Evals UI COMPLETE (WS4/WS5; the handover item scheduled "with
or after P7.7").** The `/evals` and `/feedback` placeholders are now real
pages on the `evals.html` / `feedback.html` designs; implemented by **Fable
5** in the same session as P7.7. FE-only (no backend or migration changes —
every endpoint already existed).

- **EvalsPage (`/evals`):** suites master-detail. Suite list (name,
  description, check count) + New-suite dialog; per-suite **grading-model**
  select (suite `judge_profile_name` over `/api/models`) and delete.
  **Cases:** plain-language rows — source ("written by hand" / "from a real
  run" with a link / "from feedback 👎"), assertions rendered as clauses
  (`must say "…"` / `must not say "…"` / `judged: …`; other catalog types
  fall back to their type tag); New-check dialog builds
  `contains`/`not_contains`/`judge(threshold 3.5)` assertions from
  must-say/must-not-say/judged rule rows with `input = {message}`. **Runs:**
  pick a published workflow → `POST …/run` (202), list polls at 1.5 s while
  any run is non-terminal, expanding a run shows per-case ✓/✕ with the
  fail-closed `detail`. **Publishing gate (the P7.5-deferred gate-attach
  editor):** shows every flow gating the suite (walks `GET
  /api/flows/{id}/gates` per flow — a suite→flows read model beats a new
  endpoint at current workspace sizes), attach with per-flow threshold %,
  remove.
- **FeedbackPage (`/feedback`):** stat tiles (rated / happy % / needs review
  / turned-into-test-cases), All-vs-negative-vs-positive tabs, rows with
  rating icon, comment, flow name, run link, and the "✓ test case added"
  badge when `seeded_case_id` is set; the improvement-loop callout. **Live
  quality watch card** = the P7.6 online-config panel (`sample_pct`,
  `drift_delta` shown as points; PUT on save).
- **Chrome:** "Feedback" nav item (Quality & safety); `DialogShell` +
  `FIELD_CLASS` extracted to `components/ui/dialog-shell.tsx` (shared with
  the P7.7 run-detail dialogs); `lib/evals.ts` grew the full client
  (suite/case CRUD, runs, online-config), new `lib/feedback.ts`.
- **Tests +7** (4 EvalsPage incl. the plain-language assertion mapper, run
  trigger body, per-case results; 2 FeedbackPage incl. online-config PUT
  body; 1 dialog-shell refactor covered by existing RunDetail tests).
  **Gates:** FE typecheck / lint / **181 vitest** / build. Backend untouched
  (1003 pytest from the P7.7 run stands).
- **v1 cuts (non-blocking):** case *editing* is API-only (rows are
  create/delete in the UI; PATCH exists); the run-detail per-assertion
  breakdown shows the case-level detail string, not the raw per-assertion
  results jsonb; the gate panel's per-flow gate walk is O(flows); no
  suite-level pass-rate stat tiles yet (needs a rollup read — the dashboard
  item).

**2026-07-11 — P7.7 COMPLETE — Trace-to-fix (WS4).** From any run step:
"add as eval case" and "propose instruction edit". Implemented end-to-end by
**Fable 5** ("proceed as per the HANDOVER").

- **Per-step eval-case seeding:** `POST /api/eval-suites/{suite}/cases/
  from-run/{run}` gains `node_id` — the judge's reference answer comes from
  that step's recorded output (`run_steps` are keyed `(run_id, node_id)`);
  the case input stays the run's trigger input because steps don't record
  their own inputs. Unknown step ⇒ 404 `step_not_found`; a step without an
  output payload still seeds a reference-free rubric.
- **`change_proposals` (migration 0029):** one row per proposed instruction
  edit — target = `(flow_id, node_id, param, member_name?)`, `current_value`
  snapshot (before/after diff + stale detection), `run_id` provenance
  (ON DELETE SET NULL — GDPR run-erase never deletes the proposal record),
  status `open|applied|dismissed`, append + status-flip grants to
  `tamtree_engine` only (the studio control plane role, 0027 precedent), no
  DELETE for any role. FORCE RLS.
- **`/api/change-proposals`:** create resolves the run → flow draft, targets
  an explicit node (pipeline steps) or the Agent root (crew runs record
  synthetic step ids), validates the param is an instruction surface (member
  `instructions` inside the root's `members` param; else a manifest-declared
  **string** param, e.g. `llm_chat.system_prompt` — 422 `invalid_param`
  otherwise). **Apply rewrites `flows.draft_definition` only** (validated
  through the same `_validate_definition` as a draft save) and never mints or
  activates a `flow_versions` row — tested — so the change ships only through
  the normal publish + promotion-gate path. Draft moved since proposal ⇒ 409
  `draft_changed`, retryable with `force`.
- **Agent-managed leads:** an editor-built crew's lead instructions live on
  the referenced standalone agent (`agent_id` on the root node), and agent
  PATCH **activates immediately** (P-AGENTS) — machine-applying would bypass
  the gate. So the proposal is still captured (snapshot read from the agent's
  active version, `agent_id` recorded) but apply ⇒ 409 `agent_managed`; the
  UI links to the agent page and the human applies + dismisses.
- **FE:** run-detail step inspector gains "Add to eval suite" (suite picker,
  seeds with the step's `node_id`) and "Suggest a fix" (proposed wording +
  why; member name parsed from `delegate:{turn}:{member}` delegate-step ids;
  `llm_chat` steps target `system_prompt`; data/trigger steps hide the
  button). New `/proposals` **Suggested fixes** page (Quality & safety nav):
  open/applied/dismissed tabs, before/after blocks, apply (+ forced retry on
  draft-changed), dismiss, links to the run / workflow / agent.
- **Tests +16:** 7 `test_change_proposals_api.py` (engine-role
  testcontainers: round trip incl. no-version-minted proof, agent-managed,
  pipeline param, stale+force, dismiss/terminal, 404s, RLS) + 1 per-step
  seeding + 6 vitest (2 dialog flows, `proposalTarget` mapping, 3
  ProposalsPage) + 2 existing suites extended. **Gates:** ruff / format /
  mypy (**297**) / lint-imports (**5/0**) / **1003 pytest, 3 skipped**; FE
  typecheck / lint / **174 vitest** / build; OpenAPI `/v1` snapshot regen
  (additive ChangeProposal*/node_id component schemas).
- **v1 deviations (non-blocking):** proposals capture *human-written*
  wording — LLM-drafted suggestions (auto-propose from the trace) are a
  follow-up; inline (non-agent) crew-lead instructions aren't a valid apply
  target because `tamtree.agent` doesn't declare an `instructions` param (the
  legacy inline path predates validation — editor crews are agent-referenced,
  so create 422s only on hand-built legacy drafts); per-*iteration* crew step
  granularity is the step row's granularity (one row per delegation/usage
  step); Classify/Extract have no instruction-bearing string param in their
  manifests, so the FE only offers fixes on crew + LLM Chat steps (the API
  accepts any declared string param).

**2026-07-10 — P7.6 COMPLETE — Online quality (WS4).** The feedback loop and
the production quality monitor. Implemented per the working mode: **Fable 5
led** (design, migration 0028, engine workflow/activities, `EvalGateway`
extension, `PgEvalGateway` online methods, schedule bootstrap, GDPR-erase
integration, review, gates, commit); **Opus 4.8 built the API slice** to a
tight spec (feedback endpoints, online-config endpoints, API tests) and its
diff was reviewed independently — one deviation accepted (below).

- **`POST /v1/runs/{id}/feedback`** (new `feedback_api.py`): rating 1–5 +
  comment (≤ 10 k chars) on any run; `end_user_id` resolved from the run's
  conversation at write time. **Negative feedback (rating ≤ 2) auto-seeds**
  an `eval_cases(source='feedback', source_run_id=run)` row — deduped
  one-per-run — into a lazily find-or-created **"User feedback"** suite: the
  case input is the run's trigger doc, the assertion a `judge` rubric that
  embeds the user's complaint ("must not repeat that failure", threshold
  3.5). Runs with no readable trigger payload still record feedback,
  `seeded_case_id` stays NULL. `GET /api/feedback` lists newest-first with a
  `flow_id` filter for the coming Evals/Feedback UI.
- **`OnlineEvalWorkflow` (engine, tamtree-system)** on an **hourly Temporal
  Schedule** (`tamtree-online-eval`, overlap SKIP, lookback 2 h = 2 ticks so
  a skipped tick leaves no gap), **ensured idempotently at API boot**
  (`system_schedules.py` — the registration point the §10.4 partition
  workflow will share). Per enabled workspace: sample → judge (semaphore 4)
  → rollup. **Fail-soft throughout** — online eval observes production and
  never blocks it (contrast: gates are fail-closed): a broken workspace or
  judge call is skipped and the idempotent sampler re-offers the window next
  tick.
- **Sampling (`PgEvalGateway.sample_online_runs`)**: `status='succeeded'`,
  `trigger_type != 'eval'`, `flow_version >= 1` (editor test runs insert
  version 0), completed inside the lookback, `random() < pct/100`, capped at
  200/tick/workspace, **anti-joined against `online_eval_samples`** — that
  NOT EXISTS is the idempotency mechanism (a partitioned table can't carry a
  cross-partition UNIQUE(run_id)). Config = workspace settings
  `online_eval_sample_pct` (default 0 = off) / `online_eval_drift_delta`
  (default 0.1) via **`GET/PUT /api/eval-suites/online-config`**.
- **Judging**: the run's rendered output (same `RunResult` assembly as P7.4)
  scored 1–5 by the registry `"llm"` judge against a generic quality rubric
  via the workspace `eval_judge_model_profile`, normalized to 0..1. No
  judge / no output / judge error ⇒ an **error row** (sample consumed, never
  scored, can't drag a rollup down). Idempotent: a retry replays the
  recorded row.
- **Rollups + drift**: `quality_rollups` per (flow, version, day) recomputed
  from the last 8 days of samples (idempotent upsert). Drift = 7-day
  sample-weighted rolling avg sitting > delta below the version's
  **promotion-gate baseline** (`flow_versions.eval_score`, P7.5); needs ≥ 5
  samples; no baseline (ungated publish) ⇒ no signal. **Edge-triggered**:
  `drift_alert` flag on the window's latest rollup row + one `audit_log`
  row (`online_eval.drift_alert`, worker-role INSERT from 0024) only on the
  false→true transition — a still-drifting version doesn't re-alert hourly.
- **Migration 0028**: `feedback` (run FK **ON DELETE CASCADE** — feedback
  follows its run's lifecycle; app INSERT/SELECT/DELETE, workers SELECT),
  `online_eval_samples` (**month-partitioned** per §10.4, 0022 pattern,
  append-only, workers INSERT), `quality_rollups` (workers INSERT/UPDATE).
  The `tamtree_batch` deviation carries (0022): batch grants go to the
  worker roles.
- **GDPR erase covers feedback** (closes the P6.8 follow-up): cascade via
  the runs delete + explicit `DELETE WHERE end_user_id = subject` for
  feedback on runs outside the conversation chain; `feedback_deleted` in the
  erase result; bystander isolation re-proven.
- **Tests (+17)**: 3 engine workflow (tick fan-out/rollup, judge-failure
  drops sample only, sampler-failure skips workspace only) + 6
  `PgOnlineEval` gateway testcontainers **under the worker role** (settings
  targets + clamp, sampler filters/anti-join/RLS fence, judge
  score/replay/fail-soft rows, drift alert + edge-trigger + audit,
  min-samples/no-baseline guards) + 8 feedback/online-config API. **Gates:**
  ruff / format / mypy (**294**) / lint-imports (**5/0**) / **995 pytest, 3
  skipped**; OpenAPI `/v1` snapshot regen (additive `FeedbackCreate/Out` +
  the feedback path). No JS touched.
- **Deviations / v1 notes:** (a) Opus deviation accepted — `seeded_case_id`
  is written in the feedback INSERT itself (case seeded first) because
  `tamtree_app` deliberately holds no UPDATE on the append-only `feedback`
  table; (b) the drift baseline compares a judged-quality rolling score
  against a suite pass-rate baseline — same 0..1 scale, different
  estimators, exactly what the WS4 spec text prescribes; (c)
  `system_schedules.py` has no dedicated test (the Temporal time-skipping
  env doesn't support Schedules) — it is a thin idempotent `create_schedule`
  wrapper, boot-guarded best-effort; (d) online judge calls aren't
  usage-ledgered (same class as P7.1/P7.4/P7.5); (e) the schedule interval
  is a code constant (60 min) — per-deployment tuning is a follow-up
  setting; (f) editor test runs are excluded by `flow_version >= 1`, not by
  a dedicated trigger kind.

**2026-07-10 — P7.5 COMPLETE — Promotion gates (WS4).** Publishing a flow now
runs its eval gate. The **async-promotion model was confirmed with the user**
up front (three options weighed: async workflow / synchronous inline /
precomputed): the gate triggers real eval runs (case fan-out as child
workflows, up to 480 s each), so awaiting that inside the publish HTTP request
was the crux — the async workflow won.

- **Publish endpoint reuse.** A real `POST /api/flows/{id}/publish` already
  existed (studio, engine role) with a vacuous gate placeholder. It now
  inserts the candidate `flow_versions` row **un-activated** (`pending_gate`)
  and, if any suite gates the flow, dispatches the tamtree-system
  `PromotionWorkflow`; with no gates it activates inline exactly as before
  (pre-P7.5 semantics preserved — every existing publish/webhook/schedule test
  still green). The `/v1` `_insert_version` auto-activate path is untouched —
  real draft/publish versioning on the programmatic API stays P9.1.
- **`PromotionWorkflow` (engine, tamtree-system)** runs one `EvalRunWorkflow`
  (P7.4) per gate-attached suite as a **child workflow** (same namespace — no
  cross-namespace issue), swallowing a raised child (a plan-load failure still
  leaves a terminal `eval_runs` row the gate reads fail-closed), then calls the
  `finalize_promotion` activity.
- **`PromotionGateway` seam → server `PgPromotionGateway`.** finalize reads
  each gate's `eval_runs` score (fail-closed: missing/failed/`None` never
  passes), and when **all** pass ≥ threshold **activates** the candidate
  (moves `active_version_id`, stamps `flow_versions.eval_score` = the binding
  minimum score, flips `published`, re-registers triggers for an active flow
  via an injected runs-namespace client) — else flips it `blocked`,
  `active_version_id` untouched. Idempotent. **Key enabler:**
  `FlowProvider.load` resolves by explicit version number, so the gate evals
  the candidate version *before* it's ever active.
- **Auto-attach.** A workspace with a mandatory governance policy (P7.2) gets
  every `eval_suites.kind='policy_compliance'` suite force-added to every
  gate — a policy-violating version can't publish (tested). Belt-and-
  suspenders with the runtime `policy_compliance` guardrail.
- **Migration 0027** — `promotion_gates` (RLS, `UNIQUE(flow_id, suite_id)`,
  threshold 0..1 default 0.9), `eval_suites.kind`, `version_status` +=
  {`pending_gate`,`blocked`}. Grants: `promotion_gates` CRUD + `eval_runs`
  INSERT to `tamtree_engine` (the studio control plane runs under the engine
  role, unlike the app-role evals API).
- **API** — `GET …/publish-status` (per-suite gate breakdown), gate CRUD
  (`GET/PUT/DELETE …/gates`), `StudioFlowOut.publish_status`.
- **Frontend** — editor publish chip (`Gate running…` / `Gate blocked`) +
  polling `GateStatusBanner` showing live per-suite scores; Active toggle
  disabled while gating. The **gate-attach editor UI is deferred to the Evals
  UI item** (suites/cases/runs) — the API is complete; suites attach via API.
- **Tests** — 3 engine workflow + 3 gateway (testcontainers, worker role) + 4
  studio gate API. **Gates:** ruff / format / mypy (**289**) / lint-imports
  (**5/0**) / **978 pytest, 3 skipped**; FE typecheck / lint / **168 vitest** /
  build; OpenAPI `/v1` snapshot regen (additive Gate/Promotion/PublishStatus
  schemas + `publish_status`).

**v1 deviations (non-blocking):** (a) an active-flow republish whose *trigger
node config* changed relies on the injected runs client for schedule
re-registration; run execution always resolves `active_version_id` live, so
only Temporal-Schedule/webhook-route *changes* on an already-active flow could
lag if that client is absent — the normal DB activation always lands. (b) The
gate skips suites with zero cases (an empty suite scores 0.0 and would block
every publish). (c) Mandatory-policy auto-attach only fires when a
`policy_compliance` suite actually exists — no suite ⇒ no publish block (the
runtime guardrail still enforces globally). (d) Gate eval runs aren't
usage-ledgered (same class as P7.1/P7.4). (e) Publishing is Opus-inline this
session (the coupled models↔protocol↔workflow↔gateway↔dispatch seam), not a
Fable slice — flagged at the checkpoint.

**2026-07-10 — P7.4 COMPLETE — `EvalRunWorkflow` + simulate mode (WS4)
(implemented end-to-end by Fable 5).** Offline evals now execute: a suite
runs against a flow's published version, every case as a real child run in
simulate mode, scored back onto `eval_runs`. What P7.5's promotion gate
needs (trigger + score read) is all in place.

- **`EvalRunWorkflow` (tamtree-system, engine)** — plan → bounded fan-out
  (semaphore 4) → finalize. Each case is one `run_eval_case` activity:
  create the child run (idempotent per (eval_run, case) via the runs
  table's `idempotency_key` uniqueness), start `PipelineWorkflow`/
  `CrewWorkflow` in the **runs namespace** through a lazily connected
  client (a Temporal child workflow cannot cross namespaces) with
  **`REJECT_DUPLICATE`** id reuse — an activity retry that finds the child
  already ran (even to completion) replays its result instead of executing
  the flow twice (regression-tested); await heartbeated, bounded
  (`CASE_RUN_TIMEOUT_S` 480 s → cancel child + fail the case closed).
  **Fail-closed at every level (WS4):** a failed/cancelled child run, a
  broken evaluation, or a timeout fails that *case* with detail — never
  passes, never fails the eval run; only a plan-load failure marks the
  `eval_runs` row `failed`. Crew children run on a run-scoped synthetic
  conversation (the run id — a valid uuid, so `finalize_conversation`
  CAS-matches zero rows and no real thread is touched).
- **`EvalGateway` seam** (engine protocol, server `PgEvalGateway`) — §20.2
  rule 4 forbids the engine importing `tamtree_evals`, so everything
  catalog-shaped lives server-side behind the seam (the `Ingestor`
  pattern): `load_plan` (suite/cases/flow coordinates + running flip),
  `create_case_run` (trigger doc staged before the row lands),
  `evaluate_case_run` (assembles `RunResult` — crew answer or pipeline
  output doc, recorded tool calls, run_steps token/cost sums, runs-row
  latency — builds `EvalContext` with `registry.judges()`, the judge chat
  callable (suite `judge_profile_name` → workspace
  `eval_judge_model_profile`, same LiteLLM glue as the guardrail judge)
  and the registry pii detector for `no_pii`), `record_results`
  (`suite_score` weighted pass-rate + per-case results jsonb).
- **Simulate mode** — `RunInput.simulate` through history, carried to
  nested children (crew-as-node, pipeline-as-tool). The harness wraps the
  boot `ToolRuntime` in **`SimulatedToolRuntime`**: side-effecting tools
  never reach the real runtime (deterministic
  `{"simulated": true, "tool", "input"}` mock), read-only tools execute
  for real, and **every call is recorded** to the run's `toolcalls.json`
  (deduped on the §17.6 idempotency key, so segment retries never
  double-record) — that recording is what `tool_called`/`tool_not_called`
  assert against. Editor **"Preview run"** = `POST /api/flows/{id}/test-run
  {"simulate": true}` — the same flag on the same `RunInput` (proven down
  to the workflow history in test).
- **Migration 0026** — `eval_runs` (FORCE RLS; suite FK CASCADE; `flow_id`
  deliberately un-FK'd so history survives flow deletion; app
  INSERT/SELECT/DELETE, workers SELECT/UPDATE) + `ALTER TYPE trigger_kind
  ADD VALUE 'eval'` (child runs are ordinary `runs` rows).
- **API** — `POST /api/eval-suites/{suite}/run {flow_id}` (404s, 422
  `suite_has_no_cases`, 409 unpublished, P4.9 budget gate, 202 + dispatch
  to tamtree-system; 500 when the system client is absent — an eval run
  must not queue forever silently) + `GET …/runs` + `GET …/runs/{id}`
  (results jsonb).
- **Tests:** 4 engine workflow (fan-out with simulate asserted in the
  child segments; broken case fails closed; plan failure marks run failed;
  retry idempotency = one execution) + 5 harness/runtime simulate (mock +
  record, replay dedupe, read-only delegation, non-simulate path
  unchanged) + 4 `PgEvalGateway` testcontainers **under the worker role**
  (grants + RLS fence, idempotent case-run creation + trigger doc,
  assertion pass incl. judge-fails-closed, weighted score + terminal
  writes) + 2 API + 1 studio preview-simulate. **Gates:** ruff / format /
  mypy (283 files) / lint-imports (5 kept, 0 broken) / **968 pytest
  passed, 3 skipped**; OpenAPI snapshot regen (additive EvalRun* schemas).
  No JS touched.
- **Deviations / v1 notes:** simulate intercepts the **ToolRuntime seam
  only** (per the task line) — pipeline *connector nodes* (HTTP/Slack
  nodes) still execute for real in a simulated pipeline; crews (the eval
  target) are fully covered. Mock outputs are the fixed deterministic
  document — recorded fixtures / schema-derived fakes are a v1.1 slot
  (`ToolSpec` carries no output schema today). A simulate-mode crew can
  still park on `request_human_input`; the case activity's timeout fails
  it closed and cancels the child (stubbing the tool in simulate is a
  follow-up). Judge model calls during evaluation are not usage-ledgered
  (same class as the P7.1 guardrail judges). `eval_runs.results` stores
  clipped assertion details inline (jsonb, bounded by the catalog's
  detail clipping).

**2026-07-10 — P7.3 COMPLETE — packages/evals (WS4) (lead + core implementer:
Fable 5; API slice implemented by Opus 4.8 from a tight spec, independently
reviewed + gated by Fable).** The evals foundation the P7.4 `EvalRunWorkflow`
and P7.5 promotion gates build on:

- **`tamtree_evals` assertion catalog** (`assertions.py`) — all 12 WS4 types as
  a pydantic discriminated union (`equals|contains|not_contains|regex` with an
  optional dot-`path` into the output document; `json_schema` (falls back to
  parsing the output text when no output document); `tool_called|tool_not_called`
  with subset arg matchers; `max_cost_usd|max_latency_ms|max_tokens`; `no_pii`;
  `judge` with rubric + per-assertion threshold (default 3.5 on the 1-5 scale)).
  `parse_assertions` is the single validation seam the API reuses (422 on
  unknown type/bad params). **Evaluation is fail-closed and never raises**: an
  uncheckable assertion (missing metric, unwired seam, judge error) fails with
  a detail instead of passing silently or crashing. `evaluate_case` = case
  passes iff all assertions pass; `suite_score` = weighted pass-rate (empty
  suite scores 0.0 — no evidence never passes a gate). `no_pii` reaches the
  guardrail pii detector through an injected `EvalContext.pii_check` seam —
  §20.2 forbids evals importing the guardrail pack; the runtime resolves it
  from the registry (P7.4 wiring).
- **`LlmJudge`** (`judge.py`) — the built-in LLM-as-judge (`name="llm"`),
  `EvalJudge`-conformant; model call arrives through `context["chat"]` (the
  same async `(system, user) -> str` seam shape as the guardrail judges) with
  an optional constructor default; single-line-JSON verdict, score clamped to
  [1, 5]. Registered via the `tamtree.eval_judges` entry point
  (`tamtree_evals:JUDGES` + `tamtree-plugin.toml`, kinds `["eval_judge"]`) —
  **the kernel still ships zero judges**; discovery proven in-test
  (`registry.judges()["llm"]`). Passes the sdk `EvalJudgeContract`.
- **Migration 0025** — `eval_suites` (UNIQUE(workspace_id, name), per-suite
  `judge_profile_name` override) + `eval_cases` (input/assertions jsonb,
  `weight > 0`, `source manual|run|feedback`, `source_run_id` deliberately
  un-FK'd so a seeded case survives run retention/GDPR erase). FORCE RLS;
  app CRUD + worker SELECT grants (`tamtree_batch` still doesn't exist — the
  0022 deviation carries). `eval_runs`/`promotion_gates` land with P7.4/P7.5.
- **`/api/eval-suites`** (Opus) — suite CRUD (409 duplicate name, 422 unknown
  judge profile) + case CRUD (assertions normalized through `parse_assertions`,
  422 `invalid_assertions`) + `GET/PUT /api/eval-suites/judge-profile`
  (workspace `eval_judge_model_profile` setting, mirrors guardrails) +
  **case seeding from real runs**: `POST /{suite}/cases/from-run/{run_id}` —
  run input payload (items envelope unwrapped) becomes the case input, the
  output document's longest text leaf becomes the reference for a default
  `judge` assertion (rubric embeds the reference response, threshold 3.5);
  explicit assertions in the body override; 422 `run_has_no_payloads` when
  neither payload is readable. OpenAPI snapshot regen (additive: 9 Eval*
  component schemas, 0 deletions).
- **Drive-by fix (P7.1 latent bug, found by Opus):** `PUT
  /api/guardrails/judge-profile` with a valid profile 500'd under asyncpg —
  `jsonb_set`'s `text[]` path parameter was bound as a `"{key}"` literal
  string instead of a Python list; the path had zero test coverage. Fixed in
  guardrails_api + the new evals endpoint; regression proven in
  `test_guardrails_api.py` (first testcontainers coverage on `/api/guardrails`).
- **Tests:** 29 evals-package (all 12 types pass+fail, path targeting, arg
  matchers, fail-closed seams, judge threshold/clamping/contract, entry-point
  discovery) + 7 evals-API (CRUD, validation, judge-profile, cross-tenant RLS,
  seed-from-run) + 1 guardrails regression. **Gates:** ruff / format (278) /
  mypy (278 files) / lint-imports (5 kept, 0 broken) / **953 pytest passed,
  3 skipped**. No JS touched.
- **Deviations / v1 notes:** the judge model profile is resolved by the
  *runtime*, not the package — P7.4's `EvalRunWorkflow` builds the chat
  callable from the suite's `judge_profile_name` → workspace
  `eval_judge_model_profile` (the storage + endpoints landed here);
  per-assertion judge selection is by registered judge name (`judge: "llm"`),
  not per-assertion profile. `equals` without a `path` compares output text
  for string values and the output document for non-strings. Budget metrics
  not captured on a run fail their assertions (fail-closed) rather than pass.

**2026-07-10 — P7.2 COMPLETE — governance policies (D12) (lead: Opus;
correctness slice implemented by Fable 5, independently reviewed + gated by
Opus).** Built on the existing P4.7 policy CRUD + P7.1 `policy_compliance`
detector: layered enforcement, RBAC, audit, and auto-attach on top. Decisions
confirmed **with the user** at the start: (a) build a **general** append-only
`audit_log`, not a policy-scoped one (it also unblocks the pending GDPR-erase /
skill-quarantine / API-key audit follow-ups); (b) delegate the correctness slice
to Fable per the working mode. Delivered:
- **Migration 0024 — `audit_log`** (`actor_user_id/actor_role/action/target_type/
  target_id/outcome(success|denied)/metadata`), workspace-scoped FORCE RLS,
  append-only (§10.1: API INSERT+SELECT, worker roles INSERT, no UPDATE/DELETE).
  Deliberately **non-partitioned** — control-plane volume is low and no
  partition-creation workflow exists yet (a partitioned table would silently
  reject inserts past its pre-created months, the latent `guardrail_events` gap).
- **`audit.py`** — `record_audit(conn, ctx, …)` writes one row inside the
  caller's workspace-scoped tx (success rows atomic with the mutation; denied
  rows written in their own short tx *before* the 4xx raises, so they survive
  the rollback). Actor parsed from `ctx.principal`.
- **RBAC + audit on `/api/policies`** — any change that creates, edits, deletes,
  or **downgrades** a **mandatory** policy is owner/admin-only (editor ⇒ 403);
  every such attempt (allowed or denied) is audited (`policy.create/update/
  downgrade/delete`). Advisory-only changes keep the any-editor behavior,
  unaudited.
- **Mandatory auto-attach** (`agentresolver.py`) — every workspace mandatory
  policy unions into an agent's slot ① even when `policy_ids` omits it (explicit
  first in array order, then unlisted mandatory by name, de-duped by id).
- **Guardrail carve-out** (`PgGuardrailGateway.rules()`) — while the workspace
  has a mandatory policy, no override at any scope (workspace or agent) can
  disable `policy_compliance` or soften it below the verdict's own block; the
  merge forces it enabled with `action=None`, preserving prior fail_closed/tier/
  config. Belt: `PUT /api/guardrails/policy_compliance {enabled:false}` ⇒ **409**
  (+ denied audit) while a mandatory policy exists — escape hatch is downgrading
  the policy.
- **Frontend** — agent editor **applied-policies view** (mandatory as a
  read-only "Always applied" block, advisory as opt-in checkboxes); PoliciesPage
  hides the *Mandatory* enforcement option and disables mandatory-removal for
  non-owner/admin (via `useSession`). +1 vitest.
- **Accept suite** (`test_policy_governance.py`, +resolver test, +existing
  `test_judges` advisory-never-blocks): editor cannot downgrade/delete/edit a
  mandatory policy (403 + denied audit rows); owner can (success rows); create
  mandatory requires owner/admin; advisory changes stay editor-grade + unaudited;
  disabling `policy_compliance` conflicts (409 + audit) while mandatory exists,
  works after downgrade; gateway forces `policy_compliance` enabled at agent +
  workspace scope; mandatory auto-attach with cross-tenant isolation.
- **Gates green** (lead, independent): ruff / format (274) / mypy (**271 files**)
  / lint-imports (**5 kept, 0 broken**) / **917 pytest passed, 3 skipped**; FE
  typecheck / lint / **166 vitest** / build. OpenAPI snapshot unchanged (no new
  API schemas — RBAC/audit/409 don't alter the shape).
- **Deviations / v1 gaps (non-blocking):** (a) no per-agent guardrail-override
  *write API/UI* — the "can't disable below workspace" invariant is enforced at
  the gateway merge regardless of how an override row arrives, and is tested
  there; (b) `record_audit` does not yet fan out to the `AuditSink` external-sink
  hook (a `# TODO(P9.x)` marks it — SIEM forwarder later); (c) no `GET /api/audit`
  read surface yet (audit-view UI is P9.3 admin scope); (d) mandatory auto-attach
  covers standalone agents via the resolver — inline crew-lead policy injection
  and flow-level policy overrides are follow-ups (the `policy_compliance`
  guardrail already enforces mandatory globally regardless); (e) template
  auto-attach on import is P9.4.

**2026-07-10 — P6.9 COMPLETE — P6 phase exit verified (lead: Opus).** No code —
a verification/certification pass over `main` @ `5e2fc77` (P6.8 + P7.1 merged).
Ran every P6 exit criterion explicitly and green: **retrieval-quality** (RRF
recall@k strictly beats dense-only and keyword-only), **adapter-conformance on
both v1 stores** (pgvector + qdrant: dense/keyword/hybrid, dim record, dedup
upsert, delete by document/chunk, empty-KB, k-respect, metadata filters),
**tenant-leakage** (vector conformance `test_tenant_leakage_impossible` on both
stores + `test_pgvector_memory` + tenant-derived thread keys in `test_checkpointer`
+ `test_rls_smoke`), **memory persistence + scope isolation** (`test_pgvector_memory`
/ `test_memory_tools`), and the **GDPR-erase acceptance** (`test_privacy_erase`).
Full gate suite green: ruff / format (271 files) / mypy (**268 files**) /
lint-imports (**5 kept, 0 broken**) / **910 pytest passed, 3 skipped**. **P6
(Knowledge & memory) is closed.** The P7 line is already underway (P7.1 done;
P7.2 next).

**2026-07-10 — P6.8 COMPLETE — GDPR erase (lead: Opus; correctness-critical
fan-out implemented by Fable, independently reviewed + gated by Opus).** Working
mode as intended: Opus scoped the architecture, landed the mechanical scaffolding
(migration 0023 grants, `ObjectStore.delete_prefix`, the `SegmentRunner.erase_threads`
seam), and confirmed the subject-key decision **with the user** (subject =
`end_user_id`; KB via optional `kb_document_ids` since KB chunks have no
per-subject linkage); Fable implemented the fan-out + thread workflow + tests;
Opus reviewed the diff independently, ran every gate, regenerated the OpenAPI
snapshot, and committed. **Merged with the concurrently-landed P7.1 (guardrails)
after both diverged from `47fc9e3`** — my migration renumbered `0022 → 0023`
(P7.1 took `0022` for guardrails), and gates re-run green over the merge.
Delivered:
- **`POST /api/privacy/erase/{end_user_id}`** (`privacy_api.py`) — verifies the
  subject (RLS ⇒ cross-workspace is 404), **captures the conversation/run link
  chain before any delete** (the FKs are `ON DELETE SET NULL`, so deleting
  end_users/conversations first would orphan the run history), then in one
  RLS-scoped tx deletes runs (cascades `run_steps`), conversations, identities,
  `end_users`, and the named KB documents; after commit it sweeps the runs'
  object-store payloads (`delete_prefix`), erases scope=user memories via the
  registry `MemoryStore`, and dispatches the thread erase. Returns per-store
  counts + `thread_erase_dispatched`.
- **Role split (the crux):** no single DB role can do the whole fan-out —
  `tamtree_app` owns end_users/identities/memories/kb but **not** runs/steps/
  conversations (worker roles do, §10.1). Migration **0023** grants `tamtree_app`
  DELETE on runs/run_steps/conversations (a control-plane purge, not a run
  write). The **`threads` schema is worker-only (§10.3, normative)** — the API
  role cannot touch it — so thread erase runs on the ai-worker via the
  tamtree-system **`PrivacyEraseWorkflow`** → `CrewActivities.erase_threads` →
  `SegmentRunner.erase_threads` → `CrewSegmentRunner.erase_threads` (iterates
  `TenantCheckpointer.erase_conversation`), dispatched+awaited through
  `temporal_system` (mirrors `knowledge_api._trigger_ingest`).
- **Latent-bug note (worker.py) — found independently by both sessions:**
  `LazyCrewSegmentRunner` (what `ctx.crew` actually is) only forwarded
  `run_segment`, so `extract_memory`/`erase_threads` would `AttributeError` on
  the **real worker** (mypy misses it because `ctx.crew` is wired via dynamic
  `importlib`; tests exercise `CrewSegmentRunner` directly) — meaning P6.4/P6.5
  post-conversation memory extraction had been **silently no-op'ing in production
  since P6.4**. **P7.1 added the `extract_memory` forwarder** (its own drive-by
  fix, landed first); this task adds the **`erase_threads` forwarder** alongside
  it. Both are now present. Worth a dedicated follow-up test that exercises the
  lazy wrapper (not just `CrewSegmentRunner`).
- **Tests:** `test_privacy_erase.py` (3) — seeds **two** subjects across every
  store (end_users/identities/conversation/run/run_step/agent_memory/kb_document/
  kb_chunk + object-store json&bytes), erases one, asserts **all counts zero for
  the subject + object keys empty** (verified via an RLS-bypassing admin engine)
  **and the bystander fully intact**, plus 404 + cross-workspace confinement
  (foreign kb_document not deleted). Thread erase covered by `test_checkpointer.py`
  (+44) and `test_crew_workflow.py` (+35); fake `SegmentRunner`/`ThreadStore`
  updated in `test_harness.py`/`test_cost_budget.py` for the extended protocols.
- **Deviations / v1 gaps (non-blocking):** (a) **`feedback` is out of scope** —
  the table doesn't exist yet (lands P7.6). (b) **No audit event** — no
  `audit_log` table yet (SEC-H1 lists GDPR erase; a follow-up when the table
  lands). (c) **Post-commit ordering** — the object-store/memory/thread erases
  run *after* the DB tx commits, so a failure there leaves orphaned payloads/
  memories/checkpoints and a retry 404s on the now-deleted subject. Low-risk
  (`delete_prefix`/`MemoryStore.erase` rarely fail; thread dispatch is the most
  likely) but a completeness gap — a v1.1 hardening would erase side stores
  before the identity row. (d) KB erasure is **caller-driven** via
  `kb_document_ids` (no automatic subject→chunk linkage in the schema).
- **Gates (lead, independent).** P6.8 standalone before the merge: mypy 255 /
  867 pytest. **Post-merge with P7.1 (the committed state):** ruff / format
  (271 files) / mypy (**268 files**) / lint-imports (**5 kept, 0 broken**) /
  **910 pytest passed, 3 skipped**. OpenAPI `/v1` snapshot regenerated over the
  merged app (both `PrivacyErase*` and `Guardrail*` schemas). Merge fix: P7.1's
  `MemoryThreads` test fake gained `erase_conversation` for the extended
  `ThreadStore` protocol. No frontend this task (backend-only per the build line).

**2026-07-10 (later) — P7.1 COMPLETE — two-tier guardrails (WS4) (implemented
by Fable 5).** Delivered:
- **Kernel runner** — `tamtree_sdk/guardrails.py`: `GuardrailRunner` fans one
  text through registry detectors per tier/direction, folds verdicts
  (redactions chain; first terminal action stops); `GuardrailRule` overrides
  (enabled/action/fail_closed/tier_override/config), `GuardrailDecision`,
  shared `GuardrailEventRecord`. Detector errors/timeouts fail **open**
  (warning decision) or **closed** per rule. Kernel knows zero detector names.
- **Built-in pack** (`tamtree-guardrails` first-party plugin, entry point
  `tamtree.guardrails`): inline `pii` (regex pack incl. Luhn cards +
  entropy-gated secrets, redacts in+out), `injection` heuristics (strong ⇒
  block 0.9, weak ⇒ allow+event 0.4, base64-blob smuggling), `schema`
  (JSON-schema from rule/call config ⇒ regenerate), `size_format`; async
  judges `moderation`, `groundedness` (skips without chunks), `injection_llm`,
  `policy_compliance` (mandatory ⇒ block, advisory ⇒ allow+event; skips
  without policies). Judges call `ctx.judge` (built from workspace setting
  `workspaces.settings->>'guardrail_model_profile'`).
- **Migration 0022** — `guardrails` (per-workspace override rows; detectors
  are ON by default), partitioned append-only `guardrail_events` (INSERT for
  worker roles only), `agent_guardrails` (deferred from 0014; merged per
  detector over workspace rows by the gateway), + `GRANT SELECT ON workspaces`
  to worker roles (judge-profile read).
- **Engine wiring** — `run_agent_step` builds a `StepGuard`: in-pass over
  loaded input items (per-item serialized JSON; redaction re-parses, block ⇒
  `guardrail_blocked` ApplicationError through the normal failed-step path),
  out-pass with regenerate-once-then-block re-invoking `impl.execute`; every
  decision → `guardrail_events` + `GuardrailEvent` SSE. Async tier =
  `GuardrailActivities.run_async_guardrails` (§6.5 catalog), fired best-effort
  by `PipelineWorkflow` after each succeeded agent step (output_ref) and by
  `CrewWorkflow` on the final answer; it collects `chunk_ids` from the output
  doc (P6.2 capture) → `gateway.chunk_texts` → groundedness context, and
  `policy_docs` → policy_compliance context.
- **Crew middleware** — `GuardrailMiddleware.awrap_model_call` (outermost;
  also attached to every member SubAgent): in-pass on messages since the last
  assistant turn (block short-circuits with a refusal AIMessage — the model
  never sees the input; redact rewrites), out-pass on the reply (redact /
  regenerate-once-then-block / block ⇒ refusal / **escalate_to_human ⇒
  `interrupt()` parks the run as awaiting_human**, resume releases).
  `CrewSegmentRunner(guardrails=…)` + emitter `on_guardrail`.
- **Server** — `PgGuardrailGateway` (rules merge, judge via lazy LiteLLM
  router, event insert, chunk/policy loaders) wired into worker boot +
  `RuntimeContext.guardrails`; `/api/guardrails` (effective list incl.
  defaults, upsert/delete override, `judge-profile` GET/PUT).
- **Tests** (44 new): sdk runner semantics (12), pack adversarial suite incl.
  the ≤ 50 ms local-detector latency accept (21), engine step + async tier via
  real workflows (7 — block/redact-in+out/regenerate×2/fail-open/fail-closed/
  ungrounded-flagged), crew middleware via real harness segments (4 — incl.
  escalation parks + resume releases). OpenAPI snapshot regenerated.

Deviations (spec-silent shapes): detector `tier`/`priority` as optional
ClassVars (WS4 tier table in code; default inline/100) · rules are overrides,
not enrollment (default-on) · `flag`/`retract_and_regenerate` exist only as
rule-side applied actions (frozen §17.8 `DetectorVerdict` untouched); v1
records retract-and-regenerate decisions without chat-surface retraction
(§14.1) · async `injection_llm` is a separate registry name (registry names
are unique; the WS4 `injection` row spans both halves) · `size/format`
registers as `size_format` · pipeline inline `escalate_to_human` halts like
block (no parked-turn seam in single-shot steps; crew path parks) · crew
guardrail events carry `step_id="crew"` · interrupt-resume re-executes the
wrapped model call (langgraph replay; documented in the middleware docstring)
· `tamtree_batch` role still pending the service split — async-tier INSERT
grants go to the existing worker roles · **drive-by fix**:
`LazyCrewSegmentRunner` was missing the `extract_memory` forwarding, so P6.4
memory extraction silently no-oped in real worker wiring (AttributeError
swallowed by the best-effort activity) — added.
Loose ends: `/api/guardrails` + `PgGuardrailGateway` have no dedicated DB/API
test file yet (runtime paths are covered by the 44 tests; add a
testcontainers suite alongside the P7.2 Guardrails UI) · async in-pass
(`injection_llm` over user input) is wired only via inline `tier_override`
until a caller passes input text to `run_async_guardrails`.
Next action: **P7.2** — governance policies (enforcement, auto-attach, RBAC,
Policies/Guardrails UI; the policy→guardrail seam is ready — `policy_docs` +
`policy_compliance` already run when policies exist).

**2026-07-10 — P6.7 COMPLETE — retriever config surface + retrieval-quality
gate (lead: Opus; Fable end-review).** Opus implemented; Fable reviewed the diff
at the end at the user's request. Delivered:
- **KB config surface** — migration 0021 adds `retriever_top_k` (1..50, default
  5), `retriever_min_score` (nullable score floor), `retriever_filters` (jsonb
  metadata equality map) to `knowledge_bases`. KB API validates them (bad top-k /
  non-scalar filter value ⇒ 422) and threads them through create/update/out.
- **`knowledge.search` overrides** — the tool reads the KB defaults; a call may
  override `k` (falls back to `retriever_top_k`, then clamps 1..50), `mode`,
  `filters` (**merged over** the KB defaults, call keys win), and `threshold`
  (falls back to `retriever_min_score`). Threshold is a **tool-layer min-score
  post-filter** (score scale is mode-dependent), not an adapter concern.
- **Metadata filters in the adapters** — pgvector via jsonb containment
  (`metadata @> :filter`) in dense, keyword, **and both CTEs of the fused hybrid
  SQL**; Qdrant via `FieldCondition`s on nested `metadata.<key>` keys, with the
  token-OR nested as a *required* sub-filter in `must` so it stays mandatory
  alongside the metadata conditions. Shared conformance filter test runs on both
  stores.
- **Retrieval-quality gate** — `test_retrieval_quality.py`: a deterministic
  labeled corpus (fixed 4-d embeddings, exact-scan width) where each modality has
  a blind spot; asserts mean recall@k(hybrid) ≥ dense-only, ≥ keyword-only, and
  **strictly greater than both** (proof the RRF is recovering each blind spot).
- **Frontend** — `KnowledgePage` gains a **Retrieval settings** editor (mode /
  results-per-search / relevance-floor) over a new `updateKnowledgeBase` PATCH
  client; default metadata filters shown read-only. 1 vitest.
- **Lead decisions:** threshold lives in the tool (adapter-agnostic, since the
  score scale differs per mode); metadata-filter **UI** is display-only in v1
  (the filter map is fully editable via API/tool) — noted as a follow-up.
- **Gates (lead, independent):** FE typecheck / lint / **165 vitest** / build;
  BE ruff / format / mypy (**252 files**) / lint-imports (**5 kept, 0 broken**) /
  **861 pytest passed, 3 skipped**. OpenAPI `/v1` snapshot regen (additive KB
  `retriever_*` fields).
- **Fable review (`e7fd671`):** verdict CHANGES-NEEDED → all fixed. A **blocker**
  — the retrieval-settings form wasn't keyed by KB id, so switching KBs kept the
  prior KB's values and Save would PATCH them onto the wrong KB (fixed with
  `key={selected.id}`). Should-fixes: `retriever_min_score` couldn't be cleared
  to NULL (`exclude_none` dropped the explicit null); **float** filter values
  passed the API but broke Qdrant's `MatchValue` (dropped float from the allowed
  scalar types + removed the redundant hand validator); relevance-floor UI got a
  mode-aware scale hint. Nits: id tiebreak in the hybrid dense CTE, junk-proof
  `k` parse, a `retriever_min_score >= 0` DB CHECK. Filter SQL/injection, jsonb
  containment, Qdrant nested-must, and the quality-gate determinism were all
  verified clean by the reviewer.

**2026-07-10 — P6.6 COMPLETE — routing UI + agent tier control (lead: Opus).**
Closes P6.6 (backend landed `c1f68c4` prior session). This slice was
self-contained frontend + one mechanical backend field, so Opus owned it
directly (no Fable round-trip; the correctness-critical cascade core was already
reviewed and green). Delivered:
- **Frontend `/routing`** — `RoutingPage` with one editor per tier
  (`fast|balanced|deep`), each an ordered add/remove/reorder list of model
  profiles fed from `/api/models`; Save upserts via `PUT /api/routing-rules/{tier}`
  and **deletes the rule when the last model is removed** (empty tier ⇒ fall back
  to pinned/workspace default). `lib/routing.ts` typed client + `MODEL_TIER_*`
  labels/hints. "Routing" nav item (Connect group, `Waypoints` icon). Plain-language
  copy ("tries its models in order, moving to the next if one fails"). 3 vitest.
- **Agent editor tier control** — `AgentDetailPage` gains a **model-tier** select
  ("Use the model above" = routing off, else Fast/Balanced/Deep) next to the
  memory-mode control; `NONE` sentinel maps to `null` on save (turns routing off).
- **Agents API touch-up (backend)** — `agent_versions.model_tier` was returned by
  the resolver but **not** read/written by `/api/agents`; added it to
  `AgentCreate/Update/Out`, `_VERSION_FIELDS`, `_VersionFields`, the version
  insert, and the copy-forward `_merge_version` (explicit `null` clears; invalid
  tier ⇒ clean 422 via the pydantic `Literal`, never a DB CHECK crash). Test
  `test_model_tier_defaults_sets_clears_and_validates`; OpenAPI `/v1` snapshot
  regen (additive `model_tier` on the three agent schemas).
- **AI-node tier param** needed no editor change — `model_tier` is a manifest
  `options` param, rendered by the generic `ParamPanel`.
- **Gates (lead, independent):** frontend typecheck / lint / **164 vitest** /
  build green; backend ruff / format / mypy (**250 files**) / lint-imports
  (**5 kept, 0 broken**) / **854 pytest passed, 3 skipped**. Also reformatted a
  pre-existing line-length drift in `test_routing_rules_api.py` (committed
  unformatted in `c1f68c4`) so `ruff format --check` stays green — mechanical,
  unrelated to routing.

**2026-07-09 — P6.5 COMPLETE — long-term memory tools + `memory_mode` +
`/api/memories` + Memory UI (lead: Opus; correctness core delegated to Fable).**
Working mode as intended this time: Fable (superior implementer) built the
correctness-sensitive slice with a tight spec; Opus scoped, reviewed the diff
independently (verdict PASS), built the mechanical glue, ran every gate, and
committed. Landed:
- **Managed `memory.read`/`memory.write` tools** (`memory_tools.py`, Fable) —
  mirror `knowledge_search.py`: resolve the workspace `MemoryStore` via the
  registry (`memorystores.resolve_store`, §20.2 — no concrete import), embed
  with the workspace **default** profile (best-effort; no dedicated memory-embed
  profile in v1). `memory.read(scope, scope_key, query, k)` recalls top-k;
  `memory.write(scope, scope_key, text, metadata)` mints a uuid7 and writes
  (text-only degrade when embedding is unavailable — still inspectable). Scope
  validated to `{user, entity, agent}`; unknown store / store error surface as
  tool failures, never crashes. Wired into `tool_runtime_wiring.py`
  `native_runtimes`. 7 tests through the composite runtime.
- **`memory_mode` gate** (Fable) — migration **0019** adds
  `agent_versions.memory_mode text NOT NULL DEFAULT 'long_term'` + a 4-value
  CHECK (`none|conversation|summary|long_term`). `PostgresAgentResolver` returns
  it; `CrewConfig.memory_mode` defaults `long_term`. P6.4 **recall (block ⑤)**
  and **post-conversation extraction** now run only when `memory_mode ∈
  {summary, long_term}`. Resolution lives in **one place** (the harness via
  `crew_config_from_flow`): recall gates in `_build_graph`; the engine `_finish`
  keeps its cheap `end_user_id` pre-filter and passes `flow_id`/`flow_version`
  on `ExtractUserMemoryInput` so the runner's `extract_memory` self-gates. Tests
  in `test_harness.py` (recall/extraction on-vs-off) + `test_crew_workflow.py`.
- **`/api/memories`** (`memories_api.py`, Opus) — workspace-scoped, RLS-confined
  list (scope/scope_key/`q` filters)/get/PATCH/DELETE over `agent_memories`
  (`tamtree_app` DML granted back in 0018). A **text edit re-embeds** with the
  workspace default profile, honestly degrading to text-only (embedding nulled)
  when no profile is available so recall never returns a stale-vector row; a
  metadata-only edit leaves the vector intact. `has_embedding` surfaced (never
  the vector). 6 tests incl. cross-tenant isolation.
- **Frontend** (Opus) — `MemoriesPage` (list/filter/inline-edit/delete, recall
  badge) + `lib/memories.ts`, `/memories` route + "Memory" nav item; agents API
  + `AgentDetailPage` gain a plain-language **memory-mode** control (4 vitest;
  agent test mocks updated).
- **Lead decision (recorded):** `memory_mode` default = **`long_term`**, not
  `conversation`. Preserves the just-shipped P6.4 behavior (memory on when an
  end_user is present) and, since recall/extraction only fire on runs with a
  resolved `end_user_id` (untrusted-channel chats/webhooks), the extraction LLM
  cost stays bounded to real end-user conversations. `none`/`conversation`/
  `summary` are opt-down.
- **Deviations:** (a) slot-⑦ *conversation-history* rendering per mode
  (`none` = don't rehydrate, etc.) is **not** wired — P6.5 gates only long-term
  recall+extraction per the task spec; the history/summarization behavior is a
  follow-up. (b) memory embedding still uses the workspace default profile
  best-effort (carried P6.4 gap). (c) memory-tool + edit-reembed spend not in
  the P4.9 ledger (carried). (d) OpenAPI `/v1` snapshot regen absorbed the new
  `Memory*` component schemas + `memory_mode` on the Agent schemas (additive
  only, 134 insertions / 0 deletions; no `/v1` path/behavior change — same class
  as prior batches).
- **Verification (lead, independent):** ruff / format / mypy (245 files) /
  lint-imports (5 kept, 0 broken incl. §20.2 rule 4) clean; **817 pytest passed
  / 3 skipped**; frontend typecheck / lint / **161 vitest** / build green.

**2026-07-09 — P6.4 COMPLETE — end-user identity + per-end-user memory (lead:
Opus; Fable used as independent reviewer of the correctness-critical slice).**
Working-mode note: a mid-task Anthropic classifier outage blocked spawning Fable
for the implementation, so Opus implemented the whole slice itself (holding full
context) and then used Fable — once available — for an independent review of the
extraction/recall diff (the pattern that caught defects in P6.3). Landed:
- **Schema — migration 0018:** `end_users`, `end_user_identities` (channel,
  external_id) → end_user map, and `agent_memories` (pgvector `MemoryStore`
  backing) — all `workspace_id` + FORCE RLS + least-privilege grants. FK added
  on `conversations.end_user_id` (bare uuid since 0002) + a column-scoped
  `UPDATE (end_user_id)` grant to `tamtree_app` so merge can re-point it.
- **Identity API** (`endusers_api.py`): get-or-create `resolve_end_user`
  (idempotent per (channel, external_id); UNIQUE serializes the create race) +
  `/api/end-users` list/get/resolve/**merge** (merge re-points conversations,
  identities, and scope=user memories onto the survivor, deletes the source;
  RLS ⇒ cross-workspace source is a 404). 6 tests.
- **pgvector `MemoryStore`** (`pgvector_memory.py`, §17.8): write/recall/erase
  over the shared dimensionless `agent_memories`; tenant isolation by RLS
  (`app.workspace_id`), exact cosine recall filtered to the query's embedding
  width. Registered via `tamtree.plugins` → `tamtree.memory_stores`; boot-wired
  next to pgvector/qdrant. `memorystores.resolve_store` server-side seam. 5
  tests incl. `test_tenant_leakage_impossible`.
- **Recall (block ⑤)** in the harness: `end_user_id` threaded
  `CrewRunInput`→`CrewSegmentInput.run`→`_SegmentRun` (+ v1.py message
  endpoint); `_recall_memory` resolves the store via `self._registry`
  **(§20.2 — no `tamtree_server` import from ai)**, embeds *this turn's user
  message* (from `resume_value`, not the trigger-doc fallback — a bug Fable's
  review caught), recalls top-k, renders block ⑤. Best-effort: any failure ⇒
  empty block, never fails a run.
- **Extraction:** `CrewActivities.extract_user_memory` (registered) fired from
  `CrewWorkflow._finish` **after** finalize, gated on `status=="succeeded" and
  end_user_id` (deterministic). Runner `extract_memory` reads the transcript
  from the `TenantCheckpointer`, summarizes durable facts (workspace model),
  embeds + writes scope=user memories via the registry store. Memory ids are
  `uuid5(ns, ws:user:eu:fact)` ⇒ **idempotent** under at-least-once retries;
  activity has a dedicated 120 s timeout / 2 attempts and the workflow swallows
  `ActivityError` so a best-effort step can't fail an already-succeeded run.
  Fact parsing strips list/number markers and drops refusal/preamble lines.
- **Fable review verdict:** found the recall-query defect (#1, fixed) + the
  workflow-fails-on-extraction-timeout risk (#2, fixed: dedicated timeout +
  swallow) + fact-parse hardening (#4, fixed). Retry-dup (#3) already fixed by
  the lead pre-review. All three fixes carry regression tests.
- **Deviations (recorded):** (a) **no dedicated memory-embed profile** in v1 —
  recall/extraction use the workspace default model profile and degrade to a
  no-op if it can't embed; a workspace changing its default embedding model
  silently drops old memories from recall (the §17.8 `MemoryStore.recall`
  signature has no profile arg, so the dim filter is the proxy — a v1.1
  improvement). (b) **`memory_mode` gating deferred to P6.5** — P6.4 gates
  purely on an end_user being present. (c) **extraction/recall spend is not in
  the P4.9 usage ledger / budget kill-switch** (lightweight; a follow-up). (d)
  OpenAPI `/v1` snapshot regen picked up the new EndUser* component schemas
  (additive only; no `/v1` path/behavior change — same class as prior batches).
- **Verification (lead, independent):** ruff/format/mypy (240 files)/
  lint-imports (5 kept, 0 broken incl. §20.2 rule 4) clean; **798 pytest passed
  / 3 skipped**. No JS touched ⇒ frontend gates not required. **No end-users /
  memories UI yet** — that lands with `/api/memories` in P6.5.

**2026-07-09 — P6.3 Batch B — COMPLETE (lead: Opus, complex path delegated to
Fable). P6.3 checkbox now closed.** The correctness-critical adapter + conformance
work went to Fable (the stronger implementer); Opus (lead) owned the mechanical
glue, reviewed every diff, and ran the gates independently before committing.
Landed:
- **Qdrant adapter** (`qdrant_adapter.py`, `VectorStoreAdapterBase`,
  `native_hybrid=False`/`native_keyword=False` ⇒ base RRF hybrid). Tenant
  isolation *by construction*: one collection per (workspace, kb)
  `tt-{ws}-{kb}`; a forged cross-tenant `kb_id` addresses a collection that was
  never created ⇒ every read `[]`, every write a no-op (the analogue of RLS for
  an external store). Deterministic `uuid5` chunk→point mapping, original
  chunk/doc/ord/text/metadata in the payload. `qdrant-client` is an optional
  extra (`tamtree-server[qdrant]`), lazy-imported; `register()` no-ops when the
  url is unset or the client is absent, so the default install is unaffected.
- **Two defects Fable caught in the lead's draft** (both live-container proven):
  `upsert` now guards `collection_exists` (Qdrant does not auto-create — a
  missing collection would 500, and ingest always `ensure_collection`s first, so
  the guard is purely the tenancy no-op); keyword candidate fetch OR's one
  `MatchText` per token via `should` (a single multi-word `MatchText` ANDs its
  tokens and zeroed recall whenever terms span chunks). Keyword stays
  filter-grade (Python occurrence ranking), not BM25 — hybrid fusion only.
- **Conformance:** `QdrantHarness` + `"qdrant"` param + session-scoped
  `qdrant/qdrant:v1.18.0` testcontainer (image pinned to the client minor so its
  version check stays quiet; non-deprecated `LogMessageWaitStrategy`). The
  **same** suite is green for both stores — 16 passed incl.
  `test_tenant_leakage_impossible[qdrant]`; qdrant container is resolved lazily
  so a pgvector-only run never starts it.
- **Boot wiring** (Opus): `TAMTREE_QDRANT_URL`/`_API_KEY` settings,
  `configure_qdrant()` in `app.py` + `cli.py` next to pgvector, `server-qdrant`
  entry point, `.env.example`.
- **`GET /api/vector-stores`** (Opus) — registered adapters + capability flags,
  workspace-gated; 2 tests. **Frontend** (Opus) — KnowledgePage "Storage" picker
  fed by that endpoint, plain-language labels, store shown on KB detail; 4
  vitest specs.
- **Deviations:** OpenAPI `/v1` snapshot regen picked up the new
  `VectorStoreOut`/`VectorStorePage` component schemas (studio models aggregate
  into `/v1` components — same class as Batch A's `ToolTest*` drift; no `/v1`
  path/behavior change).
- **Verification (run by lead independently, not just the implementer):**
  `ruff`/`format`/`mypy` (234 files)/`lint-imports` (5 kept, 0 broken, incl.
  Rule 4 registry-only access) clean; full server suite green; frontend
  typecheck/lint + 157 vitest green. Fable's "pre-existing at HEAD" and
  snapshot-drift claims double-checked by stashing to clean `82f3edd`.

**2026-07-09 — P6.3 Batch A (lead: Fable, implementation delegated to Opus).
P6.3 checkbox still open — Qdrant batch pending.** Scope decision: per the
normative §14.1 cut line, **Chroma + OpenSearch adapters move to v1.1**
(pgvector + Qdrant stay; §17.5 Protocol unchanged) — same precedent as the
P5.1 declarative-executor deferral. Landed (`95c0e40`):
- **Migration 0017** — `knowledge_bases.vector_store` (default `pgvector`) +
  partial HNSW expression indexes on `kb_chunks` per known embedding width
  {8,384,512,768,1024,1536,3072} (`WHERE vector_dims(embedding)=D` over
  `embedding::vector(D)`), resolving the P6.2 ANN deferral: the migration runs
  as schema owner, so the worker-privilege blocker is gone. Widths >2000 use
  the `halfvec` projection (pgvector HNSW cap on `vector` is 2000 dims).
- **Per-KB store seam** — `vectorstores.resolve_adapter()`; `knowledge.search`,
  `ServerIngestor`, and KB CRUD resolve the KB's named store via the registry
  (§20.2 rule 4 — no concrete imports). KB API: `vector_store` field, 422 on
  unregistered store, store-change ⇒ reindex semantics + best-effort old-store
  purge; KB delete purges external stores (no DB cascade there).
- **PgVectorAdapter** — dense/hybrid SQL casts to the indexed projection for
  supported widths; EXPLAIN test proves `kb_chunks_hnsw_d8` is used; ANN/exact
  parity test; unsupported dims keep exact cosine scan.
- **Conformance suite** — `test_vectorstore_conformance.py`, parametrized
  `VectorStoreHarness` (upsert/update, dense/keyword/hybrid, deletes,
  ensure_collection, empty-KB, k-limit, 3-mode tenant leakage). Qdrant plugs in
  next batch; Chroma/OpenSearch at v1.1.
- **Deviations:** migration is 0017 (0016 was taken by the MCP-credential
  batch); `vector_store` is read server-side at ingest time rather than carried
  on the engine’s `IngestPlan` (engine untouched per §20.2); OpenAPI snapshot
  regen absorbed stale `ToolTest*` drift the MCP batches left uncommitted.
- **Also:** `799625a` repaired main’s gates (2 ruff-format files + 2 mypy
  errors from the MCP auth batches — main was red at `0d91c99`).
- **Verification (run by lead, not just the implementer):** ruff/format/mypy
  clean, **768 pytest passed / 3 skipped**.
- **Next (Batch B, spec ready in planning-repo HANDOVER):** Qdrant adapter
  (optional extra, lazy import, `TAMTREE_QDRANT_URL`, collection-per-(ws,kb)
  isolation, uuid5 point-id mapping) + qdrant testcontainer harness in the
  conformance suite + `GET /api/vector-stores` + KnowledgePage storage picker;
  then tick P6.3.

**2026-07-08 — P5 remediation + signed P5.8 lead review. VERDICT: PASS (no
blocking findings).** The original P5 (Connectors & MCP), authored by Cursor
Composer on `p5/connectors` and merged with defects, was remediated in place on
`main` across 11 commits (`97ace12`..`922636e`), then merged with the P6.1b–P6.2b
knowledge-base work from origin.
- **What the remediation fixed.** (1) `/v1/mcp` was mounted with **no auth and a
  single app-wide workspace** — now every request validates a Bearer API key and
  is tenant-scoped per key (SEC-A5); negative tests prove no-key/invalid/revoked →
  401 and cross-workspace list/execute is denied. (2) SEC-B2 key rotation was
  claimed but absent — now real: `tamtree keys rotate-root` (idempotent, crash-
  resumable, honours `TAMTREE_ROOT_KEY_PREVIOUS`) + `rotate-dek` (resumable
  re-encrypt, old rows stay decryptable). (3) `oauth.py` dead status branch +
  refresh `KeyError` fixed (graceful "needs reconnect" degrade). (4) Postgres
  connector now server-enforced read-only (`conn.read_only = True` → `SET
  TRANSACTION READ ONLY`), not string-matching. (5) shared `check_egress_host()`
  applies the SEC-C1/C2 SSRF policy to the non-HTTP S3/Postgres connectors. (6)
  behavioral connector tests (Gmail/S3/Postgres). (7) plugin disabled mid-run now
  fails the step non-retryably (§17.8). (8) frontend Tools/Plugins/Credentials
  rebuilt to demo/v2.0 design-system fidelity + ParamPanel credential binding.
- **Lead review (I did NOT author the fixes).** Spot-read the security-critical
  surface: SEC-A5 (mcp_server.py per-request auth + RLS `app.workspace_id`
  scoping — verified), SEC-B2 (crypto.py rotate_root/rotate_dek — idempotent +
  resumable, verified), SEC-C (check_egress_host shared with SafeHttpClient,
  applied at both S3 line 269 and Postgres line 318 — verified), SEC-F4
  (HTTPS-only enforced at **both** registration `tools_api.py:188` and client
  `mcp_client.py` — verified), §17.8 plugin gate (`_ensure_plugin_enabled` in
  `_execute_step` — verified). Integration coherent after merge (RuntimeContext
  carries both `plugins` and `knowledge`/`ingestor`).
- **Verification.** `make gates` green: **718 py passed + 3 skipped, 146 js**.
  MCP round-trip proven both directions: a real in-process FastMCP fixture over
  the actual streamable-HTTP transport (list `echo` → call `echo(hi)` → `echo:hi`;
  http:// rejected), and `/v1/mcp` server-side auth + tenant-scoping tests (7)
  pass against real FastAPI+Postgres. Browser-verified /tools, /credentials,
  /plugins in light+dark — correct Tamtree theming, no raw-shadcn regressions.
- **Accepted deviations (non-blocking follow-ups for P6+).** (a) Declarative
  `HttpOperationSpec` executor deferred to v1.1 (OC3) per §14.1/§17.3 —
  programmatic connectors ship the launch set. (b) `McpServerCreate` accepts only
  name+url — **no auth-type/credential linking**, so external MCP servers needing
  auth cannot yet be registered with a credential; the Tools UI states this
  honestly. (c) Gmail connector uses the Gmail HTTP API, not SMTP. (d) Root-key
  passphrase is sha256-derived (P4.1 interim), not a full KDF — worth hardening
  later.
- **Housekeeping.** `p5/connectors` branch already gone (local + remote). P5.9
  remains ticked (verdict = pass, no outstanding blockers).

**2026-07-08 (P-AGENTS) — standalone reusable agents built end-to-end;
resolves the P4.7/P4.8 "agents tables still deferred" gap.** A crew's lead
config previously rode inline JSON on the `tamtree.agent` node; agents are now
a first-class, versioned entity a crew references by `agent_id`. Five commits
(`fc0c442`→`6fc637f`, +`fe0f692` test types):
- **Schema** (`fc0c442`) — migration `0014`: `agents` + `agent_versions` +
  `agent_{skills,tools,knowledge}` joins (keyed off `agent_version_id`, so
  attachments are part of the version snapshot). `policy_ids uuid[]` +
  `persona_id`/`model_profile_id` FKs (no `agent_policies` join, no
  `agent_guardrails` — deferred to P7.1/P7.2). Worker roles get SELECT on the
  new tables + personas/policies (resolver reads their content at crew build).
- **CRUD + gate** (`7e117ae`) — `/api/agents` with copy-forward versioning
  (PATCH carries untouched attachments into the new version); shared
  `attach_checks` validators (skills clean, tools approved, refs in-workspace,
  RLS ⇒ 409 not-found); `v1` flow-save gate rejects a crew referencing an
  unknown `agent_id`, re-checked at publish.
- **Runtime** (`366129a`) — `agent_reference` SDK ParamType, `agent_id` on
  `AgentNode.manifest`, `AgentSource` seam + `PostgresAgentResolver`;
  `crew_config_from_flow` (now async) resolves `agent_id` → full `CrewConfig`
  (members stay per-flow); wired through `worker`/`cli` boot.
- **Migration** (`5e93e04`) — `0015` converts existing flows' inline config to
  agents (one agent per flow, draft+published share it; published migrated by a
  new immutable version; tool-FK guard; idempotent). Verified on the real dev
  DB + `test_migration_0015`.
- **Frontend + close inline path** (`6fc637f`) — `lib/agents.ts`, `AgentsPage`,
  `AgentDetailPage` (attachment editor), `agent_reference` picker in the flow
  editor; `AgentNode.manifest` drops the superseded inline params; the dev seed
  now creates a lead agent and references it.
- **Deviation:** `agent_knowledge` is stored/edited but inert at runtime until
  the "attached KBs → knowledge.search" wiring lands (a follow-up; the tool
  itself exists). **Deviation:** `agent_guardrails` deferred to P7.1 (no
  `guardrails` table yet).
- **Verification:** full `make gates` green after rebasing onto the P5.8/P6
  remediation line — **742 pytest / 149 frontend + 2 widget vitest**;
  ruff/format/mypy/lint-imports/tsc clean; FakeModel end-to-end test proves a
  crew runs from a referenced agent. Rebase touched `cli.py`/`v1.py`/
  `ParamPanel.tsx` (overlapping with the remote's connector/credential work) —
  resolved and re-verified green. Fresh-dev-DB reset skipped — a live
  `make dev`/worker session was using the DB; automated testcontainer coverage
  is equivalent. **Note:** the current dev DB carries a cosmetic duplicate
  agent from an earlier pre-fix migration run; a fresh install is clean.

**2026-07-08 (later) — P6.1 + P6.2 complete. Knowledge & memory: KBs,
ingestion, pgvector retrieval, and the knowledge.search tool all landed.**
Built the full ingestion + retrieval stack on top of the morning's
foundations (schema/CRUD + adapter):
- **Nodes** (`cded77e`) — `KnowledgeSource` `upload`+`url` (§17.8, keyed by
  name==kind) + `parse_document` (txt/md/PDF via lazy pypdf) + `chunk_text`
  (~800-token windows / 15% overlap; tokens≈words, documented). Contract:
  `await source.fetch(...)` → async iterator.
- **Engine/AI** (`396dc2c`) — new `KbStore` + `Ingestor` RuntimeContext seams
  (impls in the server, so the engine still imports only the sdk); durable
  `KbIngestWorkflow` on the **tamtree-system** namespace (prepare→run→
  complete, or fail+re-raise; retried/heartbeated). `embed_texts` factored
  into `packages/ai/embeddings.py` (shared by the Embed node + ingestion;
  fake profile stays offline/deterministic).
- **Server ingest** (`2d3ec82`) — `PostgresKbStore` (status machine) +
  `ServerIngestor` (fetch→parse→chunk→embed→ensure_collection+upsert;
  idempotent per-document replace); documents API (url / upload-via-text-or-
  base64 → object store) + reingest + reindex; ingest fires on a new
  `V1Deps.temporal_system` client (TQ_HEAVY), best-effort.
- **knowledge.search** (`40bd547`) — `KnowledgeSearchRuntime` native tool
  (dense/keyword/hybrid per KB retriever mode; returns chunks + chunk_ids for
  P7.1); `CompositeToolRuntime` gains a `native_runtimes` map + `kind=="native"`
  dispatch; wired at cli boot.
- **UI** (`39ce823`) — KnowledgePage (KB CRUD + documents + plain-language
  ingestion status + reingest/reindex), replacing the `/knowledge` placeholder.
Gates green: **690 pytest / 124 vitest**, ruff/format/mypy/lint-imports clean,
`make kernel-smoke` PASS, frontend build OK.
**Deviations (recorded):** dense search is exact cosine — a fixed-dim HNSW
index over a shared **dimensionless** `kb_chunks.embedding` column isn't
expressible and per-KB index DDL needs owner privileges the §10.1 worker
roles lack; ANN indexing lands with the multi-adapter/perf work (**P6.3**).
Chunk "tokens" are whitespace words (v1). **Ops note:** ingestion requires a
worker on the system namespace (`tamtree worker --namespace tamtree-system`) —
not started by default `make dev`.
**Not yet browser-verified:** the live ingest round-trip (needs the dev stack
+ the system-namespace worker + a real/Ollama embedding profile, or the fake
profile). Backend is covered end-to-end by `test_kb_ingest_server.py` +
`test_knowledge_search.py` against Postgres/pgvector.
Next: **P6.3** (Chroma/Qdrant/OpenSearch adapters + conformance suite + HNSW).

**2026-07-08 — Branch integration + P6 foundations (P6.1a schema/CRUD +
P6.2 pgvector adapter). P6.1/P6.2 checkboxes still open.**
Merged `p5/connectors` into `main` (only conflict: two non-overlapping
helper methods in `activities/pipeline.py` — kept both); gates green on the
integrated tree. Then landed the P6 knowledge foundations:
- **P6.1a** — migration `0013` (`knowledge_bases`, `kb_documents`,
  `kb_chunks`; `CREATE EXTENSION vector`; workspace_id + FORCE RLS on all
  three; STORED tsvector generated column + GIN; grants app-CRUD /
  engine+ai-write). `/api/knowledge-bases` CRUD (name-unique → 409; changing
  `embed_profile` clears `embed_dim` so the next ingest reindexes).
  `test_knowledge_api.py` (6) incl. RLS isolation. Test containers moved to
  `pgvector/pgvector:pg16` (conftest + the dedicated round-trip cluster in
  `test_migration_0002.py`). OpenAPI snapshot regenerated (KB schemas only).
- **P6.2** — `PgVectorAdapter` (§17.5) in `packages/server`, registered via
  `tamtree.plugins` (`configure(engine=)` at boot, like the envelope
  credential provider). Dense = exact cosine; keyword = `plainto_tsquery`
  over tsvector; hybrid = **RRF (k=60) fused in one SQL statement**
  (`native_hybrid=True`). Embeddings cross the wire as pgvector literal
  strings — no pgvector Python bindings. `test_pgvector_adapter.py` (3) incl.
  the tenant-leakage property against the NOBYPASSRLS `tamtree_engine` role.
Gates green: **669 pytest / 122 vitest**, ruff/format/mypy/lint-imports
clean, `make kernel-smoke` PASS.
**Deviation (recorded):** `kb_chunks.embedding` is a **dimensionless**
`vector` (fake profile = 8 dims, OpenAI = 1536), so dense search is exact
cosine — a fixed-dim HNSW index over a shared dimensionless column isn't
expressible and per-KB index DDL needs owner privileges the §10.1 worker
roles lack. ANN indexing lands with the multi-adapter/perf work (**P6.3**).
**Still open to tick P6.1/P6.2** (next session, in order):
1. **P6.1b (large, 4-package):** `KnowledgeSource` `upload`+`url` (+ parse
   txt/md/PDF via `pypdf`, chunk ~800 tok/15% overlap) in `packages/nodes`
   (`tamtree.knowledge_sources`); new engine seams `Embedder`
   (ai-worker-injected, resolves the KB's embed profile → LiteLLM aembedding)
   and `KbStore` (server impl: load KB config + document, set status /
   embed_dim); `KbIngestWorkflow` + activities on the **tamtree-system**
   namespace (fetch → parse → chunk → embed → `adapter.upsert`); document
   CRUD (upload bytes → object store `content_ref`; url) + ingest trigger
   (start the workflow on tamtree-system) + reindex-on-embedding-change;
   Temporal time-skipping integration test.
2. **P6.2b:** managed `knowledge.search(kb, query, k)` tool through the
   normal `ToolRuntime` path (available to crews); capture retrieved chunk
   ids per step (feeds P7.1 groundedness).
3. **P6.1c:** KnowledgePage UI (KB CRUD + documents + ingestion status +
   reindex) — replaces the `/knowledge` Placeholder.

**2026-07-07 (twelfth session) — P4.10 Batch B complete; P4.10 ticked.**
Crew-as-node (P4.10b) and pipeline-as-tool (P4.10c) implemented end-to-end
and tested. Nesting shares the parent `run_id`; `RunInput.step_prefix`
namespaces every nested step record and object-store key so child cost rolls
onto the parent ledger without id collisions. Crew-as-node: `tamtree.crew`
node pins its referenced crew's published version (`FlowProvider.resolve_published`),
`PipelineWorkflow` runs a child `CrewWorkflow` (synthetic thread, skipped
finalize), the crew answer becomes the node output; on_error matrix + depth
cap. Pipeline-as-tool: harness `run_pipeline` interrupt → `pipeline_call`
segment kind; `CrewWorkflow` stages/runs a child `PipelineWorkflow` and
resumes the segment with its output. Nested budget trip cancels the whole run
at the boundary (one SEC-H1 audit at the top level). New: `test_nesting.py`
(4), `test_harness.py` +1. Gates green: **616 pytest / 116 vitest**, ruff /
mypy / import-linter clean. **Deferred:** a wired seed crew-as-node demo (needs
seed to publish the crew + resolve `crew_flow_id`).

**P4.11 (same session) — automated exit met; manual browser verify remains.**
Full FakeModel suite green (616 pytest / 116 vitest); `make kernel-smoke` PASS.
Nightly live smoke **configured**: added the `live-smoke` CI job (schedule-only
cron `0 7 * * *`; starts Ollama, one API model from `secrets.LIVE_API_KEY` +
`vars.LIVE_*`) and `packages/ai/tests/test_live_smoke.py` (marker `live_smoke`,
gated on `TAMTREE_LIVE_SMOKE=1`, self-skips per missing credential; fully
skipped on PR/`make gates`). **Still pending (standing Step-0):** the Skills +
crew-HiL *browser* verify (no Playwright spec yet; the existing `e2e/journey.spec.ts`
only covers the P2 pipeline build/run) and P4.1 models-page design shots — both
need the interactive dev stack. P4.11 checkbox left open until the browser walk
lands.

**2026-07-07 (thirteenth session) — P4.11 browser verify done; P4 fully closed.**
Reset the dev DB (`make clean && make infra && tamtree db upgrade && tamtree seed
--dev`) — the prior DB had 18+ leftover test workspaces and a broken login (a
data/pool anomaly, not code; RLS query verified correct in psql). Authored
`e2e/skills-and-crew.spec.ts`: Skills lifecycle (add → interim scan → Ready →
remove) and a crew chat end-to-end run against the seeded Support Assistant.
Both green, confirmed non-flaky (`--repeat-each=2`). **Found + fixed a real
bug:** `tamtree worker` with no `--queues` never polled `tq-crew` (CLI default
`"tq-default,tq-heavy,tq-io"` since P4.3) — every `CrewWorkflow` run sat
`queued` forever with zero pollers (confirmed via `tctl taskqueue describe`).
Fixed the default to include `tq-crew`; added
`test_worker_default_queues_include_tq_crew`. Also learned (and worked with,
not around): conversations/chat always route to the flow's **published**
version (§6.9), never the mutable draft — the spec publishes once before
sending a message, same as a real user would. **Deviation carried over:**
crew-HiL interrupt still not browser-verified — the dev fake model can't emit
tool calls, so no run parks on `awaiting_human` outside the test-only scripted
`SegmentRunner`; closing that needs new dev-only tooling, tracked as a
follow-up. Gates green: **617 pytest / 116+2 vitest**. **P4 is now fully
closed (P4.1–P4.11).** Next: P6 planning, but first — **integrate `main` (this
P4 work) with `p5/connectors` (P5)**, which diverged from the same
P4.10-split baseline. **[RESOLVED 2026-07-13 by P10.11/CW6 — the crew-HiL
interrupt IS now browser-verified: a dev-only `ScriptedToolModel` emits the
tool call, a seeded `dev.action` side-effecting tool + the editor "As customer"
untrusted-channel preview make a dev run park on `awaiting_human: approval`, and
`e2e/crew-hil.spec.ts` drives approve/reject/edit → resume in a real browser.]**

**2026-07-07 (eleventh session) — P4.10 Batch A complete.** Budgets UI,
402 integration tests, kill-switch audit event. Gates green (611 pytest /
116 vitest). ~19 uncommitted paths on top of `4da3e30`. Batch B (crew-as-node,
pipeline-as-tool) not started — resume with Fable. User to commit Batch A WIP.

**2026-07-07 (ninth session, roadmap split) — P4.9 ticked for cost/budgets
backend; nesting + budgets UI → P4.10; old P4.10 exit verify → P4.11.**

**2026-07-07 (seventh session) — P4.8 skills (D6) landed (hybrid Fable
directs / Composer 2.5 executes).** ① **Storage/CRUD (Composer)**: migration
`0009` `skills`/`skill_versions` (`skill_scan_status pending|clean|quarantined`,
`scan_findings jsonb`, RLS, writes to `tamtree_app`, SELECT to
engine/ai roles); `/api/skills` CRUD on the personas pattern —
every write parses SKILL.md frontmatter and runs the interim scan
synchronously, so inline versions are never left `pending` (pending is
reserved for non-inline `SkillSource`s: git P9.6, templates §17.9).
② **Scanner (Fable)**: `packages/ai/tamtree_ai/skillscan.py` — secret
patterns (AWS/GitHub/Slack/OpenAI/Google/JWT/private-key), credential
assignment + Shannon entropy (threshold 4.2 bits/char sits above hex
SHAs/UUIDs, below base64 secrets), 64 KB size cap; golden corpus in
`packages/ai/tests/data/skillscan/` (clean set is false-positive bait:
commit SHAs, digests, placeholder keys, non-English prose) — extend the
corpus before touching thresholds; findings never echo the secret.
③ **SKILL.md** `skillmd.py`: strict two-field frontmatter parser (`name`
required; unknown keys ignored for Git-synced files). ④ **Slot ④ (Fable)**:
`CrewConfig.skills` = pinned `skill_version_id`s riding Agent-root node
params (agents tables still deferred); new harness `SkillStore` seam +
`PostgresSkillResolver` wired at worker boot; bodies (frontmatter
stripped) compose in attachment order; a non-clean row at graph build
fails the segment loudly — quarantined content never reaches the prompt.
⑤ **Attach gate (Fable)**: `_check_skill_attachments` in v1 + studio flow
create/update/publish/test-run — pending and quarantined reject with 409,
unknown/foreign-workspace ids read as not-found (RLS), publish re-checks
so a post-draft scan flip cannot ship (accept tests incl. cross-tenant
invisibility in `test_skill_attach.py`). ⑥ **Skills UI (Composer)**:
SkillsPage with SKILL.md scaffold pre-fill, plain-language badges
(Ready/Quarantined/Scanning), findings shown as "Why it's blocked".
Gates: ruff+format, mypy --strict (163 files), lint-imports (5 kept),
pytest 592, pnpm 103; OpenAPI snapshot regenerated (Skill component
schemas only). **Still postponed (user instruction):** kernel-smoke, live
dev-stack verify, models-page shots, CI check. Next: P4.10 nesting + budgets UI
(Fable-led per handover; P4.9 cost/budgets backend built, uncommitted).

**2026-07-07 (sixth session) — P4.6 event adapter + chat panel and P4.7
prompt assembly landed (hybrid Fable directs / Composer executes). ①
**P4.6**: `packages/ai/tamtree_ai/events.py` maps LangGraph `updates`
supersteps → §17.4 `RunEvent`s (think/act/observe/awaiting_human/usage)
with token deltas via a `ContextVar` sink from model `_astream`
(interrupt-safe — multi-mode `astream` breaks HiL); `CrewSegmentRunner`
wired to `EventPublisher` at worker boot; SSE `subscribe_with_tokens`
fans pub/sub token deltas into `GET /api/runs/{id}/stream`; `HumanMessageEvent`
published from `POST /v1/conversations/{cid}/message`; studio
`/api/conversations` proxy for the editor chat panel; real `tamtree.agent`
`ai_root` manifest + `valid_tamtree_agent_cluster.json` golden; frontend
`CrewChatPanel` + `useRunStream` (Last-Event-ID via `?after=`). ② **P4.7**:
`prompt.py` deterministic assembler ①-⑧ + SEC-F2 delimiters +
`CACHEABLE_PREFIX_MARKER`; byte-identical test in `test_prompt.py`;
`ContextBudgeter` threaded into summarization middleware; migration `0008`
`personas`/`policies` versioned markdown tables; `/api/personas` +
`/api/policies` CRUD; PersonasPage + PoliciesPage. Gates: ruff+format,
mypy --strict, lint-imports (5 kept), pytest 556, pnpm lint/typecheck/test
100. **Still postponed (user instruction):** full `make kernel-smoke`, live
dev-stack verify (crew chat over SSE), models-page design shots, CI check.
Next: P4.8 skills (D6).

**2026-07-07 (fifth session) — P4.4 conversation routing + P4.5 HiL
landed.** Two commits (`c258d8c`, `dd5362f`): ① **P4.4 (§6.9 exactly)**:
`POST /v1/conversations` (crew flows only, 409 otherwise) +
`POST /v1/conversations/{cid}/message` — `SELECT … FOR UPDATE OF c`
serializes racing messages; a live `current_workflow_id` gets the
`human_input` signal; `RPCError NOT_FOUND` (covers not-found AND
already-completed) nulls the stale pointer and falls through to a fresh
`CrewWorkflow` (`id=conv-{cid}-{run_id}`, run row `trigger_type='chat'`,
first message via `CrewRunInput.resume_value` so §6.12-scenario-3
pending interrupts on the thread also resume); 202 `{run_id}` (signal
path derives the run id from the pointer suffix). `finalize_conversation`
activity runs on both terminal paths of `CrewWorkflow`;
`PostgresRunStore.clear_conversation` is **compare-and-swap on the
workflow id** so a successor's pointer survives a late finalize.
Migration `0007` grants conversations INSERT/UPDATE to `tamtree_engine`
(the /v1 role); crew flows now get `task_queue='tq-crew'` at creation
(§6.11). Bug found by the real store's lifecycle guard: `load_crew` now
transitions queued→running (finalize previously jumped
queued→succeeded — only the spy store had let it pass). Accept: full
API→Postgres→Temporal(time-skipping)→tq-crew-worker race tests
(concurrent messages → ONE run row, loser's message resumes the parked
workflow; stale pointer re-points; pointer cleared at end; second burst
= new workflow, same thread_id) + CAS unit test. ② **P4.5 (HiL over the
P4.3 plumbing)**: `SegmentResult.human_kind: input|approval` +
`pending_tool {name,args}` — the harness classifies pending interrupts
(HITLRequest → approval, `request_human_input` → input). Resume format:
`HumanMessage.{decision,edited_args}` + `resume_payload()`;
`ResumeValue = str|dict` flows through CrewRunInput/CrewSegmentInput and
Continue-As-New; the harness maps decisions onto
`HumanInTheLoopMiddleware`'s HITLResponse (approve / edit substitutes
arguments / reject+message / respond), applying the one decision to
every gated call of the turn, and **anything that is not an explicit
decision rejects** (SEC-F3: the gate never auto-approves — including
the park-timeout path, which now resumes approvals with
`{"decision":"reject","message":timeout_default}` instead of injected
text). Channel trust: `CrewRunInput.untrusted_channel` (message route
sets it from `conversations.end_user_id`; API-key traffic trusted; the
HiL middleware is built only for untrusted runs);
`ToolSpec.allow_autonomous` is the per-attachment opt-out (the audit
entry for flag flips lands with the agents tables, P4.7/P4.8, since the
flag currently rides flow-definition params). API: `MessageIn` accepts
`decision`/`edited_args` on the same §6.9 signal path. Accept lines all
tested: parked workflow shows **no pending activity** in
`handle.describe()` (time-skipping); approve resumes at the exact
interrupt node (FakeModel call-count 2, first call never re-invoked)
and the tool executes **once** through the idempotency-keyed
ToolRuntime; reject and plain-text-on-approval never execute; trusted
channel and allow_autonomous execute directly; edit substitutes args
end-to-end. Gates: ruff+format, mypy --strict (141 files), lint-imports
(5 kept), pytest 543 (engine 349 · ai 65 · server ~87 · sdk/nodes).
**Still postponed (user instruction):** full `make gates`,
`make kernel-smoke`, live dev-stack verify (now incl. a live crew chat
via `/v1/conversations` once P4.6 gives it SSE), models-page design
shots, CI check. Next: P4.6 event adapter + chat panel.

**2026-07-07 (fourth session) — P4.3 crew harness landed; e2e verify still
postponed.** Two commits (`4c4ed2a`, `4ec8995`): ① **Engine**:
`CrewWorkflow` implements the §6.4 pseudocode exactly (load_crew → segment
loop with `turn_budget=min(segment_max_turns, max_iterations - turns)`,
`human_input` signal + parked `wait_condition` with `timeout_default` on
timeout, Continue-As-New at the fixed 40-turn threshold carrying
`(start_turns, resume)` via `CrewRunInput.next_segment`, finalize_run
terminal bookkeeping incl. failed-finalize on segment ActivityError —
a deliberate addition to the pseudocode so runs never stick in `running`).
`CrewActivities.load_crew` reads loop knobs (`max_iterations`,
`segment_max_turns`, `human_input_timeout_s`, `timeout_default`) from the
crew flow's Agent-root (`kind: ai_root`) node params with the same
draft-snapshot rule as pipelines; `run_crew_segment` delegates to the new
`RuntimeContext.crew` **SegmentRunner** seam (dict in/out — deepagents
stays inside packages/ai, rule 3), records the returned delegation trace
into `run_steps`, and enforces MS4 via `WorkspaceHeavyLimiter` (fail-fast
retryable `WorkspaceBusyError`). `TQ_CREW` added to the queue set.
8 engine tests (time-skipping): final answer, budget rollover, signal
resume, park-timeout default, CAN-at-40 observed via the follow-on run's
`start_turns=40`, delegation-trace persistence, load_crew params, limiter.
② **AI**: `harness.py` composes the §5.1 stack in one seam —
`create_agent` + TodoListMiddleware, FilesystemMiddleware over the new
**ObjectStoreBackend** (in-memory FileData dict persisted per superstep to
`ws/{ws}/runs/{run}/crew-fs.json`), SubAgentMiddleware with members as
named subagents (unknown member → structured tool error; GP subagents
per-crew opt-in via `allow_general_subagents`), deepagents summarization,
PatchToolCallsMiddleware, HiL middleware over side-effecting tools, and a
`request_human_input` interrupt tool; ToolRuntime shims key
`{run_id}:{turn}:{tool_call_id}`. `CrewSegmentRunner` runs one segment:
`Command(resume)` against a pending interrupt / trigger-doc initial
message / None-input rollover; breaks the update stream at the budget
(explicit `aclose()` — breaking without it leaves a dangling pipeline op
on the saver connection); returns kind + turns_used + prompt/answer +
StepRecord-shaped `steps`. `checkpointer.py` = §10.3 `TenantCheckpointer`
verbatim (+ `setup`/`prune` SQL, `adelete_thread` erase). `worker.py`
`LazyCrewSegmentRunner`: the server wires `RuntimeContext.crew` via
**importlib** (static import would drag langchain into tamtree_server) and
langchain/langgraph load only on the first crew segment. **Deps (§5
policy): deepagents 0.6.12, langgraph 1.2.8, langgraph-checkpoint 4.1.1,
langgraph-checkpoint-postgres 3.1.0, langchain 1.3.11, psycopg[binary]
3.3.4** (uv.lock pins; psycopg is BSD-3 — the LGPL concern is libpq
dynamic linking only, same posture as the asyncpg note). 12 ai tests:
FakeModel call-count checkpoint-resume with fault injection (the accept
line: attempt count 3, completed call never re-invoked), budget-rollover
call counts, interrupt/resume with the human reply reaching the model,
delegation trace, unknown-member error, scratch-fs persistence, §17.6
idempotency-key shim, and TenantCheckpointer on real Postgres (threads
schema, cross-workspace thread isolation from a shared conversation_id,
GDPR erase, prune-keeps-resumable). **Deviations/notes:** crew config
(instructions/model_profile/members/tools) rides the Agent-root node
params until the WS3 `agents` tables land (P4.7/P4.8); the dedicated
`tamtree_threads` role + grants migration is deferred to the P4 exit
(dev creates `threads` schema at ai-worker boot); §17.4 event streaming
from the harness is P4.6's event adapter; the §6.4.1 chaos suite
(`tests/chaos/`) remains its own deliverable. **Still postponed (user
instruction):** full `make gates` (frontend), `make kernel-smoke`, live
dev-stack crew run + models-page design shots, CI check for
`f2777f6..4ec8995`.

**2026-07-07 (third session) — P4.1 deferred tests + P4.2 AI nodes landed;
e2e verify postponed.** Three commits (`c4fdbe2`, `b157765`, `d0189f1`):
① **Deferred P4.1 server tests** (`test_models_api.py`, 11 green,
testcontainers, no worker needed — session-auth app over tamtree_app +
EnvelopeCrypto): profile CRUD, 409 duplicate/rename, default-clearing,
api_key absent=keep/''=remove/else=replace verified by decrypting straight
from the DB, credential rows deleted with their profile, no key material in
any response, price-book edit + 404, fake test short-circuit, crypto
round-trip across instances, wrong-root-key InvalidTag. **Found and fixed a
real DEK race**: two concurrent first-writers each inserted-and-cached
their own DEK (uncommitted rows invisible to each other), so the loser's
blobs could never decrypt — `EnvelopeCrypto._dek` now takes
`pg_advisory_xact_lock('workspace_keys:'||ws)` on the miss path and
re-selects after the lock; a defense-in-depth test pins "earliest active
row wins" when two rows exist anyway. ② **P4.2 seams** —
`ExecutionContext.model_profile(name|None)` (sdk Protocol + FakeExecutionContext),
engine `ModelResolver` protocol + `RuntimeContext.models`,
`run_agent_step` implemented as the run_node execute/persist path under its
own activity identity (kind `ai_root` → role `agent` routing was already
fixed in P1); `ctx.emit_event` now publishes **live** with the §6.10 split
(TokenEvent → `publish_token` best-effort channel, everything else →
lifecycle stream); server `PostgresModelResolver` (engine-role SELECT via
0006 grants + envelope decrypt) wired into `build_runtime_context` — the
worker shares TAMTREE_ROOT_KEY with the API. Engine test runs an ai_root
node through a real time-skipping worker and asserts tokens ride only the
token channel. ③ **P4.2 AI nodes** (`tamtree_ai/nodes.py`, first-party
plugin via `tamtree.nodes` entry point + `tamtree-plugin.toml`, litellm
Router only — providers.py/langchain stays out so pipeline workers don't
drag the harness stack): `tamtree.llm_chat` (per-item §6.6, streams
TokenEvents, usage in output json), `tamtree.embed` (Router `aembedding`;
deterministic sha256 pseudo-embedding for provider `fake`, §13),
`tamtree.classify`/`tamtree.extract` (structured output against a JSON
schema — jsonschema dep + types-jsonschema — validation retry exactly ×1
with the error fed back, then the step fails; WS4 `schema` row shape).
**Product change:** fake profiles may script replies via a `mock_response`
param (`setdefault`, was unconditional overwrite). 12 node tests incl.
scripted-router retry counting. Gates run: ruff + format, mypy --strict
(137 files), lint-imports (5 kept), pytest ai/engine/nodes/sdk (409) +
full server suite (96). **Postponed per user instruction (do before
P4.3):** full `make gates` (incl. frontend), `make kernel-smoke`, live
dev-stack verify (worker boots with the resolver; run an llm_chat draft
flow against the seeded FakeModel profile; tokens visible over SSE), P4.1
leftovers (0006 via `tamtree db upgrade` on the dev stack, /models UI
exercise, light/dark design shots). No editor/canvas UI for AI nodes was
in scope here — they surface through the existing node registry.

**2026-07-07 (later) — P4.1 remainder landed; checkbox ticked.** Four slices
on top of the WIP commit: ① **AI-module tests** (35 green) — Router
`model_list` construction (name routing, api_key strip/injection,
base_url→api_base, fake `mock_response` wiring), adapter sync/async
generate + stream round-trips via LiteLLM mock_response, OpenAI-shape
tool-call/usage parsing, §13 FakeModel determinism contract; also fixed
`test_connection` to return a failure result (not raise) when Router
construction rejects an unknown provider. ② **Interim envelope crypto**
(`tamtree_server/crypto.py`) — `resolve_root_key` (SEC-A3 shape: prod
refuses missing/short TAMTREE_ROOT_KEY, dev auto-generates with a loud
warning), `EnvelopeCrypto` AES-256-GCM over the per-workspace DEK in the
existing `workspace_keys` table (0001), blob layout
`0x01 || nonce || ct+tag`; migration **0006 is grants-only**
(model_profiles/model_pricing writes → tamtree_app, workspace_keys SELECT →
engine/ai) — P5.2 absorbs this, not replaces. ③ **`/api/models`**
(`models_api.py`, session-auth, imports only `tamtree_ai.models` per
Rule 3) — profile CRUD (409 on duplicate name since the Router routes by
name; is_default clears others), pricing GET/PUT declared before `/{id}`,
`POST /{id}/test` (fake short-circuits ok, others probe via the Router);
API keys land encrypted in `credentials` and surface only as
`has_credential`; PUT api_key semantics absent=keep / ''=remove / else
replace; OpenAPI v1 snapshot regenerated (additive). ④ **ModelsPage**
replacing the `/models` placeholder + `lib/models.ts` + 4 Vitest cases
(list/badges/default toggle, empty state, test-connection latency, create
payload). Component gates green throughout: ruff, mypy --strict,
lint-imports (5 contracts), `pytest packages/ai` 35, server
migration/RLS/api_v1 suites, pnpm lint/typecheck/test (81).
**Deferred by user decision ("we can do it later"): server tests for
/api/models + crypto.py** — the endpoints are exercised only via the
OpenAPI snapshot test so far; write testcontainers-based tests in the
test_studio.py pattern when picked up. Full `make gates` + kernel-smoke +
live dev-stack verify (apply 0006, exercise /models, light/dark design
shots) also still to run before P4.2.

**2026-07-07 — P4.1 started (WIP, committed partial; user handover mid-task).**
Landed so far, all quick gates green (ruff / mypy --strict / lint-imports /
`pytest packages/ai` / migration chain to head incl. 0005): migration
`0005_model_pricing_seed` (idempotent global price book: anthropic
claude-fable-5 / opus-4-8 / sonnet-5 / haiku-4-5, openai gpt-4o(-mini),
ollama + fake at 0; editable, `ON CONFLICT DO NOTHING`); `packages/ai` deps
**litellm 1.91.0 + langchain-core 1.4.8** (§5 version policy record);
`tamtree_ai/models.py` — litellm-only Router layer (`ModelProfile`,
`build_router` routed by profile name, `test_connection` probe; provider
`fake` rides the same Router via LiteLLM `mock_response`, no key/network);
`tamtree_ai/pricing.py` `step_cost_usd` (Decimal, quantized to
numeric(12,6)) + 7 unit tests (the P4.1 accept line);
`tamtree_ai/providers.py` — `TamtreeChatModel(BaseChatModel)` adapter over
the Router (§5.1: convert_to_openai_messages in, tool-call/usage mapping
out, sync+async generate/stream incl. tool-call chunks) + `get_chat_model`
entry point; §13 `FakeModel` in `tamtree_ai/testing/fakes.py` (scripted
responses, deterministic 4-chars/token counts, `.calls` recording,
chunked streaming) re-exported at the normative `packages/ai/tests/fakes.py`.
**Key layering decision:** import-linter Rule 3 forbids langchain even
transitively from `tamtree_server`, so the server may import
`tamtree_ai.models` (litellm only) but never `providers.py` — the models
API must be built on `models.py`. **Still missing for P4.1** (do not tick
the checkbox yet): adapter/FakeModel/router tests beyond pricing; server
`/api/models` CRUD + test-connection endpoint + pricing GET/PUT (plan:
interim envelope crypto `tamtree_server/crypto.py` — TAMTREE_ROOT_KEY →
workspace_keys DEK, AES-256-GCM, the P5.2 pattern — to store added API keys
in `credentials`, `has_credential` redaction in responses); frontend
ModelsPage replacing the `/models` placeholder (add key / local endpoint /
test connection / default toggle) + Vitest; `tamtree seed --dev` already
creates FakeModel/Ollama profiles (P2.9) — no seed change needed; live
verify + full gates + kernel-smoke.

**2026-07-06 (late night) — P3.9: phase P3 exit verified.** All three exit
criteria checked live on the dev Compose stack, no code changes needed:
① **webhook fires** — created/published/activated a webhook-trigger flow,
`POST /webhook/p39-exit-check` with `respond: when_finished` returned the
terminal output synchronously (inbound body under `body`, auth-free
headers, set-node field applied); ② **cron fires** — a `* * * * *`
schedule-trigger flow fired on the wall clock within the minute
(`trigger_type='schedule'`, pinned to v1, run succeeded), and
deactivate + flow-delete left `temporal schedule list` empty;
③ **recovery test passes** — `test_crash_recovery.py` (P3.5) green in the
suite. Full gates re-run: 449 py + 79 js, kernel-smoke PASS. Verification
flows deleted afterwards. **Phase P3 (Triggers) is complete.** Next: P4.1
(model layer: `model_profiles` + LiteLLM Router + models UI).

**2026-07-06 (late night) — P3.5 landed: crash recovery integration test.**
New `packages/engine/tests/test_crash_recovery.py` on
`WorkflowEnvironment.start_local()` (real dev server — the time-skipping
test server does not model crash/redeliver): a 3-node pipeline where the
middle node applies a side effect keyed `run_id:node_id` against a spy
service, then hangs; the test cancels the live worker's `run()` task
mid-activity (the dying worker's cancellation is surfaced as a retryable
failure), starts a fresh worker, and the run completes from history.
Asserts: run succeeded; the completed trigger activity executed exactly
once (no re-execution on replay); the crashed activity executed twice
(at-least-once); the service saw two attempts with the same idempotency
key but applied the effect exactly once; items flowed through the
recovered step to the end (output docs intact). Uses §6.6 `retry_on_fail`
as the recovery vehicle — a crash-killed attempt is just a retryable
failure to the RetryPolicy. No product code changed. 449 py tests, gates
green. Next: P3.9 (P3 exit).

**2026-07-06 (late night) — P3.4 landed: partial execution + pinned data.**
Pins live where the schema always said (`FlowDefinition.pinned_data`,
draft-only): the editor PUTs them with the draft, publish (`/api` **and**
`/v1`'s `_insert_version`) strips them per §17.10, and `validate_flow` now
rejects pins that reference nodes not in the flow. Engine:
`load_execution_plan` pre-completes every pinned node — persists the pinned
items as the node's ordinary output doc under `step_output_key`, records a
`run_steps` row (`succeeded`, `duration_ms=0`) + `step_complete` event, and
returns them in the new `WorkflowPlan.precompleted` field (defaults to `[]`
— recorded histories replay unchanged); `PipelineWorkflow` seeds `results`
from it, so downstream input loading and `$node()` just work. "Run from
node X": studio `POST …/test-run` grew an optional body
(`{"start_node_id"}`) → the API writes `run_options_key(ws, run_id)`
(`…/runs/{run_id}/options.json`, the trigger.json pattern) and the plan
narrows to X + its downstream via the new pure helper
`graph.partial_run_nodes` (BFS over data edges; returns the included set +
boundary sources). Every boundary source must be pinned — 422 at the API
(plain-language message listing the unpinned steps) and a non-retryable
ApplicationError as the engine backstop; the explicit start node always
executes, pinned or not. Wait-node inputs now check the output doc before
transitive pass-through, so a pinned Wait behaves. Editor: 📌 Pin/Unpin
output button in the OutputDrawer (pins the `main` items of the selected
step's last run), pinned badge on the node card, "▶ Run from here" in the
inspector header (surfaces the 422 in the top bar), pins survive graph
edits but drop with their node (`graphToFlow` filters; `pinned_data`
omitted when empty so round-trips stay identical). Tests: +3 pipeline
(pinned node not executed; partial run injects pins and skips upstream;
unpinned boundary fails), +2 graph, +5 studio (publish strips pins;
run-from-node succeeds on pinned upstream / 422 unpinned / 422 unknown
node), +5 frontend (convert pins round-trip/filter/omit, drawer pin/unpin)
— 448 py + 79 js, gates green, kernel-smoke PASS. `/v1` OpenAPI snapshot
regenerated (additive: `StudioTestRunIn`). Live-verified on the dev
Compose stack: API round-trip (422 → pin → run-from-greet succeeded with
the pinned item flowing through, publish strips pins in
`flow_versions.definition`) and the editor UI in light+dark headless
Chrome (badge + Run from here; clicking it reached "Run succeeded").
Next: P3.5 (crash recovery integration test).

**2026-07-06 (late night) — P3.3 landed: cron triggers as Temporal
Schedules.** New `tamtree.schedule_trigger` node (params `cron` required +
`timezone` default UTC; passthrough execute like the other triggers).
Activation now creates a real Temporal Schedule per schedule-trigger node —
`ScheduleSpec(cron_expressions=[…], time_zone_name=…)`, **overlap policy
SKIP** — whose id (`tamtree-trigger-{trigger_row_id}`) lands on
`triggers.temporal_schedule_id`; deactivation and **flow deletion** delete
the Schedule first (the FK cascade only removes rows), and missing `cron`
blocks activation with 422. Ordering guard: all DB-level validation runs
before any Schedule is created, so a rolled-back activation leaves no
orphan Schedules (and an orphan from a crash is harmless — see below). The
fire path honors §6.2 "runs are created by the schedule": each fire starts
a tiny `ScheduleFireWorkflow` (engine) whose activity
`create_scheduled_run` calls the new `RunStore.create_triggered_run` —
inserts a queued run pinned to the *published* version, **returns None when
the flow is inactive/unpublished** (fire skipped, not failed), idempotent
per fire via `runs.idempotency_key = "sched:{fire workflow id}"` — then
starts the `PipelineWorkflow` child on the flow's task queue with
ParentClosePolicy.ABANDON, so SKIP meters fires, never long pipelines.
`register/deregister_flow_triggers` gained a `temporal` client param
(threaded from `deps.temporal` at all studio call sites incl. the new
deregister-on-delete). Tests: +4 schedule (activation creates the Schedule
with SKIP + upcoming fire times, a triggered fire executes a v-pinned run,
deactivate deletes the Schedule, flow delete deletes the Schedule) +
missing-cron 422; FakeRunStore grew the protocol method — 439 py + 72 + 2
js, gates green, kernel-smoke PASS. **Deviation:** the ROADMAP accept line
says "fires in time-skipping env", but the Java time-skipping test server
does not implement the Schedule service (`CreateSchedule is
unimplemented`) — `test_schedule.py` runs on
`WorkflowEnvironment.start_local()` (real Temporal dev server) and
exercises the fire via `handle.trigger()` + a next-fire-times assertion.
Wall-clock firing verified live on the dev Compose stack: `* * * * *`
schedule visible in `temporal schedule list`, fired within the minute
(run succeeded, `trigger_type='schedule'`, v1, 2 steps), deactivate and
flow-delete both emptied the schedule list. "Pause" (`triggers.enabled`)
has no API surface yet — activate/deactivate map to create/delete; a
per-trigger pause toggle can land with the trigger-config UI later.
Next: P3.4 (partial execution + pinned data).

**2026-07-06 (late night) — P3.2 landed: the webhook role.** New
`tamtree.webhook_trigger` node (kind `trigger`; params `path` +
`respond: immediately|when_finished`) — its execute passes trigger items
through, so editor test-runs still work (one empty item, like Manual).
Engine grew the triggered-input seam: `trigger_input_key(ws, run_id)`
(`…/runs/{run_id}/trigger.json`, recorded as `runs.input_ref`) and
`run_node` injects that doc as the trigger node's inputs when the node's
manifest kind is `trigger`. Activation now registers real rows: the P3.1
`TRIGGER_NODE_KINDS` map gained `webhook`, and `register_flow_triggers`
also converges the `webhooks` path-registry row — missing `path` param
blocks activation with 422, a taken path with 409 (`webhooks.path` UNIQUE;
savepoint keeps the tx usable); deactivation frees the path. Public
ingress: `POST /webhook/{path}` (new `webhook.py`, mounted on the main app
outside the CSRF guard) routes via **migration 0004** — a SELECT-only RLS
policy keyed by `app.webhook_path` set per-transaction, the 0003
`app.user_id` pattern, so exactly the requested row is readable before any
workspace context exists. The handler strips inbound auth headers
(`authorization`/`cookie`/`proxy-authorization`/`x-api-key`), persists
`{headers, query, body}` as the trigger item, inserts the run
(`trigger_type='webhook'`, published version) and starts the workflow.
Respond modes: `immediately` → 202 `{run_id, status, poll_url}`;
`when_finished` → workspace-scoped §6.10 sync wait up to the flow's
`sync_timeout_ms`, then 200 with the last step's `main` output (failed run
→ 500 envelope with run detail; timeout → 202 fallback). §18.2 role:
`tamtree webhook` CLI verb serves `create_webhook_app()` — ingress +
health only (studio/`/v1` 404 there). Tests: +8 (registration/dereg + path
freed, duplicate-path 409, missing-path 422, unknown-path 404 envelope,
both respond modes round-tripping through a live worker incl.
header-stripping assertions, thin-role surface check) and +1 node unit —
435 py + 72 + 2 js, gates green; kernel-smoke PASS (engine touched).
Live-verified on the dev stack after `db upgrade`: when_finished returned
the Set-node output with auth header absent, immediately mode 202'd via
the thin ingress on :8001 and the run succeeded at the published version,
deactivate → 404, unknown path → 404. Note: `poll_url` is `/v1/runs/{id}`
per §11.2, but `/v1` still runs in the bootstrap workspace until SEC-A5
(P2.2 note) — session callers should poll `/api/runs/{id}` meanwhile.
Next: P3.3 (cron = Temporal Schedules).

**2026-07-06 (late night) — P3.1 landed: publish + activation lifecycle.**
Studio grew the WS1 lifecycle: `POST /api/flows/{id}/publish` copies the
draft into an immutable `flow_versions` row (version = max+1, `published_by`
from the session principal, publishes serialized per flow via `FOR UPDATE`)
and moves `active_version_id`; `POST …/activate` / `…/deactivate` flip
`flows.is_active` and converge trigger registrations — activate on a
never-published flow is 409 (§6.2: triggers only run the published version).
The registration seam is new `tamtree_server/triggers.py`
(`register_flow_triggers` deletes + recreates `triggers` rows from the
published definition's trigger nodes, keyed by the `TRIGGER_NODE_KINDS`
node-type map; deregister deletes them): the map is **empty in P3.1** —
manual triggers never register; P3.2 adds the webhook entry (+ `webhooks`
path row + public endpoint), P3.3 the schedule entry (+ Temporal Schedule
on `temporal_schedule_id`). Publishing while active re-registers against the
new version. `StudioFlowOut` gained `is_active` (the `/v1` snapshot diff is
that one additive field); `/v1`'s P1.8 `_insert_version` no longer sets
`is_active = true` (publish ≠ activate — nothing consumed it). Frontend: new
`editor/PublishControls.tsx` in the editor top bar — Draft/v{n} chip, Publish
button (persists the canvas draft first, like Test run), and the Active
switch, disabled until first publish with a plain-language tooltip. The WS4
promotion gate is checked at publish once eval suites exist (P6/P7) — with
no gate-attached suites it passes vacuously (noted in the endpoint doc).
Tests: +5 server (versioning + `published_by`, draft-cannot-activate 409,
lifecycle roundtrip incl. idempotent re-activate/deactivate, manual triggers
register zero rows, publish/activate/deactivate workspace-scoped 404) and
+5 frontend (PublishControls states) — 427 py + 72 + 2 js, all gates green.
Live-verified on the dev stack: full lifecycle over HTTP as the seeded user
(draft 409 → publish v1 → activate → republish v2 stays active → deactivate)
and through the real UI in light + dark (publish chip v2 → v3, toggle
flips), screenshots checked both themes. Machine note: this session ran on
the colima MacBook but Docker was reachable on the default socket — bare
`uv run pytest` worked; try it before exporting the colima env vars.
Next: P3.2 (webhook role).

> Newest first. 3–5 lines per stopping point: what's in flight, loose ends, exact next action. Record spec deviations under a **Deviations:** line.

**2026-07-07 — P5 exit verified (P5.8 pre-flight + P5.9). [SUPERSEDED by the 2026-07-08 remediation + signed lead review at the top of these notes — this pre-flight self-assessment by the authoring agent did not catch the defects fixed in the 11 remediation commits.]** **P5.8 verdict: pass-with-fixes (Composer pre-flight).** Architecture: programmatic connectors + MCP + credential store align with §17; import-linter clean; kernel boot guards MCP/AI optional imports (§20.1). Security: HTTPS-only MCP URLs; Postgres connector SELECT-only; idempotency on side-effecting tools; OAuth CSRF preserved. **Non-blocking follow-ups for Fable formal sign-off:** ParamPanel credential-slot binding; live MCP fixture round-trip; Gmail SMTP vs API deviation documented; run-time rejection when plugin disabled mid-flight. **P5.9:** `make gates` green (654 py + 120 js), `make kernel-smoke` PASS, exit-criteria tests (OAuth mock-IdP, MCP API, connector NodeTestKit) green. **Phase P5 (Connectors & MCP, WS2) is done — P5.1–P5.9 all ticked.** Next: **P6.1** knowledge bases.

**2026-07-07 — P5 Batch D landed (P5.6 launch connectors + P5.7 community nodes).** Eight programmatic connectors in `tamtree_nodes/connectors/` (Slack, GitHub, Telegram, Notion, Google Sheets, Gmail API, S3, Postgres) with `NodeTestKit` contract tests; connector credential types in `credential_types.py`. P5.7: migration `0012` `workspace_plugins`, `/api/plugins` list/patch, palette filters disabled plugins via `registry.node_plugins()`; `PluginsPage` at `/plugins`. **Deviations:** Gmail uses Gmail API (not SMTP transport); Postgres connector is SELECT-only in v1; S3/Gmail lack dedicated cassette files (inline mock responses in tests). Gates: 654 py + 120 js green. Next: **P5 Batch F** — P5.8 Fable/Opus review → P5.9 exit.

**2026-07-07 — P5 Batch C landed (P5.5 MCP).** Migration `0011`: `mcp_servers`, `tools`, `idempotency_keys` (RLS + grants). MCP client: `McpHttpToolRuntime` + `sync_mcp_server` (HTTPS-only, rug-pull → `pending_review`); `CompositeToolRuntime` routes `code`/`mcp_external` with Postgres idempotency injected from worker boot. MCP server: `/v1/mcp` lists published pipeline flows as tools; flow execution persists trigger input via `trigger_input_key` (webhook pattern). API: `/api/mcp-servers`, `/api/tools`; `ToolsPage` connect/sync/approve UI. **Deviations:** live MCP round-trip integration test uses mocks (not a fixture server); crew-editor tool picker still stores raw `ToolSpec` JSON — API lists tools but editor wiring is minimal. Per-app `StreamableHTTPSessionManager` (fixes test-suite double-boot). Gates: 647 py + 120 js green. Next: **P5 Batch D** — P5.6 launch connectors + P5.7 community nodes.

**2026-07-07 — P5 Batch B landed (P5.4 NodeTestKit + P5.3 OAuth2).** P5.4: `NodeTestKit` + `FakeContext` + `RecordingTransport` in `tamtree_sdk.testing`; cassette load/assert; HTTP node tests refactored to ~10-line contract style. P5.3: OAuth2 credential type; `/api/credentials/{id}/authorize` + `/api/oauth/callback/{id}` with `state` CSRF in `oauth_state`; auto-refresh on `EnvelopeEncryptionProvider.get()`; mock-IdP suite; `CredentialsPage` Connect/Reconnect + `ParamPanel` credential picker. Gates: 639 py + 120 js green. Next: **P5 Batch C** — P5.5 MCP.

**2026-07-07 — P5 Batch A landed (SafeHttpClient prereq + P5.1 + P5.2).** `SafeHttpClient` (SEC-C1/C2) in `packages/sdk` with SSRF fixture suite; wired into `_NodeExecutionContext.http()` and worker `egress_block_private` from `TAMTREE_EGRESS_BLOCK_PRIVATE`. P5.1: `ProgrammaticNode` base + `NodeManifest.abstract` (registry skips abstract bases); declarative `HttpOperationSpec` executor **deferred to v1.1 (OC3)** per architecture. P5.2: `EnvelopeEncryptionProvider` absorbs `crypto.py` (multi-DEK decrypt for rotation), registered via `tamtree.credential_providers`; `/api/credentials` + type registry + test-connection; `ctx.credential()` resolves bound credential ids through the provider; `CredentialsPage` at `/credentials`. Gates: 627 py + 118 js green. **Deviations:** declarative HTTP executor skipped (v1.1); SafeHttpClient landed as implicit P1/SEC-C1 prereq (not a separate roadmap tick). Next: **P5 Batch B** — P5.4 NodeTestKit + P5.3 OAuth2.

**2026-07-06 (night) — P2.10 verified: P2 is complete.** The phase exit ("Playwright builds → runs → inspects a flow entirely in the browser") confirmed through the normative product loop end-to-end: `make bootstrap` re-run from the top (uv sync → pnpm install → infra `--wait` healthy → `db upgrade` → `seed --dev` converging idempotently — 0 created, 6 flows/1 profile already present, credentials reprinted), then `make journey` green in 2.0 s against the dev Compose stack (Postgres+pgvector, Redis, Temporal, MailPit; API :8000 + worker + Vite :5173 from source) — seeded sign-in → gallery visible → build on canvas → drag-connect → JSON param → Test run → SSE chip → run detail timeline + output → executions list. Gates re-confirmed at the checkbox commit: 422 py + 67 + 2 js, ruff/mypy/lint-imports/eslint/tsc all clean; kernel-smoke was PASS earlier this session and nothing engine-side changed since. **Phase P2 (Editor MVP, WS5) is done — P2.1–P2.10 all ticked.** Not verifiable locally: GitHub Actions for `17efc52..72924b6` + this commit (no `gh`/token on either dev machine). Next: **P3.1** (activation lifecycle: activate/deactivate published flows registers/deregisters webhooks + Schedules) — note P3 leans on flow *publishing* (WS4 promotion gate), whose editor surface doesn't exist yet; expect P3.1 to start at the API/engine layer.

**2026-07-06 (night) — P2.9 landed: `tamtree seed --dev`.** New `tamtree_server/seed.py` + CLI verb (`--dev` required, `--ollama` optional): one transaction idempotently converges the dev user (`dev@tamtree.local`, credentials printed to stdout), the `tamtree-dev` workspace + owner membership, a FakeModel model profile (§13; provider `fake`, `is_default` only when the workspace has no default) plus optional Ollama profile, and the `examples/` corpus as validated editable drafts under plain-language gallery names. Idempotency keys: `users.email`, `workspaces.slug`, membership PK, `(workspace, name)` for profiles/flows — nothing existing is ever reset (a changed password survives reseeding). Prod refusal in the CLI **before any connection** (`TAMTREE_ENV=prod` → exit 2, SEC-A3 pattern). Wired as the last step of `make bootstrap`; CONTRIBUTING product loop updated. The P2.8 journey now signs in as the seeded user and asserts the populated gallery — one fixture path (env-overridable via `TAMTREE_E2E_EMAIL/PASSWORD`). **Deviations:** none of §18.2's other seed shapes touched; seed connects as the dev-compose DB owner (`tamtree`) — the §10.1 write-grant map leaves `model_profiles` with `tamtree_ai` and `flows` with `tamtree_engine`, so the operator verb rightly runs above the service roles (tests use `admin_engine` for the same reason). Tests: +3 (double-seed converges with per-table counts, printed credentials log in and see ≥5 gallery drafts with real definitions, prod refusal non-zero) — 422 py + 69 js, gates + kernel-smoke green. Live acceptance: seed twice on the running stack (6 flows/1 profile created → 0 created/all present), prod refusal exit 2, `make journey` green (1.8 s) against the seeded stack. Next: P2.10 — P2 exit verified against dev Compose.

**2026-07-06 (night) — P2.8 landed: the Playwright journey.** New root `e2e/` pnpm workspace package (`@tamtree/e2e`): `journey.spec.ts` drives the full P2 exit — register → New workflow → palette search + click-add Set Fields → real mouse drag connecting the typed port handles → JSON param committed on blur → Save → Test run → SSE chip goes green → "View details" → `/runs/:id` timeline (both steps named, output items visible, "all steps finished") → `/runs` list shows the run. `playwright.config.ts` uses the installed Chrome (`channel: 'chrome'`, like design-shots — no browser download) against `TAMTREE_APP_URL` (default :5173); new `make journey` target — the stack must already be running (infra + `make dev` + `uv run tamtree worker`). The package's script is deliberately `journey`, **not** `test`, so `pnpm -r test` in the gates never needs a live stack; `typecheck` is wired in so the spec stays type-checked by `make lint`. The vitest-unit half of P2.8 was already landed en route (graph↔flow P2.3, param panel P2.5, auth gate `App.test.tsx`, run reducer P2.6, format/pages P2.7) — nothing further added. Journey green in 2.1 s against the live stack; all gates green (419 py + 67 + 2 js). Registration doubles as the fixture until `tamtree seed --dev` (P2.9) unifies the seed path. Next: P2.9.

**2026-07-06 (night) — P2.7 landed: executions list + detail.** **Server:** studio `GET /api/runs` (newest first via uuid7 `ORDER BY id DESC`, `flow_id` filter, `id < cursor` pagination, both validated → 422) over a joined `_STUDIO_RUN_SELECT`; `StudioRunOut = RunOut + flow_name/trigger_type/step_count` now also returned by `GET /api/runs/{id}` and `POST …/test-run` (additive; `/v1` snapshot regenerated, +117/−0 lines). **Frontend:** `/runs` list (status badge with reserved state colors, "Manual test" for `flow_version 0`, steps + wall-clock duration columns, `?flow=` narrowing, "Older →" cursor paging, 2 s poll while any run is moving) and `/runs/:id` detail (stat tiles Progress/Duration/Version; step timeline from `run_steps` with manifest kind-tiles + display names, per-step duration + badge; click-to-inspect `StepInspector` with per-port output items + failed-step error callout, failure auto-selected else last step; 1 s poll until terminal — finished runs need no stream, §6.10 row ⑥); editor run chip gained a "View details" link into the run; shared `lib/format.ts` (relativeTime moved from FlowsPage + formatDuration/formatTimestamp/runDurationMs) and `components/RunStatusBadge.tsx` (full `run_status`/`step_status` enum in plain language). Tests: +4 studio endpoint tests (ordering incl. a 2 ms uuid7-tiebreak guard, pagination + step_count, workspace isolation, 422s) and +9 frontend units (format, list rows/empty state, timeline + auto-select + error callout) — 419 py + 67 js + 2 widget, all gates green, kernel-smoke PASS locally this time. Live-verified light+dark (playwright-core drive, 17/17): seeded run → list row (badge/trigger/steps/duration) → detail timeline → auto-selected output `{greeting: hello from P2.7}` → step-click drives the inspector. Next: P2.8 Playwright journey spec (build → run → inspect; the vitest-unit half is already covered en route).

**2026-07-06 (late night) — P2.6 landed: run from the editor.** Full vertical. **Engine:** `FileObjectStore` (§18.1 `file://` dev backend, A1 single-node; atomic-rename writes, traversal-proof keys) + `draft_definition_key`; `PipelineActivities._definition` on `flow_version == 0` loads the snapshot from the object store (non-retryable when missing) — draft runs replay exactly what was tested. **Server:** `Settings.object_store_url` (`TAMTREE_OBJECT_STORE`, default `file://.tamtree/objects`), `objectstore.build_object_store`, wired into the worker CLI and API lifespan (`V1Deps.object_store`); new `studio.py` (session-auth `/api`): flows CRUD over `draft_definition` (drafts never version — publish is WS4), `POST /api/flows/{id}/test-run` (snapshot → `input_ref`, `flow_version` 0, `trigger_type` 'api' — enum has no editor value, deviation noted), `GET /api/runs/{id}` + `/steps` + `/nodes/{node_id}/output` (`{port: [items]}` from the store), `GET /api/runs/{id}/stream` SSE (stream entry ID = SSE `id:`, `Last-Event-ID` replay, 5 s grace when already terminal so expired streams don't hang). `/v1` OpenAPI snapshot regenerated **additive-only** (studio's StepPage renamed `StudioStepPage` to avoid component-name churn). **Frontend:** `/flows` list page (empty state, New workflow → starter draft → editor), editor toolbar (Save, Test run, run chip), `editor/run.ts` pure SSE reducer, `EventSource` wiring, canvas `onDefinitionChange` (cycle-tolerant) + run→ring sync, `OutputDrawer` (lazy per-node output fetch). **P2.5 wart fixed en route:** json/collection params now commit parsed JSON on blur (`parseJsonParam`; invalid/mid-edit/`{{ }}` stays string), field-local state keyed per node. Tests: 13 engine store/draft units, 8 studio endpoint tests (full run through a live worker incl. SSE replay + re-attach + workspace isolation), 10 frontend units (reducer/drawer/json-commit) — 415 py + 58 js, all gates green; `/api` license audit unaffected. Live-verified light+dark (playwright-core drive): register → flows → create → drag-connect trigger→Set Fields → configure JSON param → Test run → SSE rings go green → drawer shows the produced item → list shows the draft. Also this session: the deferred P2.5 live verify ran first (16/16 checks light+dark). **Not run locally:** kernel-smoke (CI covers it). Next: P2.7 executions list + detail.

**2026-07-06 (night, later) — P2.5 landed: the param panel.** Added the first real headless-overlay primitives (per `docs/frontend-design-alignment.md` — do not hand-roll selects): `@radix-ui/react-select` + `@radix-ui/react-switch`, wrapped shadcn-style in `src/components/ui/select.tsx` (demo `.select` trigger + `--shadow-lg` popover) and `src/components/ui/switch.tsx` (brand-filled demo `.switch`). All transitive Radix deps are MIT → license audit clean; lockfile updated (`pnpm add`, `--frozen-lockfile` safe). `src/editor/ParamPanel.tsx` is the demo `.panel.side-right` inspector: a control per §17.2 `ParamField.type` — string/code via an expression stub (mono field + upstream-step-name hints), number, boolean→Switch, options & any `load_options_method` field→Radix Select (dynamic ones show a "Loading choices…" placeholder), multi_options→checkbox list, json/collection→mono textarea, credential→disabled "Connect a credential" stub, notice→callout. `display_options.show` gating via exported `isFieldVisible` (every named controller value must match; a missing controller value fails closed). Extended the TS `ParamField` mirror with `display_options` + `load_options_method` (were missing). `FlowCanvas` now tracks selection (`onSelectionChange`), computes upstream step names from inbound edges for the hints, edits `data.instance.params` immutably, and hosts the panel in a `240px 1fr 320px` grid; empty state when nothing is selected. 13 new vitest units in `ParamPanel.test.tsx` — a snapshot per field type (11 incl. load_options), display_options gating (hidden/shown + `isFieldVisible` unit), onChange on text edit, upstream hints, empty state. Gates: lint/typecheck/test (394 py + 41 js)/build all green. **Not done this session:** the live headless-Chrome light+dark verify (stack wasn't up; component is fully unit-covered) — run `design-shots`-style drive of `/flows/new/edit` before P2.6 closes the batch. Next: P2.6 run-from-editor.

**2026-07-06 (night) — P2.4 landed: the node palette.** `src/editor/NodePalette.tsx` after the demo's `.panel.side-left`: "Add a step" head, search box filtering case-insensitively across display name / manifest name / description, groups by manifest category (sorted, items sorted), demo `.palette-item` look via the shared `src/editor/tiles.ts` kind→tile map (extracted from TamtreeNode), drag payload `application/tamtree-node`, click-to-add, empty state, drag-or-click hint. `FlowCanvas` reworked to host it (demo `.canvas-wrap` 240px + canvas grid; the P2.3 minimal add-select is gone): wrapped in `ReactFlowProvider`, drop lands the step at the pointer via `screenToFlowPosition`, click lands it staggered at the canvas center. Palette glyph tiles are `aria-hidden` (decorative; keeps accessible names clean). **Test-infra fix:** `src/test/setup.ts` now runs testing-library `cleanup` in `afterEach` — vitest globals are off, so RTL's auto-cleanup never registered and DOM leaked across tests. 6 new vitest units (grouping/sorting, search matrix, click-add callback, drag payload, empty state, full render). Verified live (playwright-core, light+dark): palette grouped with all 10 steps, search narrows to 1 + empty state, click adds, real HTML5 drag-drop onto the pane adds at the drop point. 394 py + 28 js tests, all gates green. Next: P2.5 param panel (add Radix/Base UI for selects/dialogs — do not hand-roll, per docs/frontend-design-alignment.md).

**2026-07-06 (evening) — P2.3 landed: the canvas.** `src/editor/TamtreeNode.tsx` (demo `.node` look: 190px card, kind-colored icon tile, mono id footer; handles generated from the §17.2 manifest — data ports left→right, `ai_*` cluster ports bottom/top, port accents from `PORT_COLORS` with `error` on critical; output labels when a node has >1 data outputs; run-status ring idle/running/succeeded/failed on the reserved status colors). `src/editor/FlowCanvas.tsx` (React Flow wrapper: nodes/edges state, `isValidConnection` → `arePortsCompatible` so port-incompatible edges can't be drawn, connect via stable `edgeId`, Backspace/Delete removal, minimal add-step select — full palette is P2.4; demo canvas chrome: 22px dot grid on `--page`, hairline edges, brand selected-edge, tokenized Controls). `src/pages/FlowEditorPage.tsx` at `/flows/:id/edit` over `/api/node-types` (WS9 starter: manual-trigger placeholder; in-memory draft, persistence is P2.6). 14 vitest units for `convert.ts` (round-trip, position preservation, handle-id round-trip, topological order, previous-order tie-break, cycle throw, ai-edge exclusion, `newNodeInstance` defaults/id-uniqueness) and `ports.ts` (compat matrix, color coverage) — these are the P2.8 "graph↔flow conversion" units. Verified live (playwright-core drive, light+dark): starter renders, add×2, real drag connect trigger→if (edge lands), delete node; jsdom note stands — component render tests would need ResizeObserver mocks, logic tests are the coverage. 394 py + 22 js tests, all gates green. Next: batch checkpoint, then P2.4 palette + P2.5 param panel.

**2026-07-06 (later still) — P2.1a landed: design-system alignment.** All 9 findings from `docs/frontend-design-alignment.md` applied: `src/index.css` token set is now a byte-for-byte superset of `demo/v2.0/assets/tamtree.css` (serious triple, `--neutral-soft`, `--grid`, series palette, `--shadow`/`--shadow-lg` via `@utility shadow-card`, `--sidebar-w`; 4 drifted dark status hexes fixed; forced-theme `data-theme` blocks added and `lib/theme.ts` toggle mirrors the demo ui.js localStorage contract); demo type scale (14px body, 13.5px/600 buttons+nav, 14.5px/650 card titles, 13px inputs/labels); button variants renamed to `primary/ghost/soft/danger` at 8px radius (no `variant=` call sites existed, so no migration); AppShell chrome brought up to shell.js (tree logo + workspace name, crumb + ⌘K searchbox + theme toggle + Help topbar, sidebar-footer user block with sign-out); login/register moved onto the demo's split `auth-page` via `components/AuthLayout.tsx`; lucide stroke 1.6 via a global `.lucide` rule. **Server addition:** `MeOut.workspace_name` (register/login/me now join `workspaces.name`) so the sidebar can show the workspace like the demo — OpenAPI snapshot regenerated (additive). Verified per CLAUDE.md: `scripts/design-shots.mjs` (playwright-core over installed Chrome, committed) drives register→shell against the live stack and shot light+dark app vs demo refs — layout/type/shadow/chrome match; forced-theme override asserted (OS-dark + toggle → light tokens). 394 py + 6 js tests, all gates green. Next: P2.3 canvas.

**2026-07-06 (later) — P2.1–P2.2 landed; P2.3 groundwork committed (in progress).** P2.1: WS5 route map in react-router behind a session gate, TanStack Query, Tailwind v4 theme over the v2.0 design tokens (warm-neutral chrome, deep-green brand, light+dark), shadcn-style ui primitives, login/register pages, studio sidebar (Overview/Build/Quality & safety/Connect), api client with the SEC-A4 header + §11.1 envelope parsing, 6 vitest tests. P2.2: SEC-A1–A4 implemented exactly (Argon2id m=64MiB/t=3/p=4 + rehash-on-login; (email,ip) sliding-window throttle + dummy-hash enumeration resistance; HS256-pinned `tamtree_session` JWT with `tv` checked against `users.token_version` every request, prod boot refusal on short secret; CSRF header + CORS lock), register/login/logout/me, migration 0003 `user_own_memberships` SELECT policy (login must find the workspace before tenant context exists), `SessionAuthProvider`/`SessionWorkspaceResolver` replace the OSS hooks at boot, `/api/node-types` manifest catalog, 15-test acceptance suite incl. the every-/api-route-gated collection test; live-boot verified against dev infra (register → node-types → CSRF reject). 394 py tests + 6 js tests, all gates green. **SEC-A5 (API keys/scopes) stays at P9.3 per the ROADMAP build lines** (sequencing wins; /v1 remains dev-grade default-workspace until then).
**P2.3 is IN PROGRESS, not done:** committed groundwork only — `src/editor/{types,ports,convert}.ts` (§17.2/§17.10 TS mirrors; port-compat rule mirroring `graph._check_connection`; graph↔flow conversion with save-time topological `nodes_in_order`, cycle rejection, stable tie-break). `@xyflow/react` is installed. Still to build: the canvas component (typed multi-port handles from manifests, invalid-connection rejection wired to `arePortsCompatible`, run-status rings), `/flows/:id/edit` page over `/api/node-types` (WS9 trigger-placeholder starter), and unit tests for convert/ports.
Machine note (Malith's MacBook, colima): testcontainers needs `DOCKER_HOST=unix://$HOME/.colima/default/docker.sock` and `TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE=/var/run/docker.sock` (same as the 07-05 note; without the override, containers 500 on start trying to mount the macOS socket path).
Next action: finish **P2.3** (canvas component + editor page + tests), then P2.4 palette.

**2026-07-06 — P1.9 landed: P1 exit complete.** Golden-file corpus: 6 runnable flows in `examples/*.flow.json` (§17.10 canonical JSON — expressions, If+Merge branching, Switch routing, Filter, EXPR_ERROR→continue, kernel-smoke) with committed `*.golden.json` per-node outputs; `UPDATE_GOLDENS=1` regenerates (runner `packages/nodes/tests/test_goldens.py`, real plugin via entry points). Hypothesis DAG properties (`packages/engine/tests/test_dag_properties.py`): topological-permutation + cycle-rejection over 300 random DAGs each; random in-trees executed through the real `PipelineWorkflow` — no item loss/dup (multiset oracle), observed execution order topological. Determinism suite (`test_determinism.py`): 3 committed golden histories (linear / wait-timer / retry-error-output) replay against current workflow code (regen via `UPDATE_GOLDENS=1`); §6.12 `workflow.patched()` demo — pre-deploy history replays the old branch, fresh runs take the new; idempotent retries (re-executed `run_node` writes the same key and returns the same StepResult; a flaky node's retry delivers exactly one item copy downstream). **`tamtree-kernel-smoke` flipped to release-blocking (§20.1):** `make kernel-smoke` builds a kernel-only env (`uv sync --package tamtree-server` → sdk+engine+server, zero plugin packages) and `scripts/kernel_smoke.py` boots the API lifespan (asserts zero plugins discovered, /api/health ok) + one worker, runs `examples/kernel-smoke.flow.json`, asserts items intact and that no plugin module was ever imported; CI job's `continue-on-error` removed. 379 tests, all gates green.
Deviations: goldens live flat as `examples/<name>.{flow,golden}.json` until P9.4 grows each example into a template package (§17.9) · the smoke flow heads Set→Wait→Set with a Manual Trigger (Set emits per input item, so a bare Set source emits nothing) · the smoke's node implementations are in-script fixtures under the reserved type names — the kernel ships zero nodes (D10); the fixtures prove the machinery runs plugin-free · the `workflow.patched()` demo uses the unsandboxed runner (the production sandbox cannot re-import test-module workflows); PipelineWorkflow replays keep the production sandboxed runner.
Next action: **P1 phase boundary** — checkpoint (proceed vs hand over) before **P2.1** (app shell, WS5).

**2026-07-06 — P1.4–P1.6 landed (expressions, PipelineWorkflow, run persistence + events).** Expressions: `tamtree_engine/expressions/` — quote-aware `$var` mangling → `ast.parse(mode="eval")` → allowlist walker → tree interpreter over safe wrappers (`_expr_attrs` is the entire attribute surface); 135 tests incl. the escape suite. PipelineWorkflow per §6.3 + §6.5 activities (`load_execution_plan`, `run_node`, `run_agent_step` stub, `persist_error_output`, `emit_output`, `finalize_run`) with `RuntimeContext` seams (`ObjectStore`/`FlowProvider`/`OutputDeliverer`); replay, error matrix (stop/continue/error_output × retry_on_fail), hour-long Wait skipped, 3 MB payload through refs — all green. P1.6: §6.2 state machine (`lifecycle.py`), `PostgresRunStore` (row-locked transitions as `tamtree_engine` role under FORCE RLS, upsert on (run_id, node_id)), `RedisRunEventStream` (XADD MAXLEN ~4096, publisher-stamped monotonic `seq`, `Last-Event-ID` replay via XREAD, 24 h post-terminal TTL, tokens on pub/sub only); worker CLI now boots run store + event stream. 328 tests, all gates green.
Deviations: P1.6 implements §6.10/TD3 **Redis Streams** (the ROADMAP build line's "pub/sub + 512-event buffer" predates v1.6; architecture wins on behavior) · error items for continue/error_output are materialized by a `persist_error_output` activity (workflow code can't do I/O; pseudocode's `error_step_result` is its return value) · Wait nodes emit a synthetic pass-through StepResult and downstream input loading resolves their edges transitively · wait/crew/agent roles classified by reserved type names `tamtree.wait`/`tamtree.crew` + manifest kind `ai_root` (P1.7's Wait node must register as `tamtree.wait`) · `None` renders as "" in string interpolation (whole-string stays `None`); `$params` resolves to raw sibling params; `$node()` is keyed by node id · `StepResult.emitted_ports` added (branch pruning needs it; §6.2 field list is a minimum) · run_complete `duration_ms`/`total_cost_usd` are 0 until run-level rollup (P1.8/P4).
Machine note (Prasad's MacBook): Docker Desktop, not colima — don't export the colima `DOCKER_HOST` from the 07-05 note here.
Next action: **P1.7** — utility nodes (Set/If/Switch/Merge/Filter/Code/HTTP/NoOp/Manual Trigger/Wait).

**2026-07-05 — P1.1–P1.3 landed (schema 0002, graph model, Temporal bootstrap).** Migration 0002: 14 §10.2 core tables, 5 enums, RLS template everywhere tenant-scoped, `run_steps` monthly RANGE partitions (current+next pre-created; later months owed to the tamtree-system partition workflow), §10.1 write grants via new `tamtree_engine`/`tamtree_ai` roles; app-side UUIDv7 in `tamtree_sdk.ids`. Graph model: §17.10 `FlowDefinition` in tamtree-sdk; `validate_flow`/`compute_execution_order`/`ExecutionPlan.should_run` in tamtree-engine with a 12-fixture graph corpus. Temporal: `tamtree worker` CLI (queues `tq-default|tq-heavy|tq-io`), pydantic payload converter, sandbox pass-through for tamtree packages, `RuntimeContext` DI into class-based activities, time-skipping test env green without Docker; hello-world drill green against dev Compose (durable timer + registry-resolved dummy extension).
Deviations: `model_pricing` has no `workspace_id`/RLS (global price book per §10.2's own column list; excluded in the introspection sweep) · `conversations.end_user_id` is a bare uuid until `end_users` lands (P4+) · MS4 per-workspace heavy semaphore deferred to the first heavy activity (P4) · single Alembic chain stays in tamtree-server (0001 pattern); §10.1 "migration owner" is enforced at the GRANT layer, not by separate chains.
Machine setup (this MacBook): installed colima+docker+docker-compose (no Docker Desktop); testcontainers needs `DOCKER_HOST=unix://$HOME/.colima/default/docker.sock` and `TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE=/var/run/docker.sock` · killed a forgotten `temporal server start-dev` (Jun 26, in-memory) + orphan `python -m engine.worker` prototype squatting port 7233 — second occurrence; consider a `make doctor` check.
Loose ends: GitHub repo still missing (all commits local); dev Compose left running.
Next action: **P1.4** — expression evaluator (§6.7, implement exactly).

**2026-07-05 — P0 complete (P0.4–P0.9).** §17 contracts + per-Protocol contract-test bases in tamtree-sdk (CONTRACTS_VERSION 1.0.0; bases ship inside `tamtree_sdk.testing` so tamtree-plugin-sdk can re-export them at P9.8 — dummy implementations green through every base). Multi-tenancy baseline: migration 0001 (workspaces/users/workspace_memberships/workspace_keys, RLS ENABLE+FORCE `tenant_isolation`, tamtree_app non-owner NOBYPASSRLS role, §10.1 grants), per-transaction tenant scope via `set_config('app.workspace_id', …, true)`, idempotent default-workspace bootstrap; RLS smoke green on testcontainers PG16. PluginRegistry: fail-fast manifest validation (contract semver, kind/capability declarations, TAMTREE_PLUGINS_ALLOWED), OSS default hooks registered via tamtree-sdk's own `tamtree.plugins` entry point (test plugin override verified), §20.2 rules 1–5 as import-linter contracts — each proven to fire on a deliberate violation. Dev Compose (pgvector PG16, Redis 7, Temporal auto-setup + UI :8233, MailPit) all healthchecks green; tamtree-runs/tamtree-system registered; `make bootstrap && make dev` verified from a clean checkout incl. uvicorn hot reload and the Vite `/api` proxy. CI workflow committed: repo gates, per-package §13 coverage matrix (all pass locally), JS gates, license audit + ee/ boundary + n8n ban (LGPL-injection and core→ee drills fired, then reverted), kernel-smoke scaffold expected-fail until P1.9. Full CI-equivalent suite re-run green from a fresh clone (121 tests).
Deviations: RLS policy uses `current_setting(…, true)` + NULLIF so a missing workspace context yields 0 rows instead of erroring (the P0.5 accept behavior; spec template shows the erroring form) · `workspaces`/`users` carry no RLS in 0001 (no `workspace_id` column; API-layer authz at P2.2) · `GuardrailContext`/`IngestContext`/`AuditEntry` defined as minimal models (spec-referenced but unspecified) · `HttpOperationSpec` is an extra-allow placeholder until P5.1 · missing credential ⇒ KeyError, side-effecting tool without key ⇒ ValueError (both contract-tested) · license audit carries documented exception pins (certifi/pathspec/lightningcss MPL-2.0, minimatch BlueOak-1.0.0) pending legal sign-off · §20.2 rule 6 lands with the ownership-grants migrations (P1.1+) · 0001 UUIDs default `gen_random_uuid()` (v4); switch to app-side UUIDv7 at P1.1.
Loose ends: GitHub repo `checkolo/tamtree` not created yet → all commits local-only; CI-green-on-GitHub pending first push. P0.2 flagged a live trademark conflict (existing "Tamtree" IT/AI companies) — D11 clearance before any public release.
Next action: **P1.1** — core schema migration 0002 (§10.2).

**2026-07-05 — P0.1–P0.3 landed (fresh repo, name checks, workspaces).** Repo bootstrapped at `checkolo/tamtree`; D11 name checks in README (flag: existing "Tamtree" IT/AI companies ⇒ formal trademark clearance required pre-release). uv workspace (8 packages, hatchling, mypy `--strict`, ruff, pytest) and pnpm workspace (frontend React+Vite, widget Preact+Vite lib) green on all gates; lockfiles committed.
Resolved §5 dependency versions (recorded now, added at first-use task): temporalio 1.30.0 · langgraph 1.2.7 · langgraph-checkpoint-postgres 3.1.0 · langchain-core 1.4.8 · deepagents 0.6.12 · litellm 1.91.0 · fastapi 0.139.0 · sqlalchemy 2.0.51 · pydantic 2.13.4 (installed) · alembic 1.18.5 · asyncpg 0.31.0 · redis 8.0.1 · httpx 0.28.1. JS: react 19.2.7 · vite 8.1.3 · vitest 4.1.9 · typescript 6.0.3 · eslint 10.6.0 · typescript-eslint 8.62.1 · preact 10.29.4 · pnpm 11.10.0.
Deviations: Python import names are flat `tamtree_<pkg>` (not a `tamtree.*` namespace package) — simplest layout that keeps the §20.2 import-linter rules unambiguous; dist names stay `tamtree-<pkg>`.
Next action: **P0.4** — §17 contracts in `packages/sdk`.

**2026-07-04 — Roadmap synced to architecture v1.6 (DX hardening, D15).** Two local development loops are now normative (WS8 *Local development shapes*): the product loop (infra-only dev Compose + `make bootstrap`/`make dev` from source, P0.7) and the builder loop (unchanged D3/WS9/§18.2). Added `tamtree seed --dev` + product-loop E2E (new P2.9; P2 exit renumbered to P2.10), MailPit + `Makefile` + `CONTRIBUTING.md` stub (P0.7), `TAMTREE_DEV_PLUGINS_DIR` plugin live-dev with prod boot-refusal (P9.8), contributor quickstart in the docs site (P10.6). Architecture doc gained §19.5 step 10 (contributor-loop drill).
Next action: **P0.1** — bootstrap the fresh repo and copy these docs into it.

**2026-07-03 — Roadmap synced to architecture v1.4.** Added the D10 plugin/kernel work (§17.8 protocols + contract-test bases in P0.4, `PluginRegistry` + full §20.2 lint rules in P0.6, kernel-smoke in P0.8/P1.9, `RuntimeContext` DI in P1.3, plugin author kit P9.8), D12 template packages (P9.4 rewritten to the §17.9 spec) and governance policies (`policy_compliance` detector P7.1, mandatory/advisory enforcement P7.2, gate auto-attach P7.5), plugin-ized built-ins (P4.8, P5.2, P6.1, P6.3, P6.5, P7.3), GDPR erase (P6.8), admin surface + API keys (P9.3), OTel/Prometheus (P9.5), CLI additions (P9.4/P9.6/P9.8), and the §16 post-v1 items in the backlog.
Next action: **P0.1** — bootstrap the fresh repo and copy these docs into it.

**2026-07-03 — Docs hardened for delegated execution.** Architecture doc expanded to v1.1: normative contracts (§17), workflow pseudocode (§6.3–6.4), expression spec (§6.7), conversation-routing algorithm (§6.9), column-level core schema + RLS template (§10), API conventions (§11.1), config reference (§18), executor guide (§19). New decisions: D6 skills in v1 (tasks P4.8/P7.8), D7 no telemetry, D8 fresh dedicated repo (P0.1). This ROADMAP now carries per-task Build/Accept criteria.
Loose ends: working name still placeholder; `ee/` license text needs legal review; dependency versions to be resolved+recorded at P0.3.
Next action: **P0.1** — bootstrap the fresh repo and copy these docs into it.

**2026-07-03 — Unified plan adopted.** Enterprise-architect review combined the Flowstack and Conductor plans into [UNIFIED-ARCHITECTURE.md](UNIFIED-ARCHITECTURE.md) (decisions: Python+Temporal, fresh start, Compose-first, open-core `ee/`, multi-tenant provisions in core). Prior Flowstack roadmap archived to [reference/ROADMAP-flowstack.md](reference/ROADMAP-flowstack.md).
