# CLAUDE.md

Guidance for Claude Code sessions in this repository.

## What this repo is

The **Tamtree product codebase**, the community edition.

- **The code wins on behavior.** The public description of how the parts fit
  together is the docs site's architecture page (docs.tamtree.io/architecture/,
  `docs/architecture.md` in the docs repo). A change in how the parts fit
  together updates that page.
- The docs site (docs.tamtree.io) lives in its own repo, `tamtree-ai/tamtree-docs`
  (checked out beside this one as `../tamtree-docs`); write and lint pages there.
  No `docs/` folder remains here: the knowledge HTTP contract is
  `schemas/knowledge-http.yaml` (Apache-2.0). The docs build generates its
  `reference/` pages from this repo (`scripts/gen_docs_reference.py`), so a
  change here can break the docs build: renaming a "Learn more" slug, a Protocol
  member or a CLI flag shows up in that repo's CI (nightly against `main`).
- **`CHANGELOG.md` is for users.** Add an entry under `[Unreleased]` for every
  user-facing change, written for someone running Tamtree: what changed and
  what they need to do. No internal ticket or review codes.

## Gates (run at the end of a batch; `main` is always green)

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
uv run lint-imports                                      # import-layer rules
pnpm lint && pnpm typecheck && pnpm test && pnpm build   # when JS is touched
make schemas-check && make clients-check                 # when contracts move
make studio-types-check                                  # when a Studio (/api) route or model moves
```

**GitHub Actions runs nothing on push or PR.** CI is local: `make ci` runs
every gate that needs no Docker (the lines above plus per-package coverage, the
JS build, licences, kernel/wheels, generated files and docs); `make ci-smoke`
runs the Compose, prod-overlay and restore smokes and trivy (`make infra-down`
first). Run `make ci` before pushing to `main` and `make ci-smoke` before a
deploy that touches the image or `deploy/`. kind/Helm and OpenTofu run only
from Actions → ci → Run workflow.

Nothing stops a red push, so `schemas-check`/`clients-check` matter most: run
them whenever a `FlowDefinition` field, a `/v1` schema or an API route changes.
The generated clients and the OpenAPI snapshot are committed artifacts and
drift silently.

**When** these run is governed by the Test execution policy at the bottom of
this file: the slow ones run once at the end of a batch, not after every edit.

## Commit conventions

- Message format: `type(scope): summary`.
- **Do not add `Co-Authored-By`, `Generated with`, or any other AI-attribution
  trailers to commit messages or PR bodies.**

## Security invariants (do not skip)

Past security defects sat at the **seam between two individually correct
features**, and each feature had been reviewed only against its own design.

**Standing rule.** When a feature lets tenant data choose a **response header,
a tool, or a destination**, its review must name the **origin** the result is
served from and the **channel** the data came in on. Write both down in the
PR. If you cannot name them, the review is not done.

Invariants. Do not weaken these without a new, recorded decision:

- **Webhook replies are sandboxed.** `/webhook/*` shares the studio origin, so
  every authored reply gets `Content-Security-Policy: sandbox; default-src
  'none'` + `nosniff`, and cookie/CSP/CORS/`Refresh` headers are dropped
  (`webhook.py` `FORCED_RESPONSE_HEADERS`). Any *new* route that returns
  tenant-chosen content types or headers on the studio origin needs the same
  treatment and a test for it.
- **Bundled data services are never published on every interface.** Compose
  binds Qdrant and Ollama to `127.0.0.1` only. Docker's published ports bypass
  UFW. A new bundled service gets no `ports:`, or a loopback one.
- **Dependencies stay audited.** `make deps-audit` (weekly in
  `.github/workflows/deps-audit.yml`) fails on any known advisory not accepted
  in `security/audit-ignore.toml`, and every acceptance carries a reason and an
  expiry ≤ 90 days. Never accept on "probably unreachable". Name the code path
  you checked. Bump within the major first. A major bump of a transitive
  dependency is its own decision, not a lockfile side effect
  (`uv lock -P 'pkg>=fix,<next-major'`).
- **Externally triggered runs are an untrusted channel.** Only `schedule`,
  `eval` and `api` with no end user are trusted (`untrusted_trigger`, an
  allow-list: a new trigger type is untrusted until added). An agent/crew step
  in any other run gates side-effecting tools. Per-tool `allow_autonomous` is
  the opt-out.
- **"Read-only" is not "sends nothing".** A tool whose arguments leave the
  workspace sets `ToolSpec.egress` (MCP tools always count). After an untrusted
  read, or on an untrusted channel, an egress call parks unless its URL was seen
  verbatim in content the model did not write.
- **Self-host is single-tenant, so sign-up closes after the first account**
  (`TAMTREE_ALLOW_OPEN_SIGNUP` opts in), and `declare:plugins` requires an
  instance operator.

## Release safety (do not skip)

- **The two-release rule.** A migration works with the previous release's
  code: a release may add, and the release after may remove. A drop,
  rename, retype or `SET NOT NULL` carries a `# two-release:` comment saying
  why the previous release no longer reads it. The migrate job runs
  pre-upgrade, so old pods meet the new schema for the whole rollout.
- **An index on a hot table is `CONCURRENTLY`**, inside
  `op.get_context().autocommit_block()`. `test_migrations_linear.py` lints
  both rules for every migration after `1795300000`.

## Keeping rules in one place (do not skip)

- **A cross-cutting rule is enforced by a test, not a comment.** If a
  docstring says "every caller must", the same change adds a guard test
  that fails when a caller does not.
- **Before adding a helper to an API module, search for it.** If the same
  five lines exist in another module, lift them to a shared module in the
  same change.

## Local development

`make bootstrap` once, then two terminals (see CONTRIBUTING.md):

- `make dev` — the API (hot reload, :8000) and the Vite dev server (:5173).
- `make worker` — both Temporal workers: `runs` (flow and crew execution) and
  `tamtree-system` (knowledge ingest, evals, skill scans, Composer). They do
  **not** hot-reload: rerun `make worker` after changing code they execute,
  or runs keep using the old code. Without a worker, runs stay queued.
  `make worker-runs` / `make worker-system` start just one; `make kill-workers`
  stops them.

Infra (Postgres+pgvector, Redis, Temporal, MailPit) runs in
`deploy/docker/docker-compose.dev.yml` (`make infra`, `make infra-down`); the
product runs from source.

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
   or generated clients, the workflow executor, shared base
   classes/types/utilities, auth, and any rename or delete of a public symbol.
   Small, local, additive changes are **not** risky — keep going.
5. **When the work is done, run the narrow tests without asking.** The
   ledger's **narrow** commands (the specific test files/`-k` filters the
   batch touched) run automatically once at the end of the batch — do **not**
   ask first. Report the result. Only the **full gates** (whole
   `pytest`/`pnpm test` suite, `pnpm build`, Playwright/e2e, `schemas-check`,
   `clients-check`) need approval: ask (AskUserQuestion) before launching
   those, never unprompted. Clear the ledger once the narrow run passes.
6. **Never lose a deferred test.** The scratchpad dies with the session. If a
   session ends with the ledger non-empty, write the outstanding commands
   under an explicit **"Tests not yet run"** heading in the PR description (or
   wherever your team keeps its hand-over notes) — the next session runs them
   first.
7. **Commits.** Commit per change as usual, but a commit made with tests
   deferred says so in its body (`tests deferred`).
8. **User-triggered runs are exempt.** When the user explicitly asks for
   `/verify`, `/regression-test`, a specific test command, or any other
   verification, run it — the policy governs what *you* start on your own
   initiative, not what the user asks for.

This changes **when** the slow gates run inside a batch, never **whether** they
run: `main` is still always green, and a batch is not "done" until step 5
passes.
