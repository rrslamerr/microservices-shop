from app.repositories.health import HealthRepository


class HealthService:
    def __init__(self, repository: HealthRepository) -> None:
        self._repository = repository

    async def check_readiness(self) -> bool:
        return await self._repository.ping_db()
