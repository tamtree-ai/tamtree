# Contributing to Tamtree

> User-facing docs live in their own repo, `tamtree-ai/tamtree-docs`, published at
> <https://docs.tamtree.io/>; how the parts fit together is [Architecture](https://docs.tamtree.io/architecture/).
> This page is the contributor quickstart: the from-source product loop, the
> gates, and plugin live-dev.

## Before you start

- **Contributor License Agreement.** Before your first pull request can merge,
  accept the [Contributor License Agreement](CONTRIBUTOR_LICENSE_AGREEMENT.md).
  The CLA check comments on your pull request with the sentence to reply with;
  you only do it once. You keep the copyright in your work. If you contribute
  for your employer, check that you are allowed to (section 7).
- **Code of Conduct.** Everyone taking part follows the
  [Code of Conduct](CODE_OF_CONDUCT.md).
- **Talk first about big changes.** A new public API, a change to plugin
  contracts, a database migration or a new dependency starts as an issue, so
  the design is agreed before you write it ([GOVERNANCE.md](GOVERNANCE.md)).
  Small fixes can go straight to a pull request.
- **Security problems** are reported privately, never in an issue or pull
  request: see [SECURITY.md](SECURITY.md).
- **Dependencies** must be under a license the policy below allows, and
  generated or copied code needs its source and license named in the pull
  request (CLA section 6).

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (manages Python 3.12 automatically)
- Node 20+ with corepack (`corepack enable` gives you the pinned pnpm)
- Docker (for the infra Compose stack and testcontainers-based suites)
- [Deno](https://deno.com/) — only if you work on JavaScript Code nodes
  (`brew install deno`, or point `TAMTREE_DENO_BIN` at a binary elsewhere). The
  deployed images ship it; locally its tests skip when it is absent.

## The product loop

```sh
make bootstrap   # uv sync + pnpm install + infra up + db upgrade + seed --dev
make dev         # API with hot reload on :8000 + Vite dev server on :5173
```

`make bootstrap` ends by printing the seeded dev credentials
(`dev@tamtree.local`) — sign in with those and the example-flow gallery is
already populated. Re-running it is safe: `tamtree seed --dev` is
idempotent, and it refuses to run under `TAMTREE_ENV=prod`. The Playwright
journey (`make journey`, with a worker running via `uv run tamtree worker`)
signs in with the same seeded user.

### Set a root key before you store any credential

```sh
cp .env.example .env
printf 'TAMTREE_ROOT_KEY=%s\n' "$(openssl rand -base64 32)" >> .env
```

The `tamtree` command loads a working-directory `.env`, so this reaches the API,
both workers, and every CLI subcommand. Real environment variables always win
over it, which is why deployments (Compose `environment:`, a Helm Secret,
`TAMTREE_ROOT_KEY_FILE`) are unaffected by whatever is in yours.

Skip it and `TAMTREE_ROOT_KEY` is unset, so the boot generates an **ephemeral**
key — it logs "stored credentials will not survive a restart", and it means it.
Every restart, including every `--reload` from saving a Python file, permanently
strands every credential in your dev database, and the api and worker hold
different keys from each other in the meantime.

`make dev` runs everything from source: edit Python under `packages/` and
uvicorn reloads; edit the frontend and Vite hot-reloads. The Vite dev server
proxies `/api` to the API. Backing services (Postgres+pgvector, Redis,
Temporal + UI on :8233, MailPit on :8025) run in Docker via
`deploy/docker/docker-compose.dev.yml`; the product itself does not.

## Authoring a plugin

Extensions (guardrails, eval judges, memory/knowledge/skill sources, vector
stores, credential providers, nodes) ship as standalone PyPI packages — no
monorepo checkout needed (§20.5):

```sh
pip install tamtree-plugin-sdk      # re-exported Protocols + manifest schema + contract-test bases
tamtree new plugin my-ext --family knowledge_sources   # scaffold the distribution
# implement the Protocol, write tamtree-plugin.toml, then:
tamtree plugin test .               # validate the manifest and run the SDK contract tests
```

`tamtree new plugin` renders the whole distribution with the two silent traps
already avoided ([Building a plugin](https://docs.tamtree.io/developer-guide/package/plugins/) walks it
end to end; [Extension contracts](https://docs.tamtree.io/developer-guide/package/extension-contracts/) is the contract
detail); or copy
[`examples/plugins/tamtree-guardrail-example/`](examples/plugins/tamtree-guardrail-example)
by hand — a complete `GuardrailDetector` with manifest, entry
point, and a contract-test subclass. If your extension is a REST endpoint plus a
mapping from its response to records, `tamtree new extension --declarative`
renders YAML instead: no Python, and it installs at runtime on Cloud.
Users `pip install` your wheel and the
`PluginRegistry` discovers and validates it at boot (contract-semver and
declared capabilities are enforced; an unlisted plugin under
`TAMTREE_PLUGINS_ALLOWED` is refused).

For live iteration against a dev Compose instance, point
`TAMTREE_DEV_PLUGINS_DIR` at a directory of plugin checkouts — boot
editable-installs each one. Dev-only: a prod boot with the variable set
refuses to start, so the allowlist can never be bypassed in production.

### Changing the extension model — the checklist

Two rules the §17.8 capability matrix carries, to check before you push a change
to either tier:

- **State cross-tier parity.** A capability added to one tier says, in the same
  change, whether the other tier gets it or why not. Silent divergence is how two
  tiers become a fork instead of a ladder — so a declarative-only or code-only
  addition needs a sentence in the matrix, not just a passing suite.
  `TODO(DP-I)`: mechanical enforcement wants a structured per-tier capability
  inventory to diff, which is the Extension Builder track's to build; until then
  this line is the enforcement.
- **State every family.** A new entry-point group adds its `SUPPORTED_TIERS` row
  in the same commit (`tests/test_tiers.py` fails otherwise), and each ❌ carries
  its one-line reason.

## Gates

Run these before every commit:

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
uv run lint-imports                                  # §20.2 Open/Closed rules
pnpm lint && pnpm typecheck && pnpm test && pnpm build   # when JS is touched
```

Or `make gates`. `main` is always green: a pull request merges only with
every gate passing. A change in behavior updates the docs page it affects, in
`tamtree-ai/tamtree-docs`, alongside the pull request; a change in how the parts
fit together updates [Architecture](https://docs.tamtree.io/architecture/).

## Rules that are enforced mechanically

- Coverage gates (§13): engine ≥ 90 %, ai/guardrails/evals/sdk ≥ 85 %,
  server/nodes ≥ 80 %, frontend ≥ 70 % (from P0.8 CI).
- Import boundaries (§20.2): `uv run lint-imports` — **7 contracts**: e.g.
  nothing imports an application extension, only `packages/ai` touches deepagents/langchain, the
  kernel never imports a concrete extension, and no core package imports
  anything under [`plugins/`](plugins/) (Rule 7 — vendor neutrality).
- License policy (§18.3): MIT/Apache-2.0/BSD/ISC/PSF-family only; GPL/LGPL/
  AGPL/SSPL/BUSL/fair-code are refused in CI.
- No telemetry, no n8n code or packages, no payloads through Temporal
  history, no table without `workspace_id`+RLS except `users` (§19.4).
