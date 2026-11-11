# Gates for the enterprise edition. Run from the repository root as
# `make ee-check`, or here as `make check`.
#
# Until this folder moves to its own repository it is a member of the core's uv
# and pnpm workspaces, so the gates install the whole workspace into their own
# environment and leave the default one without this package.
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
UVRUN := cd $(ROOT) && UV_PROJECT_ENVIRONMENT=.venv-ee uv run --no-sync

.PHONY: check
check: ## headers, import surface, types, tests, editor lint and typecheck
	cd $(ROOT) && python3 scripts/check_ee_headers.py
	cd $(ROOT) && UV_PROJECT_ENVIRONMENT=.venv-ee uv sync --all-packages --quiet
	$(UVRUN) ruff check ee
	$(UVRUN) ruff format --check ee
	$(UVRUN) lint-imports --config ee/server/.importlinter
	$(UVRUN) mypy ee/server/tamtree_ee
	$(UVRUN) pytest -q ee/server/tests
	cd $(ROOT) && pnpm --filter @tamtree/ee-editor lint
	cd $(ROOT) && pnpm --filter @tamtree/ee-editor typecheck
