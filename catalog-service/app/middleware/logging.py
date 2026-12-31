import logging
import re
import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.context import request_id_var

logger = logging.getLogger("app.access")

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        # Untrusted client header: restrict charset/length to prevent log injection.
        req_id = request.headers.get("X-Request-ID")
        if not req_id or not _REQUEST_ID_RE.fullmatch(req_id):
            req_id = str(uuid.uuid4())

        token = request_id_var.set(req_id)
        client_ip = request.client.host if request.client else None
        # Untrusted path: strip line breaks so it cannot forge log lines.
        path = request.url.path.replace("\r", "\\r").replace("\n", "\\n")

        start_time = time.perf_counter()
        try:
            response = await call_next(request)
            process_time_ms = round((time.perf_counter() - start_time) * 1000, 2)

            if response.status_code >= 500:
                level = logging.ERROR
            elif response.status_code >= 400:
                level = logging.WARNING
            else:
                level = logging.INFO

            # Keep successful health probes and Prometheus scrapes out of access logs.
            if (
                not (path.startswith("/health/") or path == "/metrics")
                or response.status_code >= 400
            ):
                logger.log(
                    level,
                    "HTTP request processed",
                    extra={
                        "method": request.method,
                        "path": path,
                        "status_code": response.status_code,
                        "duration_ms": process_time_ms,
                        "client_ip": client_ip,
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
                    "path": path,
                    "status_code": 500,
                    "duration_ms": process_time_ms,
                    "client_ip": client_ip,
                },
            )

            response = JSONResponse(
                status_code=500,
                content={"detail": "Internal Server Error"},
            )
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_var.reset(token)
