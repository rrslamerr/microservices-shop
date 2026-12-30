from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Order(Base):
    __tablename__ = "orders"

    status: Mapped[str] = mapped_column(server_default="created")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order",
        order_by="OrderItem.position",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint(
            "char_length(status) > 0 and char_length(status) <= 32",
            name="ck_orders_status_range",
        ),
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    order_id: Mapped[UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
    )
    # No FK: products live in catalog-service's database.
    product_id: Mapped[UUID]
    quantity: Mapped[int]
    price: Mapped[int]
    position: Mapped[int] = mapped_column(default=0)
    order: Mapped[Order] = relationship(back_populates="items")

    __table_args__ = (
        CheckConstraint(
            "quantity > 0 and quantity <= 1000000",
            name="ck_order_items_quantity_range",
        ),
        CheckConstraint(
            "price > 0 and price <= 2147483647",
            name="ck_order_items_price_range",
        ),
        UniqueConstraint("order_id", "product_id", name="uq_order_items_order_product"),
        Index("ix_order_items_order_id", "order_id"),
    )
