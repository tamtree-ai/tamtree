# Gates and boundaries

*For: developers who want to know what actually blocks a merge, not what's
believed to. Assumes: nothing — this page cross-checks `.github/workflows/`
and the `Makefile` directly, and two of its own claims about other gates
turned out to be wrong when checked this way (below).*

Every job below is read from `.github/workflows/ci.yml` on this branch, not
inferred from a doc. If a claim here and the workflow file disagree, the
workflow file has drifted or this page has — either way, re-derive rather
than trust prose, including this page's.

## What CI actually runs, per push and PR

| Job | Gate |
|---|---|
| `repo-gates` | `ruff check`, `ruff format --check`, `mypy`, `lint-imports` |
| `migration-history` | `scripts/check_migrations_append_only.py` — a landed migration's `revision`/`down_revision`/filename is frozen (§10.1) |
| `python-tests` | pytest per package, **coverage floor per package** (below) — includes `test_migrations_linear.py`, which fails a forked Alembic history before it merges |
| `js-gates` | `pnpm lint`, `typecheck`, `test`, `build`, + the widget's gzip size budget |
| `license-audit` | Python + JS license policy, the `ee/` header check, an n8n-package ban |
| `kernel-smoke` | boots API + worker with **zero plugin packages** installed (release-blocking) |
| `clients` | `make clients-check` — generated SDKs match the OpenAPI schema |
| `schemas` | `make schemas-check` — generated JSON Schemas match the SDK models |
| `docs-reference` | `make docs-check` — the six generated reference pages match the code |
| `docs-build` | `mkdocs build --strict` — no broken internal links |
| `build-image` → `compose-smoke`, `prod-compose-smoke`, `restore-smoke`, `helm-smoke`, `trivy-scan` | the deployment surface: Compose up, TLS termination, backup/restore, a kind/Helm install, HIGH/CRITICAL CVE scan |
| `tofu-validate`, `tofu-chart-values` | Terraform validates; Helm chart values agree with the Terraform module's expectations |

`live-smoke` is the one job that **doesn't** run on every push — it's
nightly-only (`schedule` trigger), because it burns real API tokens and needs
a local Ollama pull. Every deterministic job above runs on FakeModel;
`live-smoke` is the one real round-trip against actual providers.

## Coverage floors (§13, `python-tests` matrix)

| Package | Floor |
|---|---|
| `engine` | 90% |
| `sdk`, `ai`, `guardrails`, `evals` | 85% |
| `server`, `nodes`, `runner` | 80% |

Enforced with `--cov-fail-under` per package, not a repo-wide average — a
well-tested package can't hide a gap in a thin one.

## Import-linter — 7 contracts (§20.2 Open/Closed rule set)

`uv run lint-imports`, config in the root `pyproject.toml`
`[tool.importlinter]`. This is CI-enforced, not a convention:

1. **Dependency direction:** `server → engine|ai|nodes|guardrails|evals|runner
   → sdk`. Nothing below can reach up.
2. **Nothing in `packages/` imports `ee/`.**
3. **`deepagents`/`langchain`/`langgraph` only inside `packages/ai`** — the
   reason a kernel-only boot never needs them.
4. **`engine`/`ai` reach extension families only through the SDK registry** —
   never a concrete `guardrails`/`evals`/`nodes`/`runner` import.
5. **`sdk` imports no other Tamtree package** — it's the leaf.
6. **`authoring` is developer-time only** — no Tamtree service imports it;
   compile happens on the author's machine, and only the compiled YAML
   crosses the API.
7. **Core packages never import `plugins/*`** (vendor neutrality) — `plugins/`
   is a sibling of `packages/`, not a child, and that placement is what makes
   this rule legible without a wildcard match. Each plugin is listed by hand
   in both `root_packages` and this rule's `forbidden_modules`;
   `test_plugins_home.py` fails CI if a plugin is in one list but not the
   other.

