import logging
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.context import request_id_var

logger = logging.getLogger("app.access")


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        req_id = request.headers.get("X-Request-ID")
        if not req_id:
            req_id = str(uuid.uuid4())

        token = request_id_var.set(req_id)

        start_time = time.perf_counter()
        try:
            response = await call_next(request)
            process_time_ms = round((time.perf_counter() - start_time) * 1000, 2)

            # Keep successful health probes out of access logs to reduce noise.
            if (
                not request.url.path.startswith("/health/")
                or response.status_code >= 400
            ):
                logger.info(
                    "HTTP request processed",
                    extra={
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": response.status_code,
                        "duration_ms": process_time_ms,
                        "client_ip": request.client.host if request.client else None,
                    },
                )
            response.headers["X-Request-ID"] = req_id
            return response

        except Exception:
            process_time_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.exception(
                "Unhandled exception during HTTP request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": process_time_ms,
                },
            )
            raise
        finally:
            request_id_var.reset(token)
