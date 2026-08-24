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
  work. ~524 lines; safe to read whole.
- `ROADMAP-SESSIONS.md` — the session notes, **split out of `ROADMAP.md` on
  2026-08-24** (they were 61% of it). **Prepend** a note at every stopping
  point — the file is reverse-chronological, newest first. Historical record:
  **grep it, never read it whole** (~54K tokens).
- Executor protocol: §19 of the architecture doc.

## Reading budget (do not skip)

**Never read these in full — grep them, or read a named `§`/phase range with
`sed -n`:** `docs/architecture.md` (~77K tokens), `ROADMAP-SESSIONS.md` (~54K).
e.g. `grep -n 'P10.14' ROADMAP-SESSIONS.md`, then `sed -n` the hit; for the
architecture doc, grep the `§N` heading and read that section only. `ROADMAP.md`
is the tracker and is safe to read whole.

## Gates (run before every commit; `main` is always green)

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
   - **Stop & hand over** — prepend a note to `ROADMAP-SESSIONS.md`, commit,
     push, end the session.
3. When asking, summarize what the batch delivered and name the next few
   tasks (e.g. "P1.3–P1.5 done, gates green. Next batch: P1.6–P1.8.
   Proceed or hand over?").
4. If the user is unresponsive or the session must end, default to
   **Stop & hand over** — never start a new batch on an assumption.

## Local development

`make bootstrap` then `make dev` (see CONTRIBUTING.md). Infra runs in
`deploy/docker/docker-compose.dev.yml`; the product runs from source.
