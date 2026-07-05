# Tamtree

**Tamtree** is an agent-first workflow orchestrator: durable pipelines
(Temporal), AI crews with human-in-the-loop, a trust layer (guardrails +
eval gates), and embeddable widgets — open-core, self-hostable, multi-tenant
from day one.

> Working name — pre-release gate D11: name availability checks are recorded
> below (P0.2) and must pass legal review before any public release.

## Repository layout

See [docs/architecture.md](docs/architecture.md) §12. In short:

- `packages/` — Apache-2.0 monorepo (`uv` + `pnpm` workspaces). The **kernel**
  is `packages/engine` + `packages/sdk`; everything else is an extension
  loaded through the plugin registry (§17.8).
- `ee/` — commercial license (see `ee/LICENSE`), control-plane extensions.
- `deploy/` — Docker Compose and Helm.
- `docs/architecture.md` — the authoritative spec (behavior).
- `ROADMAP.md` — the authoritative task tracker (sequencing + progress).

## Status

Pre-v0.1 scaffold. Progress is tracked task-by-task in
[ROADMAP.md](ROADMAP.md); `main` is always green.

## Name availability ("Tamtree", D11 pre-release gate)

_To be recorded at P0.2._

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) (lands at P0.7) for the local
development loop. Gates for every commit:

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
pnpm lint && pnpm typecheck && pnpm test && pnpm build   # when JS is touched
```

## License

- `packages/`, `deploy/`, `docs/`, `examples/`, `e2e/`: [Apache-2.0](LICENSE)
- `ee/`: commercial — see [ee/LICENSE](ee/LICENSE)
