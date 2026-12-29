import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.api.routers import health
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import setup_logging
from app.db.database import engine
from app.middleware.logging import LoggingMiddleware

settings = get_settings()

setup_logging(
    log_level=settings.log_level,
    json_logs=settings.json_logs,
    debug=settings.debug,
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    logger.info("Starting application...")
    yield
    await engine.dispose()
    logger.info("Shutting down application...")


app = FastAPI(lifespan=lifespan)

app.add_middleware(LoggingMiddleware)


@app.exception_handler(AppError)
def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.include_router(api_router, prefix=settings.api_prefix)
app.include_router(health.router)
