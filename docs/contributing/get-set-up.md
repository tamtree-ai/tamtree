# Get set up

Build and run Tamtree from source, run the checks before you commit, and find where each part of the code lives.

!!! info "Before you start"
    For people changing Tamtree itself. You need Docker, [uv](https://docs.astral.sh/uv/), Node.js with pnpm, and a clone of the repository. About 15 minutes, most of it the first `make bootstrap`.

## Run it locally

```sh
make bootstrap   # uv sync + pnpm install + infra up + db upgrade + roles + seed --dev
make dev         # API (hot reload) on :8000 + Vite dev server on :5173
make worker      # both Temporal workers (no hot reload — restart after engine edits)
```

`make bootstrap` installs the Python and JavaScript dependencies, starts Postgres, Redis and Temporal in Docker, runs the migrations, creates the database logins Tamtree runs as, and adds development data: a sign-in it prints at the end, and the example workflow gallery. You can run it again safely, and it refuses to run when `TAMTREE_ENV=prod`.

Run `make dev` and `make worker` in two terminals; `make worker` starts the worker for runs and the system worker. The workers do not reload on their own, so restart `make worker` after you change engine code. `make help` lists every target.

## Run the checks before every commit

```sh
make gates          # lint + test
make kernel-smoke   # zero-plugin boot (release-blocking)
```

- `make lint` runs ruff (`ruff check` and `ruff format --check`), mypy, import-linter, the migration history check, and pnpm's lint and type check.
- `make test` runs pytest and the JavaScript test suites.
- `make kernel-smoke` starts the API and a worker with no plugins installed. It blocks a release.

Import-linter enforces the package boundaries described in [Repository map](find-your-way/repo-map.md). If a feature seems to need an edit to the kernel (`packages/kernel`, the contracts every other package builds on) to get past it, rethink the design first; [Where a change goes](find-your-way/where-a-change-goes.md) shows the usual routes.

Two more targets need a running instance:

- `make security-smoke` sends hostile payloads to the Code step, which runs user-written code. It also blocks a release, but CI does not run it, so run it yourself when you touch code execution.
- `make journey` walks through building, running and inspecting a workflow. It is a useful check that CI does not require.

[Gates and boundaries](ship-it/gates.md) lists every CI job, all nine import-linter rules and the coverage floor for each package.

## Regenerate what you change

Several files are generated from the code and committed. Regenerate them **in the same change** that alters what they describe, or CI's check fails. [Where a change goes](find-your-way/where-a-change-goes.md#core-surfaces) says which change needs which; for example, a new setting in `settings.py` needs `make docs-reference`.

| Generated | Regenerate | Check |
|---|---|---|
| Typed client SDKs (`clients/`) | `make clients` | `make clients-check` |
| Resource JSON Schemas (`schemas/`) | `make schemas` | `make schemas-check` |
| Reference pages (`docs/reference/`) | `make docs-reference` | `make docs-check` |
| Declared plugin requirements | `tamtree plugin export-requirements --out …` | `make plugins-requirements-check` |

Each check target regenerates the files and then runs `git diff --exit-code` on them, so it fails when the committed files are out of date. Run locally, it first overwrites any uncommitted hand edit to a generated file, so the edit is lost without being reported.

The docs have their own gate. `make docs-build` runs `mkdocs build --strict`, so a broken internal link fails the build, and `make docs-lint` checks pages against [Writing docs](ship-it/writing-docs.md). `make docs` serves the site at `http://127.0.0.1:8001`.

## Where things live

- `packages/`: 14 packages, each with its own `README.md`. [Repository map](find-your-way/repo-map.md) shows how they fit together.
- `plugins/`: optional first-party integrations, such as the Qdrant and OpenSearch vector stores.
- `docs/`: this site. Anything not meant for readers belongs in `planning/`.
- `examples/`: example workflows, template packages, and the `support-triage-suite` that CI runs end to end.
- `e2e/`: Playwright tests, including the ones that take the screenshots for these docs.

## Next

- [How Tamtree works](find-your-way/how-tamtree-works.md): the moving parts and how a run travels through them.
- [Where a change goes](find-your-way/where-a-change-goes.md): which extension family or core file your feature belongs in.
- [Adding a node type](deep-dives/adding-a-node.md): one change followed through every layer; a good first contribution.
- [Writing nodes and tools](../developer-guide/add-capabilities/nodes-and-tools.md): writing a node as a plugin.
- [`CONTRIBUTING.md`](https://github.com/tamtree/tamtree/blob/main/CONTRIBUTING.md) at the repository root: the full contributor guide, including the licence policy.
- [Releasing](ship-it/releasing.md).
