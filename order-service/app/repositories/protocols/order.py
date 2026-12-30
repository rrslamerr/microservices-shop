from typing import Protocol
from uuid import UUID

from app.dto.order import OrderItemToSaveDTO
from app.models.order import Order


class OrderRepositoryProtocol(Protocol):
    async def get_by_id(self, order_id: UUID) -> Order | None: ...

    async def create(self, *, items: list[OrderItemToSaveDTO]) -> Order: ...
