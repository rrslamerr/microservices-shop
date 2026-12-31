from uuid import UUID

from fastapi import APIRouter, status

from app.api.dependencies.order import OrderServiceDep
from app.dto.order import OrderCreateDTO, OrderDTO, OrderItemCreateDTO
from app.schemas.order import OrderCreate, OrderResponse

router = APIRouter(prefix="/orders", tags=["orders"])


# TODO: Require auth (API Gateway) and restrict orders to their owner
# before exposing this route.
@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(order_id: UUID, service: OrderServiceDep) -> OrderDTO:
    return await service.get_by_id(order_id)


# TODO: Require auth (API Gateway) before exposing this route.
# TODO: POST is not idempotent; retries create duplicate orders. Add optional
# Idempotency-Key scoped by user_id once auth is in place.
@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_order(data: OrderCreate, service: OrderServiceDep) -> OrderDTO:
    create_dto = OrderCreateDTO(
        items=[
            OrderItemCreateDTO(
                product_id=item.product_id,
                quantity=item.quantity,
            )
            for item in data.items
        ]
    )
    return await service.create(create_dto)
