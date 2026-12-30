from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class OrderItemCreateDTO:
    product_id: UUID
    quantity: int


@dataclass(frozen=True, slots=True)
class OrderCreateDTO:
    items: list[OrderItemCreateDTO]


@dataclass(frozen=True, slots=True)
class OrderItemToSaveDTO:
    product_id: UUID
    quantity: int
    price: int


@dataclass(frozen=True, slots=True)
class OrderItemDTO:
    id: UUID
    product_id: UUID
    quantity: int
    price: int


@dataclass(frozen=True, slots=True)
class OrderDTO:
    id: UUID
    status: str
    created_at: datetime
    items: list[OrderItemDTO]
