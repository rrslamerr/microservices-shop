import asyncio
from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from app.api.dependencies.health import get_health_service
from app.core.config import get_settings
from app.db.database import get_db
from app.main import app
from app.models.base import Base
from httpx import ASGITransport, AsyncClient
from sqlalchemy import NullPool
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


@pytest.fixture(scope="session")
def _schema() -> Iterator[None]:
    async def create() -> None:
        eng = create_async_engine(url=get_settings().database_url, poolclass=NullPool)
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await eng.dispose()

    asyncio.run(create())
    yield


@pytest_asyncio.fixture(scope="function")
async def engine(_schema: None) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(url=get_settings().database_url, poolclass=NullPool)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with engine.connect() as conn:
        tx = await conn.begin()
        maker = async_sessionmaker(
            bind=conn,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        async with maker() as session:
            yield session
        await tx.rollback()


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    previous = app.dependency_overrides.get(get_db)

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c
    if previous is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = previous


class BrokenHealthService:
    async def check_readiness(self) -> bool:
        return False


@pytest.fixture(scope="function")
def broken_health_service() -> Iterator[None]:
    previous = app.dependency_overrides.get(get_health_service)

    def override() -> BrokenHealthService:
        return BrokenHealthService()

    app.dependency_overrides[get_health_service] = override
    yield
    if previous is None:
        app.dependency_overrides.pop(get_health_service, None)
    else:
        app.dependency_overrides[get_health_service] = previous
