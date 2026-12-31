from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.dto.order import OrderItemToSaveDTO
from app.repositories.order import OrderRepository


@pytest.mark.asyncio
async def test_create_returns_order_with_items(db_session: AsyncSession) -> None:
    product_id = uuid4()
    repository = OrderRepository(db_session)

    order = await repository.create(
        items=[OrderItemToSaveDTO(product_id=product_id, quantity=2, price=500)]
    )

    assert order.id is not None
    assert order.status == "created"
    assert len(order.items) == 1
    assert order.items[0].product_id == product_id
    assert order.items[0].price == 500


@pytest.mark.asyncio
async def test_get_by_id_returns_none_for_missing(
    db_session: AsyncSession,
) -> None:
    assert await OrderRepository(db_session).get_by_id(uuid4()) is None


@pytest.mark.asyncio
async def test_get_by_id_eager_loads_items_in_created_order(
    db_session: AsyncSession,
) -> None:
    repository = OrderRepository(db_session)
    product_ids = [uuid4() for _ in range(3)]
    order = await repository.create(
        items=[
            OrderItemToSaveDTO(product_id=product_id, quantity=index + 1, price=100)
            for index, product_id in enumerate(product_ids)
        ]
    )
    order_id = order.id
    db_session.expire_all()

    loaded = await repository.get_by_id(order_id)

    assert loaded is not None
    assert [item.product_id for item in loaded.items] == product_ids
