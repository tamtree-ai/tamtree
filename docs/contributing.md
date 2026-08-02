# Contributing

Tamtree is developed from source with a fast local product loop.

```sh
make bootstrap   # uv sync + pnpm install + infra up + db upgrade + roles + seed --dev
make dev         # API (hot reload) on :8000 + Vite dev server on :5173
make worker      # both Temporal workers (no hot reload — restart after engine edits)
```

`make bootstrap` prints the seeded dev credentials and populates the
example-flow gallery; it is idempotent and refuses to run under
`TAMTREE_ENV=prod`. `make help` lists every target.

## The gates

Run these before every commit:

```sh
make gates          # lint + test
make kernel-smoke   # zero-plugin boot (release-blocking)
```

`make lint` is ruff + `ruff format --check` + mypy + **import-linter** + pnpm
lint/typecheck; `make test` is pytest plus the JS suites. Import-linter is not
decoration — the package boundaries it enforces are the microkernel rule, and a
feature that needs a kernel edit is a design problem, not a lint problem.

## Contracts that drift silently

Three artifacts are generated and committed. Regenerate them **in the same
change** that moves the contract, or CI's determinism gate goes red:

| Artifact | Regenerate | Check |
|---|---|---|
| Typed client SDKs (`clients/`) | `make clients` | `make clients-check` |
| Resource JSON Schemas (`schemas/`) | `make schemas` | `make schemas-check` |
| Declared plugin requirements | `tamtree plugin export-requirements --out …` | `make plugins-requirements-check` |

Docs have their own release gate: `make docs-build` runs `mkdocs build --strict`,
so a broken internal link fails the build. `make docs` serves the site locally on
:8001.

## Other release gates

- `make security-smoke` — fires the hostile Code-node payloads at a running
  instance.
- `make journey` — the build → run → inspect walkthrough, end to end.

## Where things live

- `packages/` — 13 Python and TypeScript packages: `engine` and `ai` are the
  kernel; `nodes`, `guardrails`, `evals` are the built-in extension set; `sdk`
  and `plugin-sdk` are the contracts; `server`, `frontend`, `widget`, `runner`,
  `authoring`, `testkit` are the rest.
- `docs/` — this site. Anything unpublished belongs in `planning/`, not here.
- `examples/` — the flow corpus, template packages, and the worked
  `support-triage-suite` that CI runs end to end.
- `e2e/` — Playwright specs, including the screenshot specs.

The full contributor guide — the product loop in detail, authoring a plugin, and
the mechanically-enforced rules (coverage gates, import boundaries, license
policy) — is in
**[CONTRIBUTING.md](https://github.com/tamtree/tamtree/blob/main/CONTRIBUTING.md)**
at the repo root; releases are in
**[RELEASING.md](https://github.com/tamtree/tamtree/blob/main/RELEASING.md)**.
See also [Authoring nodes & tools](extend/authoring-nodes.md), [Packaging](package/index.md),
and [Architecture](architecture.md).
