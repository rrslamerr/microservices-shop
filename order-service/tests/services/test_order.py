import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from prometheus_client import REGISTRY
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.catalog import CatalogClient
from app.core.exceptions import OrderNotFoundError, ProductNotFoundError
from app.dto.order import (
    OrderCreateDTO,
    OrderItemCreateDTO,
    OrderItemToSaveDTO,
)
from app.models.order import Order, OrderItem
from app.services.order import OrderService


class FakeOrderRepository:
    def __init__(self, orders: list[Order] | None = None) -> None:
        self.orders = orders or []
        self.created_items: list[OrderItemToSaveDTO] | None = None
        self.fail_flush = False

    async def get_by_id(self, order_id: UUID) -> Order | None:
        return next((o for o in self.orders if o.id == order_id), None)

    async def create(self, *, items: list[OrderItemToSaveDTO]) -> Order:
        if self.fail_flush:
            raise RuntimeError("flush failed")
        self.created_items = items
        order = Order(
            id=uuid4(),
            status="created",
            created_at=datetime.now(UTC),
            items=[
                OrderItem(
                    id=uuid4(),
                    product_id=item.product_id,
                    quantity=item.quantity,
                    price=item.price,
                )
                for item in items
            ],
        )
        self.orders.append(order)
        return order


class FakeCatalogClient:
    def __init__(
        self,
        prices: dict[UUID, int] | None = None,
        *,
        default_price: int | None = 500,
    ) -> None:
        self.prices = prices or {}
        self.default_price = default_price
        self.requested: list[UUID] = []

    async def get_product_price(self, product_id: UUID) -> int:
        self.requested.append(product_id)
        if product_id in self.prices:
            return self.prices[product_id]
        if self.default_price is not None:
            return self.default_price
        raise ProductNotFoundError(f"Product {product_id} not found.")


class FakeSession:
    def __init__(self, *, fail_commit: bool = False) -> None:
        self.fail_commit = fail_commit
        self.commits = 0
        self.rollbacks = 0

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[None]:
        try:
            yield
        except BaseException:
            self.rollbacks += 1
            raise
        if self.fail_commit:
            self.rollbacks += 1
            raise RuntimeError("commit failed")
        self.commits += 1


def orders_created_counter(status: str) -> float:
    value = REGISTRY.get_sample_value("orders_created_total", {"status": status})
    return value or 0.0


def order_items_counter() -> float:
    return REGISTRY.get_sample_value("order_items_total") or 0.0


def make_order(**overrides: Any) -> Order:
    fields: dict[str, Any] = {
        "id": uuid4(),
        "status": "created",
        "created_at": datetime.now(UTC),
        "items": [OrderItem(id=uuid4(), product_id=uuid4(), quantity=1, price=100)],
    }
    return Order(**(fields | overrides))


def make_create_dto(product_id: UUID | None = None) -> OrderCreateDTO:
    return OrderCreateDTO(
        items=[OrderItemCreateDTO(product_id=product_id or uuid4(), quantity=2)]
    )


def make_service(
    repository: FakeOrderRepository,
    catalog_client: FakeCatalogClient | None = None,
    *,
    fail_commit: bool = False,
) -> tuple[OrderService, FakeSession, FakeCatalogClient]:
    session = FakeSession(fail_commit=fail_commit)
    catalog = catalog_client or FakeCatalogClient()
    service = OrderService(
        session=cast(AsyncSession, session),
        repository=repository,
        catalog_client=cast(CatalogClient, catalog),
    )
    return service, session, catalog


@pytest.mark.asyncio
async def test_get_by_id_returns_dto() -> None:
    order = make_order()
    service, _, _ = make_service(FakeOrderRepository([order]))

    dto = await service.get_by_id(order.id)

    assert dto.id == order.id
    assert len(dto.items) == 1
    assert dto.items[0].product_id == order.items[0].product_id


@pytest.mark.asyncio
async def test_get_by_id_raises_not_found() -> None:
    service, _, _ = make_service(FakeOrderRepository())

    with pytest.raises(OrderNotFoundError):
        await service.get_by_id(uuid4())


@pytest.mark.asyncio
async def test_create_fetches_prices_and_commits() -> None:
    product_id = uuid4()
    repository = FakeOrderRepository()
    catalog = FakeCatalogClient({product_id: 750}, default_price=None)
    service, session, _ = make_service(repository, catalog)
    dto_in = make_create_dto(product_id)

    dto = await service.create(dto_in)

    assert catalog.requested == [product_id]
    assert repository.created_items == [
        OrderItemToSaveDTO(product_id=product_id, quantity=2, price=750)
    ]
    assert session.commits == 1
    assert dto.id == repository.orders[0].id
    assert dto.items[0].quantity == 2
    assert dto.items[0].price == 750


@pytest.mark.asyncio
async def test_create_stops_on_unknown_product() -> None:
    repository = FakeOrderRepository()
    catalog = FakeCatalogClient(default_price=None)
    service, session, _ = make_service(repository, catalog)

    with pytest.raises(ProductNotFoundError):
        await service.create(make_create_dto())

    assert repository.created_items is None
    assert session.commits == 0


@pytest.mark.asyncio
async def test_create_rolls_back_when_commit_fails() -> None:
    repository = FakeOrderRepository()
    service, session, _ = make_service(repository, fail_commit=True)

    with pytest.raises(RuntimeError, match="commit failed"):
        await service.create(make_create_dto())

    assert session.rollbacks == 1
    assert session.commits == 0


@pytest.mark.asyncio
async def test_create_rolls_back_when_flush_fails() -> None:
    repository = FakeOrderRepository()
    repository.fail_flush = True
    service, session, _ = make_service(repository)

    with pytest.raises(RuntimeError, match="flush failed"):
        await service.create(make_create_dto())

    assert session.rollbacks == 1
    assert session.commits == 0
    assert repository.orders == []


@pytest.mark.asyncio
async def test_create_logs_order_created(caplog: pytest.LogCaptureFixture) -> None:
    repository = FakeOrderRepository()
    service, _, _ = make_service(repository)

    with caplog.at_level(logging.INFO, logger="app.services.order"):
        dto = await service.create(make_create_dto())

    records = [r for r in caplog.records if r.name == "app.services.order"]
    assert len(records) == 1
    assert records[0].order_id == str(dto.id)  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_create_increments_orders_and_items_metrics() -> None:
    repository = FakeOrderRepository()
    service, _, _ = make_service(repository)
    created_before = orders_created_counter("created")
    items_before = order_items_counter()

    await service.create(make_create_dto())

    assert orders_created_counter("created") == created_before + 1
    assert order_items_counter() == items_before + 2


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_commit", [False, True])
async def test_failed_create_does_not_increment_metrics(fail_commit: bool) -> None:
    repository = FakeOrderRepository()
    repository.fail_flush = not fail_commit
    service, _, _ = make_service(repository, fail_commit=fail_commit)
    created_before = orders_created_counter("created")
    items_before = order_items_counter()

    with pytest.raises(RuntimeError):
        await service.create(make_create_dto())

    assert orders_created_counter("created") == created_before
    assert order_items_counter() == items_before
