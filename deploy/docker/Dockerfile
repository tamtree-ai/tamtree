# syntax=docker/dockerfile:1
# P10.1 production image (§18.2 role-via-command): one image for every role —
# `docker run tamtree:… api|webhook|worker|db upgrade|seed`. The studio SPA is
# built in and served by the api role (§4: api service = server + frontend
# static, via TAMTREE_STATIC_DIR). Migrations are NOT run at boot; operators
# run `tamtree db upgrade` as a job/init container (P10.2/P10.3).
#
# Build from the repo root:
#   DOCKER_BUILDKIT=1 docker build -f deploy/docker/Dockerfile -t tamtree:dev .

# ---- Stage 1: studio SPA + embeddable widget (Vite) ------------------------
FROM node:22-alpine AS frontend
WORKDIR /src
RUN corepack enable
# Manifests first so the pnpm store layer caches across source-only changes.
# --frozen-lockfile validates every workspace importer, so widget/e2e
# manifests must be present even though only the frontend + widget are built.
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY packages/frontend/package.json packages/frontend/
COPY packages/widget/package.json packages/widget/
COPY e2e/package.json e2e/
RUN --mount=type=cache,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile --filter @tamtree/frontend --filter @tamtree/widget
COPY packages/frontend packages/frontend
COPY packages/widget packages/widget
RUN pnpm --filter @tamtree/frontend build
# The WS6 embed bundle (P8.5): served at GET /widget.js by the api role.
RUN pnpm --filter @tamtree/widget build

# ---- Stage 2: Python venv (uv workspace, all 9 members) --------------------
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS python-builder
WORKDIR /app
# --no-editable: workspace members are built into site-packages so the venv
# is self-contained (the runtime stage copies only /app/.venv).
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
# Manifests first (same layer-caching idea as the frontend stage): resolve and
# install third-party deps before the Tamtree sources invalidate the layer.
COPY pyproject.toml uv.lock ./
COPY packages/engine/pyproject.toml packages/engine/
COPY packages/sdk/pyproject.toml packages/sdk/
COPY packages/server/pyproject.toml packages/server/
COPY packages/ai/pyproject.toml packages/ai/
COPY packages/guardrails/pyproject.toml packages/guardrails/
COPY packages/evals/pyproject.toml packages/evals/
COPY packages/nodes/pyproject.toml packages/nodes/
COPY packages/runner/pyproject.toml packages/runner/
COPY packages/plugin-sdk/pyproject.toml packages/plugin-sdk/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable --no-install-workspace
COPY packages/engine packages/engine
COPY packages/sdk packages/sdk
COPY packages/server packages/server
COPY packages/ai packages/ai
COPY packages/guardrails packages/guardrails
COPY packages/evals packages/evals
COPY packages/nodes packages/nodes
COPY packages/runner packages/runner
COPY packages/plugin-sdk packages/plugin-sdk
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

# ---- Stage 3: runtime -------------------------------------------------------
FROM python:3.12-slim-bookworm AS runtime
RUN useradd --system --user-group --home-dir /app --shell /usr/sbin/nologin tamtree \
    && mkdir -p /app \
    && chown tamtree:tamtree /app
WORKDIR /app
COPY --from=python-builder --chown=tamtree:tamtree /app/.venv /app/.venv
COPY --from=frontend --chown=tamtree:tamtree /src/packages/frontend/dist /app/static
# The WS6 widget bundle (P8.5): served at GET /widget.js for customer embeds.
COPY --from=frontend --chown=tamtree:tamtree \
    /src/packages/widget/dist/tamtree-widget.iife.js /app/widget/tamtree-widget.iife.js
# The WS9 gallery + `seed --dev` corpus (P10.6): a --no-editable install can't
# resolve examples/ relative to the package, so ship it and point at it.
COPY --chown=tamtree:tamtree examples /app/examples
ENV PATH="/app/.venv/bin:$PATH" \
    TAMTREE_STATIC_DIR=/app/static \
    TAMTREE_WIDGET_BUNDLE=/app/widget/tamtree-widget.iife.js \
    TAMTREE_EXAMPLES_DIR=/app/examples
USER tamtree
EXPOSE 8000
# Meaningful for the api role only (the worker serves no HTTP); compose/Helm
# override or drop it for other roles (P10.2/P10.3). Python one-liner instead
# of curl so the slim image gains no extra packages.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 CMD \
    ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"]
ENTRYPOINT ["tamtree"]
CMD ["api", "--host", "0.0.0.0", "--port", "8000"]
