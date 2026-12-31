import asyncio
import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.catalog import CatalogClient
from app.core.exceptions import OrderNotFoundError
from app.core.metrics import ORDER_ITEMS_TOTAL, ORDERS_CREATED_TOTAL
from app.dto.order import OrderCreateDTO, OrderDTO, OrderItemDTO, OrderItemToSaveDTO
from app.models.order import Order
from app.repositories.protocols.order import OrderRepositoryProtocol

logger = logging.getLogger(__name__)


class OrderService:
    def __init__(
        self,
        session: AsyncSession,
        repository: OrderRepositoryProtocol,
        catalog_client: CatalogClient,
        *,
        catalog_concurrency: int = 10,
    ) -> None:
        self._session = session
        self._repository = repository
        self._catalog_client = catalog_client
        self._catalog_concurrency = catalog_concurrency

    async def get_by_id(self, order_id: UUID) -> OrderDTO:
        order = await self._repository.get_by_id(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found.")
        return self._to_dto(order)

    async def create(self, data: OrderCreateDTO) -> OrderDTO:
        # Cap concurrent catalog calls from a single order so it cannot flood catalog.
        semaphore = asyncio.Semaphore(self._catalog_concurrency)

        async def fetch_price(product_id: UUID) -> int:
            async with semaphore:
                return await self._catalog_client.get_product_price(product_id)

        prices = await asyncio.gather(
            *(fetch_price(item.product_id) for item in data.items)
        )

        items = [
            OrderItemToSaveDTO(
                product_id=item.product_id,
                quantity=item.quantity,
                price=price,
            )
            for item, price in zip(data.items, prices, strict=True)
        ]

        async with self._session.begin():
            order = await self._repository.create(items=items)

        ORDERS_CREATED_TOTAL.labels(status="created").inc()

        total_quantity = sum(item.quantity for item in data.items)
        ORDER_ITEMS_TOTAL.inc(total_quantity)

        logger.info("Order created", extra={"order_id": str(order.id)})
        return self._to_dto(order)

    @staticmethod
    def _to_dto(order: Order) -> OrderDTO:
        return OrderDTO(
            id=order.id,
            status=order.status,
            created_at=order.created_at,
            items=[
                OrderItemDTO(
                    id=item.id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                    price=item.price,
                )
                for item in order.items
            ],
        )
