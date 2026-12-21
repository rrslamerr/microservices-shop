from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.api.routers import health
from app.core.config import get_settings
from app.core.exceptions import AppError

app = FastAPI()

settings = get_settings()


@app.exception_handler(AppError)
def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.include_router(api_router, prefix=settings.api_prefix)
app.include_router(health.router)
