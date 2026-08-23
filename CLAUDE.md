# CLAUDE.md

Guidance for Claude Code sessions in this repository.

## What this repo is

The **Tamtree product codebase** (bootstrapped at P0.1 per decision D8).
- `docs/architecture.md` — authoritative spec (wins on **behavior**). **The only
  one, since 2026-08-02.** The planning repo's `UNIFIED-ARCHITECTURE.md` used to
  make the same claim; two authoritative specs for one product drifted in both
  directions across 49 hunks, and both fell behind the code. That copy is now
  frozen as history and everything it held has been merged here. Record every
  behavior change in this file — there is no counterpart to reconcile against.
- `ROADMAP.md` — task tracker with per-task Build/Accept lines (wins on
  **sequencing**); tick each task's checkbox **in the same commit** as the
  work; update Session notes at every stopping point.
- Executor protocol: §19 of the architecture doc.

## Gates (run at the end of a batch; `main` is always green)

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
uv run lint-imports                                      # §20.2 rules
pnpm lint && pnpm typecheck && pnpm test && pnpm build   # when JS is touched
make schemas-check && make clients-check                 # when contracts move
```

`schemas-check`/`clients-check` are CI gates that nothing else runs locally, so a
break in them survives until CI says so — one stayed red across two phases of the
workflow-nodes branch. Run them whenever a `FlowDefinition` field, a `/v1` schema
or an API route changes: the generated clients and the OpenAPI snapshot are
committed artifacts and drift silently.

**When** these run is governed by the Test execution policy at the bottom of
this file: the slow ones run once at the end of a batch, not after every edit.

## Commit conventions

- Message format: `type(scope): Px.y summary` (see ROADMAP executor protocol).
- **Do not add `Co-Authored-By`, `Generated with`, or any other AI-attribution
  trailers to commit messages or PR bodies.**
- **Do not commit or push as "Cursor Agent"** (or any other AI git identity) —
  never change git config; commits and pushes use the user's normal identity.

## Checkpoint protocol (do not skip)

Work is delivered in batches with an explicit go/no-go from the user between
batches — frequent enough that they can steer, not so frequent that every
task needs a click.

1. **Batch** = roughly **2–3 roadmap tasks** (`Px.y`), stopping early at any
   natural boundary (end of a phase, a risky or product-shaping task ahead,
   or anything needing a product decision). Do **not** ask between every
   single task.
2. **After finishing a batch**: gates green, each task committed, then
   **stop and ask** (use the AskUserQuestion tool when available) with
   exactly two choices:
   - **Proceed** — continue with the next batch of roadmap tasks.
   - **Stop & hand over** — update Session notes in ROADMAP.md, commit,
     push, end the session.
3. When asking, summarize what the batch delivered and name the next few
   tasks (e.g. "P1.3–P1.5 done, gates green. Next batch: P1.6–P1.8.
   Proceed or hand over?").
4. If the user is unresponsive or the session must end, default to
   **Stop & hand over** — never start a new batch on an assumption.

## Local development

`make bootstrap` then `make dev` (see CONTRIBUTING.md). Infra runs in
`deploy/docker/docker-compose.dev.yml`; the product runs from source.

## Test execution policy (do not skip)

The gates above are slow — the frontend suite alone is thousands of tests.
**Never re-run them after each individual change.** They run once, at the end
of a batch, with the user's go-ahead.

1. **Defer by default.** When a prompt asks for several changes or fixes,
   implement **all** of them first. After each change, do **not** run tests —
   append the test requirement to the session's deferred-test ledger instead.
2. **The ledger.** One file per chat session, at the scratchpad path given in
   the session prompt: `<scratchpad>/pending-tests.md`. Create it on the first
   deferral. One entry per change: what changed, which files, and the
   **narrowest** command that would prove it (e.g.
   `uv run pytest tests/api/test_runs.py -k detail`, `pnpm test src/runs/`).
3. **Cheap static checks are not tests.** `ruff check`, `ruff format --check`,
   `mypy`, `pnpm lint`, `pnpm typecheck` may be run — but **once per batch at
   the end**, not per edit. The slow gates (`pytest`, `pnpm test`,
   `pnpm build`, `lint-imports`, `schemas-check`, `clients-check`, Playwright)
   are always deferred to step 5.
4. **Stop early only for genuinely breaking changes.** If a change could break
   behavior broadly, **stop, say what changed and why it is risky, and ask
   permission to run the relevant tests** rather than stacking more work on a
   possibly-broken base. Treat as risky: DB schema/migrations, `/v1` contracts
   or generated clients, the executor protocol (§19), shared base
   classes/types/utilities, auth, and any rename or delete of a public symbol.
   Small, local, additive changes are **not** risky — keep going.
5. **When the work is done, ask before running.** Summarize the ledger and ask
   (AskUserQuestion) whether to run the **narrow** commands, the **full
   gates**, or **nothing yet**. Run only what is approved; never launch the
   suite unprompted. Clear the ledger once the approved run passes.
6. **Never lose a deferred test.** The scratchpad dies with the session. If a
   session ends with the ledger non-empty, copy the outstanding commands into
   ROADMAP.md Session notes under an explicit **"Tests not yet run"** heading
   before committing — the next session runs them first.
7. **Commits.** Commit per task as usual, but a commit made with tests deferred
   says so in its body (`tests deferred: see ROADMAP session notes`).
8. **User-triggered runs are exempt.** When the user explicitly asks for
   `/verify`, `/regression-test`, a specific test command, or any other
   verification, run it — the policy governs what *you* start on your own
   initiative, not what the user asks for.

This changes **when** the slow gates run inside a batch, never **whether** they
run: `main` is still always green, and a batch is not "done" until step 5
passes. Mirrored from the planning repo's `CLAUDE.md`.
