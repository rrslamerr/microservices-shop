import logging

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_liveness_returns_alive(client: AsyncClient) -> None:
    response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


@pytest.mark.asyncio
async def test_readiness_check_returns_ready_when_db_is_available(
    client: AsyncClient,
) -> None:
    response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


@pytest.mark.asyncio
async def test_readiness_check_returns_503_when_health_service_reports_not_ready(
    client: AsyncClient, broken_health_service: None, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.access"):
        response = await client.get("/health/ready")

    assert response.status_code == 503
    records = [r for r in caplog.records if r.name == "app.access"]
    assert len(records) == 1
    assert records[0].levelno == logging.ERROR
    assert records[0].status_code == 503  # type: ignore[attr-defined]
