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
  is `packages/engine` + `packages/kernel`; everything else is an extension
  loaded through the plugin registry (§17.8).
- The enterprise edition is a separate, proprietary package, not part of this
  repository. It is loaded at boot through the `tamtree.application` entry point.
- `deploy/` — Docker Compose and Helm; `deploy/observability/` connects a trace
  backend.
- `docs/architecture.md` — the authoritative spec (behavior).
- `https://docs.tamtree.io/user-guide/runs/watching-runs/` — seeing what a run did: timeline, agent trace,
  prompts, and exporting traces to an external platform.
- `ROADMAP.md` — the authoritative task tracker (sequencing + progress).

## Status

Pre-v0.1 scaffold. Progress is tracked task-by-task in
[ROADMAP.md](ROADMAP.md); `main` is always green.

## Name availability ("Tamtree", D11 pre-release gate)

Checked 2026-07-05 (P0.2). **Verdict: usable as the working name; NOT cleared
for public release** — legal review required before the D11 gate passes.

| Check | Result | Detail |
|---|---|---|
| PyPI `tamtree` | ✅ available | 404 on `pypi.org/pypi/tamtree/json` |
| PyPI `tamtree-sdk` / `tamtree-plugin-sdk` | ✅ available | both 404 |
| npm `tamtree` | ✅ available | 404 on the npm registry |
| GitHub `tamtree` | ❌ taken | personal user account (since 2018, 2 public repos, active Dec 2025). Repo lives at `checkolo/tamtree`; the org name would need negotiation or a variant |
| Domain `tamtree.com` | ❌ registered | since 2011-06-27, GoDaddy, expires 2027-06-27 |
| Domain `tamtree.dev` | ✅ available | RDAP 404 |
| Domain `tamtree.io` | ✅ available | RDAP 404 |
| Domain `tamtree.ai` | ✅ available | RDAP 404 |
| Trademark (informal search) | ⚠️ **conflict risk** | No registered mark found in a quick search, but **"Tamtree Pvt Limited" (tamtreellc.com)** and **"TAMTREE INDIA PRIVATE LIMITED"** (Chennai, inc. 2023, active) operate as an IT/AI-services company — same industry as this product. A formal USPTO/EUIPO/India clearance search is required before release |

Action before any public release: formal trademark clearance (the existing
Tamtree IT/AI company is a real conflict risk), register `tamtree.dev`
(or pick a variant name), decide on the GitHub org.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) (lands at P0.7) for the local
development loop. Gates for every commit:

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
pnpm lint && pnpm typecheck && pnpm test && pnpm build   # when JS is touched
```

## License

- `packages/`, `deploy/`, `docs/`, `examples/`, `e2e/`: [Apache-2.0](LICENSE)
- The enterprise edition: proprietary, distributed separately
