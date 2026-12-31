import asyncio
from collections.abc import AsyncIterator, Iterator
from uuid import UUID

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import NullPool, make_url, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.api.dependencies.health import get_health_service
from app.api.dependencies.order import get_catalog_client
from app.core.config import get_settings
from app.core.exceptions import ProductNotFoundError
from app.core.logging import setup_logging
from app.db.database import get_db
from app.main import app
from app.models.base import Base


@pytest.fixture(scope="session")
def test_database_url() -> str:
    # Always run against <db>_test, never the dev database.
    settings = get_settings()
    return settings.model_copy(
        update={"postgres_db": f"{settings.postgres_db}_test"}
    ).database_url


async def _ensure_database(url: str) -> None:
    db_name = make_url(url).database
    assert db_name is not None
    admin_url = make_url(url).set(database="postgres")

    eng = create_async_engine(admin_url, poolclass=NullPool)
    try:
        async with eng.connect() as conn:
            # CREATE DATABASE cannot run inside a transaction block.
            await conn.execution_options(isolation_level="AUTOCOMMIT")
            exists = await conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": db_name},
            )
            if not exists:
                quoted = conn.dialect.identifier_preparer.quote(db_name)
                await conn.execute(text(f"CREATE DATABASE {quoted}"))
    finally:
        await eng.dispose()


@pytest.fixture(scope="session")
def _schema(test_database_url: str) -> Iterator[None]:
    # Sync fixture runs in its own loop, never shared with per-test engines.
    async def create() -> None:
        await _ensure_database(test_database_url)
        eng = create_async_engine(url=test_database_url, poolclass=NullPool)
        try:
            async with eng.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
                await conn.run_sync(Base.metadata.create_all)
        finally:
            await eng.dispose()

    asyncio.run(create())
    yield


@pytest_asyncio.fixture(scope="function")
async def engine(_schema: None, test_database_url: str) -> AsyncIterator[AsyncEngine]:
    # Requesting _schema ensures pytest runs it before the first engine.
    # Each test runs in a fresh loop; pooled connections cannot be reused across loops.
    eng = create_async_engine(url=test_database_url, poolclass=NullPool)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with engine.connect() as conn:
        tx = await conn.begin()
        # Service commit() releases only a savepoint; outer rollback isolates tests.
        maker = async_sessionmaker(
            bind=conn,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        async with maker() as session:
            yield session
        await tx.rollback()


@pytest_asyncio.fixture(scope="function", autouse=True)
async def _catalog_http_client() -> AsyncIterator[None]:
    # ASGITransport skips lifespan, so app.state must be populated for tests
    # that do not override get_catalog_client.
    app.state.catalog_http_client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(503))
    )
    yield
    await app.state.catalog_http_client.aclose()
    del app.state.catalog_http_client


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


class FakeCatalogClient:
    def __init__(self, prices: dict[UUID, int]) -> None:
        self.prices = prices
        self.error: Exception | None = None

    async def get_product_price(self, product_id: UUID) -> int:
        if self.error is not None:
            raise self.error
        if product_id not in self.prices:
            raise ProductNotFoundError(f"Product {product_id} not found.")
        return self.prices[product_id]


@pytest.fixture(scope="function")
def catalog_client() -> Iterator[FakeCatalogClient]:
    # Override the real HTTP client so API tests never reach catalog-service.
    fake = FakeCatalogClient({})
    previous = app.dependency_overrides.get(get_catalog_client)
    app.dependency_overrides[get_catalog_client] = lambda: fake
    yield fake
    if previous is None:
        app.dependency_overrides.pop(get_catalog_client, None)
    else:
        app.dependency_overrides[get_catalog_client] = previous


@pytest.fixture(scope="function")
def catalog_prices(catalog_client: FakeCatalogClient) -> dict[UUID, int]:
    return catalog_client.prices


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


@pytest.fixture(scope="session", autouse=True)
def _setup_logging() -> None:
    # ASGITransport skips lifespan, so apply the prod logging config explicitly.
    setup_logging(service="order-api")
