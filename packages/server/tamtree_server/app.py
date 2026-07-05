"""FastAPI application (P0.7 stub: /api/health + boot wiring).

Boot: plugin discovery fails fast (a refused plugin must stop the boot,
§17.8); the default-workspace bootstrap is best-effort in dev so the API can
start before `make infra` — P2.2 auth makes a reachable DB mandatory.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from tamtree_sdk import PluginRegistry

from tamtree_server.db import create_engine, ensure_default_workspace
from tamtree_server.settings import Settings

logger = logging.getLogger("tamtree.server")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    registry = PluginRegistry()
    registry.discover()
    app.state.registry = registry
    app.state.settings = settings

    engine = create_engine(settings.database_url)
    try:
        app.state.default_workspace_id = await ensure_default_workspace(engine)
    except Exception as exc:  # DB may not be up yet in dev
        logger.warning("default-workspace bootstrap skipped (database unavailable): %s", exc)
        app.state.default_workspace_id = None
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="Tamtree", lifespan=lifespan)

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
