from typing import Annotated

from fastapi import Depends

from app.api.dependencies.db import SessionDep
from app.repositories.health import HealthRepository
from app.services.health import HealthService


def get_health_repository(session: SessionDep) -> HealthRepository:
    return HealthRepository(session)


HealthRepositoryDep = Annotated[HealthRepository, Depends(get_health_repository)]


def get_health_service(repository: HealthRepositoryDep) -> HealthService:
    return HealthService(repository)


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
