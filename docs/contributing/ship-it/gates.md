# Gates and boundaries

Find out what blocks a merge: every CI job, the coverage floors, the import rules, and the checks on generated files.

!!! info "Before you start"
    For people about to open a pull request, or wondering why CI failed. You need nothing set up to read it. About 10 minutes.

Everything here is read from `.github/workflows/ci.yml` and the `Makefile`. Section numbers such as §10.1 refer to the [architecture document](../../architecture.md). If this page and the workflow file disagree, the workflow file is right.

## What CI runs on every push and pull request

| Job | What it checks |
|---|---|
| `repo-gates` | `ruff check`, `ruff format --check`, `mypy`, `lint-imports` |
| `migration-history` | `scripts/check_migrations_append_only.py`: a migration already on `main` keeps its `revision`, `down_revision` and file name (§10.1) |
| `python-tests` | pytest for each package, with a coverage floor for each (below). Includes `test_migrations_linear.py`, which fails a branch that forks the migration history. |
| `js-gates` | `pnpm lint`, `typecheck`, `test` and `build`, and the widget's gzipped size budget |
| `license-audit` | the licence policy for Python and JavaScript dependencies, and a ban on n8n packages |
| `kernel-smoke` | starts the API and a worker with no plugin packages installed. The specification makes it release-blocking (§20.1): do not release while it fails. |
| `public-wheels` | `make public-wheels-check`: the two published packages, `tamtree-plugin-sdk` and `tamtree-exec`, install in a fresh environment without the kernel, and the example plugin's contract tests pass against them |
| `clients` | `make clients-check`: the generated client SDKs match the OpenAPI schema |
| `studio-types` | `make studio-types-check`: the Studio API (`/api`) schema snapshot and the frontend's generated types (`lib/studio-api.gen.ts`) are current. A `lib/*.contract.ts` file then holds each hand-written type to them in `pnpm typecheck` |
| `schemas` | `make schemas-check`: the generated JSON Schemas match the models |
| `docs-reference` | `make docs-check`: the six generated reference pages (CLI, environment variables, expression scope, node types, run events, schemas) match the code |
| `docs-build` | `mkdocs build --strict` (no broken links) and `make docs-lint` |
| `build-image`, then `compose-smoke`, `prod-compose-smoke`, `restore-smoke`, `helm-smoke`, `trivy-scan` | the deployment: Compose starts, TLS works, backup and restore work, the chart installs on kind, and the image has no HIGH or CRITICAL CVEs |
| `tofu-validate`, `tofu-chart-values` | each OpenTofu stack and module validates, and the chart values the stacks generate render |

`live-smoke` runs only on the nightly schedule, because it spends real API tokens and needs Ollama installed. It is the one job that calls real model providers; the others use a fake model.

## Coverage floors

Each package in the `python-tests` matrix must reach its own floor (`--cov-fail-under`), so a well-tested package cannot hide a gap in a thin one (§13):

| Package | Floor |
|---|---|
| `engine` | 90% |
| `sdk`, `ai`, `guardrails`, `evals` | 85% |
| `server`, `nodes`, `runner` | 80% |

The matrix still lists `sdk`, which was renamed `kernel` on 2026-09-27. That leg points at a folder that no longer exists, so it fails until the matrix is updated. `kernel`, `plugin-sdk`, `exec`, `authoring` and `testkit` have no floor of their own.

## Import rules

`uv run lint-imports` checks nine contracts, set in the root `pyproject.toml` under `[tool.importlinter]`. Some contract names still say `sdk` where the package is now `kernel`.

1. Dependency direction: `server` → `engine`, `ai`, `nodes`, `guardrails`, `evals`, `runner` → `kernel` → `plugin-sdk` and `exec`. A package imports only from layers below it, and packages in the same layer cannot import each other.
2. Nothing in `packages/` imports `ee/`.
3. `deepagents`, `langchain` and `langgraph` are imported only in `packages/ai`, so a kernel-only start never needs them.
4. `engine` and `ai` reach extension families only through the registry, never by importing a concrete class from `guardrails`, `evals`, `nodes` or `runner`.
5. `plugin-sdk` imports no other Tamtree package.
6. `authoring` is for developers only: no Tamtree service imports it. Workflows are compiled on the author's machine, and only the compiled YAML reaches the API.
7. Core packages never import `plugins/*`. `plugins/` sits beside `packages/`, not inside it. Each plugin is listed by hand both in `root_packages` and in this rule; `test_plugins_home.py` fails CI if a plugin is in one list and not the other.
8. Plugins import only the plugin SDK.
9. `exec` imports no other Tamtree package.

