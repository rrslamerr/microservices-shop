import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.router import api_router
from app.api.routers import health
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import setup_logging
from app.db.database import engine
from app.middleware.logging import LoggingMiddleware

settings = get_settings()

logger = logging.getLogger(__name__)

instrumentator = Instrumentator(excluded_handlers=[r"^/health.*", "/metrics"])


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    setup_logging(
        log_level=settings.log_level,
        json_logs=settings.json_logs,
        debug=settings.debug,
        service="order-api",
    )
    logger.info("Starting application...")
    app.state.catalog_http_client = httpx.AsyncClient(timeout=5.0)
    try:
        yield
    finally:
        logger.info("Shutting down application...")
        await app.state.catalog_http_client.aclose()
        await engine.dispose()


app = FastAPI(
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
)

app.add_middleware(LoggingMiddleware)
instrumentator.instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


@app.exception_handler(AppError)
async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    if exc.status_code >= 500:
        logger.error("Application error: %s", exc.detail)
        # 502/503 details describe a dependency failure and are safe to expose;
        # other 5xx details stay in logs only.
        detail = (
            exc.detail if exc.status_code in (502, 503) else "Internal Server Error"
        )
        return JSONResponse(status_code=exc.status_code, content={"detail": detail})
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.include_router(api_router, prefix=settings.api_prefix)
app.include_router(health.router)
