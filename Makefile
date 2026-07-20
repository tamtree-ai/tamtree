# Product loop (WS8 "Local development shapes", D15):
#   make bootstrap   one-time setup: deps + infra + migrations
#   make dev         api --reload + Vite dev server (workers join at P1.3)
#   make gates       every gate CI runs

COMPOSE := docker compose -f deploy/docker/docker-compose.dev.yml

.PHONY: bootstrap infra infra-down dev worker gates test lint kernel-smoke security-smoke journey clean

bootstrap: ## deps + infra + migrations + dev fixtures
	uv sync --all-extras
	pnpm install
	$(MAKE) infra
	uv run tamtree db upgrade
	uv run tamtree seed --dev

infra: ## start Postgres+pgvector, Redis, Temporal (+UI), MailPit
	$(COMPOSE) up -d --wait postgres redis temporal temporal-ui mailpit
	$(COMPOSE) up temporal-namespaces

infra-down:
	$(COMPOSE) down

dev: ## run the API (hot reload) and the Vite dev server (proxies /api)
	@for port in 8000 5173; do \
		pids="$$(lsof -ti tcp:$$port 2>/dev/null || true)"; \
		if [ -n "$$pids" ]; then \
			echo "Killing existing process(es) on port $$port: $$pids"; \
			kill -9 $$pids; \
		fi; \
	done; \
	trap 'kill 0' EXIT; \
	uv run tamtree api --reload & \
	pnpm --filter @tamtree/frontend dev & \
	wait

worker: ## restart the Temporal worker (kills any stale worker first — no hot reload)
	@pids="$$(pgrep -f '[t]amtree worker' || true)"; \
	if [ -n "$$pids" ]; then \
		echo "Killing existing worker(s): $$pids"; \
		kill $$pids 2>/dev/null || true; \
		sleep 1; \
	fi
	uv run tamtree worker

gates: lint test

kernel-smoke: ## §20.1 release gate: boot API + worker with zero plugins
	UV_PROJECT_ENVIRONMENT=.venv-kernel uv sync --package tamtree-server
	UV_PROJECT_ENVIRONMENT=.venv-kernel uv run --no-sync python scripts/kernel_smoke.py

security-smoke: ## T2.5 release gate: fire the Code-node hostile payloads at a running instance
	uv run python scripts/security_smoke.py --base-url $${TAMTREE_BASE_URL:-http://localhost:8000}

journey: ## P2.8 build → run → inspect (needs infra + `make dev` + `uv run tamtree worker`)
	pnpm --filter @tamtree/e2e journey

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run lint-imports
	pnpm lint
	pnpm typecheck

test:
	uv run pytest
	pnpm test

clean:
	$(COMPOSE) down -v