[Repository map](../find-your-way/repo-map.md) draws the same layers as a diagram.

One more rule lives in a test rather than a contract: **no new module imports `studio` or `v1`**. Those two are route modules, and shared logic belongs in a module that imports neither. `test_studio_v1_importers.py` lists today's importers. A new one fails the test, and so does a listed one that stopped importing them, so the list can only get shorter.

## Licences and boundaries

`license-audit` runs two checks:

- **Licence policy.** `scripts/audit_licenses.py` reads the output of `pip-licenses` and `pnpm licenses list`. It allows MIT, Apache-2.0, the BSD family, ISC, the Python licences, PostgreSQL, Zlib, Unlicense and CC0, and fails on GPL (including LGPL and AGPL), SSPL, BUSL, Elastic, Commons Clause and fair-code licences.
- **No n8n.** A search of every manifest and lockfile for `n8n`, `n8n-nodes` and `@n8n/` fails the job if any are found (§19.4).

## Generated files

Each of these has a target that regenerates it and a check that fails when the committed copy is out of date:

| What | Regenerate | Check |
|---|---|---|
| Typed client SDKs (`clients/`) | `make clients` | `make clients-check` |
| Studio API types (`openapi_studio.json`, `lib/studio-api.gen.ts`) | `make studio-types` | `make studio-types-check` |
| Resource JSON Schemas (`schemas/`) | `make schemas` | `make schemas-check` |
| `docs/reference/` (six pages) | `make docs-reference` | `make docs-check` |
| The declared plugin requirements | `tamtree plugin export-requirements` | `make plugins-requirements-check` (needs a database, so it runs inside `compose-smoke`) |
| Helm's copy of the alert rules | `make monitoring-sync` | `make monitoring-sync-check` (runs inside `helm-smoke`) |

The first three checks regenerate the files, then run `git diff --exit-code`. In CI that catches both a stale file and a hand-edit, since the regenerated copy differs from what was committed. Locally there is a trap: if you edit a generated file without committing and then run the check, it overwrites your edit without telling you. Edit the source the file is generated from, never the file. Every generated page carries a do-not-edit banner. None of these checks is part of `make gates` (lint plus tests).

## Not a gate: `journey.sh`

`examples/packages/support-triage-suite/journey.sh` describes itself as release-blocking, but no CI job runs it. It is a manual walkthrough: clone, install, compile, validate, push, test, evaluate and package an example, against a running dev stack. `make journey` runs a different, Playwright-based suite. Finding 24 of the [deployment review](deployment-review.md) records the gap; see also [The package journey](../../developer-guide/package/journey.md).

## Migrations stay linear

Three separate checks keep the Alembic history straight:

- `tamtree db upgrade` refuses to run on more than one head (`packaged_heads()` in `packages/server/tamtree_server/db/preflight.py`), so a forked history stops the upgrade instead of picking one branch.
- `test_migrations_linear.py`, part of `python-tests`, fails a branch that forks the chain, before it merges.
- `test_migrations_append_only.py` (in `python-tests`) and the `migration-history` job (`scripts/check_migrations_append_only.py`) catch what the linear test cannot: re-parenting a migration already on `main`. The chain stays linear with one head, but every database already past that revision silently skips it. `make migrations-check` runs the same script locally, and `make lint` includes it.

[Data model](../deep-dives/data-model.md#migrations) explains why, and §10.1 of the architecture document has the full rules.

## Next

- [Get set up](../get-set-up.md): what to run before a commit.
- [Repository map](../find-your-way/repo-map.md): the package layers the import rules enforce.
- [Releasing](releasing.md): the checks specific to cutting a version.
