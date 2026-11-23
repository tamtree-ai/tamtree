# Tamtree

**Tamtree** is an agent-first workflow orchestrator: durable pipelines
(Temporal), AI crews with human-in-the-loop, a trust layer (guardrails +
eval gates), and embeddable widgets — open source, self-hostable, multi-tenant
from day one.

## Repository layout

See [docs/architecture.md](docs/architecture.md) §12. In short:

- `packages/` — Apache-2.0 monorepo (`uv` + `pnpm` workspaces). The **kernel**
  is `packages/engine` + `packages/kernel`; everything else is an extension
  loaded through the plugin registry (§17.8).
- The core is complete on its own. It also exposes hooks (architecture §17.7) that an
  optional application extension, installed as a separate package, can fill
  through the `tamtree.application` entry point.
- `deploy/` — Docker Compose and Helm; `deploy/observability/` connects a trace
  backend.
- `docs/architecture.md` — the authoritative spec (behavior).
- `https://docs.tamtree.io/user-guide/runs/watching-runs/` — seeing what a run did: timeline, agent trace,
  prompts, and exporting traces to an external platform.
- `ROADMAP.md` — the authoritative task tracker (sequencing + progress).

## Status

Pre-v0.1 scaffold. Progress is tracked task-by-task in
[ROADMAP.md](ROADMAP.md); `main` is always green.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) (lands at P0.7) for the local
development loop. Gates for every commit:

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
pnpm lint && pnpm typecheck && pnpm test && pnpm build   # when JS is touched
```

## License

- `packages/`, `deploy/`, `docs/`, `examples/`, `e2e/`: [Apache-2.0](LICENSE)
