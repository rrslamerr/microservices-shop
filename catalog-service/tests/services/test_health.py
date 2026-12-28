from typing import cast

import pytest
from app.repositories.health import HealthRepository
from app.services.health import HealthService


class FakeHealthRepository:
    def __init__(self, ok: bool) -> None:
        self._ok = ok

    async def ping_db(self) -> bool:
        return self._ok


@pytest.mark.asyncio
@pytest.mark.parametrize(("ok", "expected"), [(True, True), (False, False)])
async def test_check_readiness_returns_repository_result(
    ok: bool, expected: bool
) -> None:
    repository = cast(HealthRepository, FakeHealthRepository(ok))
    service = HealthService(repository)

    assert await service.check_readiness() is expected
