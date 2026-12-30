import json
import logging
from collections.abc import Iterator

import pytest

from app.core.context import request_id_var
from app.core.logging import setup_logging

_LOGGERS = ("", "uvicorn", "uvicorn.error", "uvicorn.access", "sqlalchemy.engine")


@pytest.fixture(autouse=True)
def preserve_logging() -> Iterator[None]:
    saved = {
        name: (
            logging.getLogger(name).level,
            logging.getLogger(name).handlers[:],
            logging.getLogger(name).propagate,
        )
        for name in _LOGGERS
    }
    yield
    for name, (level, handlers, propagate) in saved.items():
        logger = logging.getLogger(name)
        logger.setLevel(level)
        logger.handlers[:] = handlers
        logger.propagate = propagate


def _emit(capsys: pytest.CaptureFixture[str], *, json_logs: bool) -> str:
    setup_logging(json_logs=json_logs)
    token = request_id_var.set("req-1")
    try:
        logging.getLogger("test").warning("hello")
    finally:
        request_id_var.reset(token)
    return capsys.readouterr().out


def test_json_logs_have_iso_utc_timestamp_and_request_id(
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = _emit(capsys, json_logs=True)
    payload = json.loads(out.strip().splitlines()[-1])

    assert payload["request_id"] == "req-1"
    assert payload["timestamp"].endswith("Z")
    assert "T" in payload["timestamp"]


def test_console_logs_have_utc_timestamp(
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = _emit(capsys, json_logs=False)
    line = out.strip().splitlines()[-1]

    assert "Z |" in line
    assert "[req-1]" in line


def test_sqlalchemy_engine_level_follows_debug() -> None:
    setup_logging(debug=True)
    assert logging.getLogger("sqlalchemy.engine").level == logging.DEBUG
    setup_logging(debug=False)
    assert logging.getLogger("sqlalchemy.engine").level == logging.WARNING
