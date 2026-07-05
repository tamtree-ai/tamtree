# CLAUDE.md

Guidance for Claude Code sessions in this repository.

## What this repo is

The **Tamtree product codebase** (bootstrapped at P0.1 per decision D8).
- `docs/architecture.md` — authoritative spec (wins on **behavior**).
- `ROADMAP.md` — task tracker with per-task Build/Accept lines (wins on
  **sequencing**); tick each task's checkbox **in the same commit** as the
  work; update Session notes at every stopping point.
- Executor protocol: §19 of the architecture doc.

## Gates (run before every commit; `main` is always green)

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
uv run lint-imports                                      # §20.2 rules
pnpm lint && pnpm typecheck && pnpm test && pnpm build   # when JS is touched
```

## Commit conventions

- Message format: `type(scope): Px.y summary` (see ROADMAP executor protocol).
- **Do not add `Co-Authored-By`, `Generated with`, or any other AI-attribution
  trailers to commit messages or PR bodies.**

## Local development

`make bootstrap` then `make dev` (see CONTRIBUTING.md). Infra runs in
`deploy/docker/docker-compose.dev.yml`; the product runs from source.
