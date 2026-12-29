from sqlalchemy import CheckConstraint, Index
from sqlalchemy.orm import Mapped

from app.models.base import Base


class Product(Base):
    __tablename__ = "products"

    name: Mapped[str]
    description: Mapped[str | None]
    price: Mapped[int]
    image: Mapped[str]
    category: Mapped[str]

    __table_args__ = (
        CheckConstraint(
            "char_length(name) > 0 and char_length(name) <= 255",
            name="ck_products_name_range",
        ),
        CheckConstraint(
            "char_length(description) <= 5000",
            name="ck_products_description_range",
        ),
        CheckConstraint(
            "char_length(image) > 0 and char_length(image) <= 2048",
            name="ck_products_image_range",
        ),
        CheckConstraint(
            "char_length(category) > 0 and char_length(category) <= 128",
            name="ck_products_category_range",
        ),
        Index("ix_products_name_id", "name", "id"),
    )
