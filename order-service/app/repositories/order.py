from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.dto.order import OrderItemToSaveDTO
from app.models.order import Order, OrderItem


class OrderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, order_id: UUID) -> Order | None:
        stmt = (
            select(Order).where(Order.id == order_id).options(selectinload(Order.items))
        )
        return await self._session.scalar(stmt)

    async def create(self, *, items: list[OrderItemToSaveDTO]) -> Order:
        order = Order(
            items=[
                OrderItem(
                    product_id=item.product_id,
                    quantity=item.quantity,
                    price=item.price,
                    position=position,
                )
                for position, item in enumerate(items)
            ]
        )
        self._session.add(order)
        await self._session.flush()
        return order
