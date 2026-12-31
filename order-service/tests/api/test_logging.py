import logging
from collections.abc import Iterator
from uuid import UUID

import pytest
from httpx import AsyncClient

from app.core.exceptions import AppError
from app.main import app


@pytest.fixture
def failing_route() -> Iterator[str]:
    # Route added to the shared app: remove it after the test to isolate others.
    path = "/__test_boom"

    @app.get(path)
    async def boom() -> None:
        raise RuntimeError("boom")

    yield path
    app.router.routes[:] = [
        r for r in app.router.routes if getattr(r, "path", None) != path
    ]


class _UnavailableError(AppError):
    status_code = 503


@pytest.fixture
def unavailable_route() -> Iterator[str]:
    # Route added to the shared app: remove it after the test to isolate others.
    path = "/__test_unavailable"

    @app.get(path)
    async def unavailable() -> None:
        raise _UnavailableError("db down")

    yield path
    app.router.routes[:] = [
        r for r in app.router.routes if getattr(r, "path", None) != path
    ]


@pytest.mark.asyncio
async def test_valid_request_id_is_echoed(client: AsyncClient) -> None:
    response = await client.get("/health/live", headers={"X-Request-ID": "req-123.abc"})

    assert response.headers["X-Request-ID"] == "req-123.abc"


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_id", ["has space", "bad\x00nul", "a" * 65])
async def test_invalid_request_id_is_replaced(client: AsyncClient, bad_id: str) -> None:
    response = await client.get("/health/live", headers={"X-Request-ID": bad_id})

    returned_id = response.headers["X-Request-ID"]
    assert returned_id != bad_id
    UUID(returned_id)


@pytest.mark.asyncio
async def test_not_found_logged_as_warning(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="app.access"):
        response = await client.get(
            "/api/v1/orders/00000000-0000-0000-0000-000000000000"
        )

    assert response.status_code == 404
    record = next(r for r in caplog.records if r.name == "app.access")
    assert record.levelno == logging.WARNING
    assert record.status_code == 404  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_path_with_newlines_does_not_forge_log_lines(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="app.access"):
        await client.get("/nope%0Ainjected")

    record = next(r for r in caplog.records if r.name == "app.access")
    logged_path = record.path  # type: ignore[attr-defined]
    assert "\n" not in logged_path
    assert "\r" not in logged_path


@pytest.mark.asyncio
async def test_app_error_503_logged_and_detail_exposed(
    client: AsyncClient,
    unavailable_route: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.main"):
        response = await client.get(unavailable_route)

    assert response.status_code == 503
    assert response.json() == {"detail": "db down"}
    assert any("db down" in r.getMessage() for r in caplog.records)


class _InternalError(AppError):
    status_code = 500


@pytest.fixture
def internal_error_route() -> Iterator[str]:
    path = "/__test_internal"

    @app.get(path)
    async def internal() -> None:
        raise _InternalError("secret detail")

    yield path
    app.router.routes[:] = [
        r for r in app.router.routes if getattr(r, "path", None) != path
    ]


@pytest.mark.asyncio
async def test_app_error_500_logged_but_detail_hidden(
    client: AsyncClient,
    internal_error_route: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.main"):
        response = await client.get(internal_error_route)

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error"}
    assert any("secret detail" in r.getMessage() for r in caplog.records)


@pytest.mark.asyncio
async def test_unhandled_exception_logged_once_with_500_and_request_id(
    client: AsyncClient, failing_route: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.access"):
        response = await client.get(failing_route, headers={"X-Request-ID": "abc-123"})

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "abc-123"
    errors = [r for r in caplog.records if r.name == "app.access"]
    assert len(errors) == 1
    assert errors[0].status_code == 500  # type: ignore[attr-defined]
    assert errors[0].exc_info is not None


@pytest.mark.asyncio
async def test_missing_request_id_is_generated(client: AsyncClient) -> None:
    response = await client.get("/health/live")

    UUID(response.headers["X-Request-ID"])


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/health/live", "/health/ready", "/metrics"])
async def test_successful_health_probe_not_logged(
    client: AsyncClient, caplog: pytest.LogCaptureFixture, path: str
) -> None:
    with caplog.at_level(logging.INFO, logger="app.access"):
        response = await client.get(path)

    assert response.status_code == 200
    assert not [r for r in caplog.records if r.name == "app.access"]


@pytest.mark.asyncio
async def test_request_id_in_log_and_reset_after_request(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="app.access"):
        await client.get(
            "/api/v1/orders/00000000-0000-0000-0000-000000000000",
            headers={"X-Request-ID": "trace-42"},
        )
        await client.get("/api/v1/orders/00000000-0000-0000-0000-000000000001")

    records = [r for r in caplog.records if r.name == "app.access"]
    assert records[0].request_id == "trace-42"  # type: ignore[attr-defined]
    assert records[1].request_id != "trace-42"  # type: ignore[attr-defined]