See [Repository map](../find-your-way/repo-map.md) for the same graph drawn as a diagram.

## License and boundary checks (`license-audit`)

- **License policy:** MIT/Apache-2.0/BSD/ISC/PSF-family only, both
  ecosystems (`pip-licenses` + `pnpm licenses list`, checked by
  `scripts/audit_licenses.py`). GPL/LGPL/AGPL/SSPL/BUSL/fair-code fail CI.
- **`ee/` header check** (`scripts/check_ee_headers.py`) — the open-core
  boundary is checked mechanically, not just by import-linter Rule 2.
- **n8n ban** — a grep across every manifest and lockfile for
  `n8n`/`n8n-nodes`/`@n8n/`, refusing the package outright (§19.4).

## Contracts that drift silently

Three generated artifacts, each with a `make X` / `make X-check` pair — the
check target **regenerates first**, so it catches "the committed file is
stale," not "someone hand-edited the generated output." That's a real
distinction: a hand-edit to `docs/reference/node-types.md` would be silently
overwritten by the regenerate step, not flagged, which is why every generated
page carries a do-not-edit banner instead of relying on the gate.

| Artifact | Regenerate | Check |
|---|---|---|
| Typed client SDKs (`clients/`) | `make clients` | `make clients-check` |
| Resource JSON Schemas (`schemas/`) | `make schemas` | `make schemas-check` |
| `docs/reference/` (6 pages) | `make docs-reference` | `make docs-check` |
| Declared plugin requirements | `tamtree plugin export-requirements` | `make plugins-requirements-check` (needs a DB — not in `ci.yml`, runs inside `compose-smoke` instead) |
| Helm's copy of the alert rules | `make monitoring-sync` | `make monitoring-sync-check` (wired into `prod-compose-smoke`/`helm-smoke`) |

## Two things that looked like gates and weren't

Found by writing this page and the `package/` section against the actual
workflow file, not by assumption — worth remembering as a pattern, not just
as two corrected facts:

- **`journey.sh` is not release-blocking CI.** No job in `ci.yml` references
  it; `make journey` runs a different Playwright suite than the one
  `journey.sh` drives. It's a manual build → run → inspect walkthrough, not a
  gate. (Deployment-review finding 24, still open on the product side — see
  `docs/developer-guide/package/journey.md`.)
- **`docs-check`/`schemas-check`/`clients-check` regenerate before diffing**,
  so a hand-edit to any of the three generated surfaces is silently
  overwritten rather than reported. If you're debugging "why didn't CI catch
  my manual edit to `docs/reference/cli.md`" — it isn't supposed to; the
  do-not-edit banner is the only defense against that particular mistake.

## Migration hygiene (§10.1)

Three separate mechanisms, not one gate wearing three hats:

- **`tamtree db upgrade` fails fast on multiple Alembic heads** (`packaged_heads()`
  in `packages/server/tamtree_server/db/preflight.py`) — a forked history is a
  boot refusal, not a silent pick-one.
- **`test_migrations_linear.py`** (part of `python-tests`) fails a PR whose
  branch forked the chain, before it merges.
- **`test_migrations_append_only.py`** and the standalone `migration-history`
  CI job (`scripts/check_migrations_append_only.py`) catch the narrower case
  the linear test can't: re-parenting a migration *already on `main`* to sort
  by timestamp stays linear and single-headed, but silently skips that
  revision on every database already stamped past it. `make migrations-check`
  runs the same script locally, and it's folded into `make lint`.

Full rationale in [Data model](../deep-dives/data-model.md) and architecture.md §10.1.

## See also

- [`CONTRIBUTING.md`](../get-set-up.md) — the quickstart version of this
  page: what to run before a commit, not the full CI picture.
- [Repository map](../find-your-way/repo-map.md) — the package graph Rules 1–7 enforce.
- [Releasing](releasing.md) — the gates specific to cutting a version.
