import logging
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.health import HealthRepository


class BrokenSession:
    async def execute(self, *args: object, **kwargs: object) -> None:
        raise RuntimeError("connection lost")


@pytest.mark.asyncio
async def test_ping_db_returns_true_when_session_works(
    db_session: AsyncSession,
) -> None:
    assert await HealthRepository(db_session).ping_db() is True


@pytest.mark.asyncio
async def test_ping_db_returns_false_when_execute_fails(
    caplog: pytest.LogCaptureFixture,
) -> None:
    repository = HealthRepository(cast(AsyncSession, BrokenSession()))

    with caplog.at_level(logging.WARNING, logger="app.repositories.health"):
        assert await repository.ping_db() is False

    assert "connection lost" in caplog.text
