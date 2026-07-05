"""FastAPI application: /api/health (P0.7) + the §11 /v1 surface (P1.8).

Boot: plugin discovery fails fast (a refused plugin must stop the boot,
§17.8); the default-workspace bootstrap and the Temporal connection are
best-effort in dev so the API can start before `make infra` — P2.2 auth
makes a reachable DB mandatory. Tests inject `V1Deps` directly and skip
the lifespan wiring entirely.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from tamtree_sdk import PluginRegistry

from tamtree_server.db import create_engine, ensure_default_workspace
from tamtree_server.settings import Settings
from tamtree_server.v1 import ApiError, V1Deps
from tamtree_server.v1 import router as v1_router

logger = logging.getLogger("tamtree.server")

_STATUS_CODES = {
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    422: "validation_error",
    429: "rate_limited",
}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    registry = PluginRegistry()
    registry.discover()
    app.state.registry = registry
    app.state.settings = settings

    engine = create_engine(settings.database_url)
    try:
        workspace_id = await ensure_default_workspace(engine)
    except Exception as exc:  # DB may not be up yet in dev
        logger.warning("default-workspace bootstrap skipped (database unavailable): %s", exc)
        workspace_id = None
    app.state.default_workspace_id = workspace_id

    if getattr(app.state, "v1", None) is None and workspace_id is not None:
        from redis.asyncio import Redis
        from tamtree_engine.temporal import connect

        from tamtree_server.events import RedisRunEventStream

        try:
            temporal = await connect(settings.temporal_address, settings.temporal_namespace_runs)
        except Exception as exc:  # Temporal may not be up yet in dev
            logger.warning("temporal unavailable at boot; /v1 runs will fail: %s", exc)
            temporal = None
        app.state.v1 = V1Deps(
            db=engine,
            registry=registry,
            workspace_id=str(workspace_id),
            temporal=temporal,
            events=RedisRunEventStream(Redis.from_url(settings.redis_url)),
        )
    yield
    await engine.dispose()


def create_app(deps: V1Deps | None = None) -> FastAPI:
    app = FastAPI(title="Tamtree", lifespan=lifespan)
    app.state.v1 = deps

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(v1_router)

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        return exc.response()

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return ApiError(422, "validation_error", "invalid request", detail=exc.errors()).response()

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODES.get(exc.status_code, "internal")
        return ApiError(exc.status_code, code, str(exc.detail)).response()

    return app


app = create_app()
