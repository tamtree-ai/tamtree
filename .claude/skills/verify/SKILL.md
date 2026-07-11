---
name: verify
description: Drive the running Tamtree app to verify a change end-to-end (dev stack + Playwright).
---

# Verifying changes against the running app

## Stand up the stack

```bash
make infra                      # Postgres+pgvector, Redis, Temporal(+UI), MailPit (docker compose, --wait)
uv run tamtree db upgrade
uv run tamtree seed --dev       # idempotent; prints dev login + a /v1 key on first run
uv run tamtree api > /tmp/tamtree-api.log 2>&1 &        # :8000
pnpm --filter @tamtree/frontend dev > /tmp/tamtree-fe.log 2>&1 &   # :5173, proxies /api
# engine changes also need: uv run tamtree worker
```

Probe: `curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/v1/openapi.json` → 200,
same for `http://localhost:5173/login`. Dev login: `dev@tamtree.local` / `tamtree dev sandbox`.

## Drive it

Playwright lives in `e2e/` (uses installed Chrome, no browser download; specs expect the
running stack). Write a spec there and run it directly:

```bash
cd e2e && npx playwright test <spec>.ts     # SHOT_DIR=... for screenshots
```

Committed specs (`journey.spec.ts`, `p93-admin.spec.ts`, `p94-templates.spec.ts`) are re-runnable examples —
unique per-run emails/names (`Date.now()` stamp) keep them idempotent against the
persistent dev DB.

## Gotchas

- `make dev` traps EXIT and runs both servers in the foreground — background the two
  commands separately instead (as above) when driving from a script.
- The dev DB persists across runs; expect leftover rows from earlier verifications.
- Tear down: kill ports 8000/5173, `make infra-down` (or leave infra up for the next run).
