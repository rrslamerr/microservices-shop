import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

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
        service="catalog-api",
    )
    logger.info("Starting application...")
    try:
        yield
    finally:
        logger.info("Shutting down application...")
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
        # Internal details stay in logs; clients get a generic message.
        return JSONResponse(
            status_code=exc.status_code, content={"detail": "Internal Server Error"}
        )
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.include_router(api_router, prefix=settings.api_prefix)
app.include_router(health.router)
