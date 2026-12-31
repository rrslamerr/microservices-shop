import logging
import time
from logging.config import dictConfig

from pythonjsonlogger.json import JsonFormatter

from app.core.context import request_id_var

_ISO_UTC_FORMAT = "%Y-%m-%dT%H:%M:%S"


class RequestIdFilter(logging.Filter):
    def __init__(self, service: str = "unknown") -> None:
        super().__init__()
        self._service = service

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        record.service = self._service
        return True


def _format_utc_timestamp(record: logging.LogRecord) -> str:
    # Standard Formatter uses local time; datefmt has no milliseconds.
    base = time.strftime(_ISO_UTC_FORMAT, time.gmtime(record.created))
    return f"{base}.{int(record.msecs):03d}Z"


class ConsoleFormatter(logging.Formatter):
    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        return _format_utc_timestamp(record)


class JsonLogFormatter(JsonFormatter):
    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        return _format_utc_timestamp(record)


def setup_logging(
    log_level: str = "INFO",
    json_logs: bool = True,
    debug: bool = False,
    service: str = "unknown",
) -> None:
    formatter_name = "json" if json_logs else "console"

    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "filters": {
                "request_id": {"()": RequestIdFilter, "service": service},
            },
            "formatters": {
                "json": {
                    "()": JsonLogFormatter,
                    "format": (
                        "%(asctime)s %(levelname)s %(name)s %(service)s "
                        "%(request_id)s %(message)s"
                    ),
                    "rename_fields": {
                        "asctime": "timestamp",
                        "levelname": "level",
                        "name": "logger",
                    },
                },
                "console": {
                    "()": ConsoleFormatter,
                    "format": (
                        "%(asctime)s | %(levelname)-8s | %(service)s | "
                        "[%(request_id)s] %(name)s: %(message)s"
                    ),
                },
            },
            "handlers": {
                "default": {
                    "class": "logging.StreamHandler",
                    "stream": "ext://sys.stdout",
                    "formatter": formatter_name,
                    "filters": ["request_id"],
                }
            },
            "loggers": {
                "": {
                    "handlers": ["default"],
                    "level": log_level,
                },
                "uvicorn": {
                    "handlers": ["default"],
                    "level": "INFO",
                    "propagate": False,
                },
                "uvicorn.error": {
                    "handlers": ["default"],
                    "level": "INFO",
                    "propagate": False,
                },
                "uvicorn.access": {
                    "handlers": [],
                    "level": "WARNING",
                    "propagate": False,
                },
                "sqlalchemy.engine": {
                    "handlers": ["default"],
                    "level": "DEBUG" if debug else "WARNING",
                    "propagate": False,
                },
            },
        }
    )
