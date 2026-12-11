from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Product(Base):
    __tablename__ = "products"

    name: Mapped[str]
    description: Mapped[str | None] = mapped_column(default=None)
    price: Mapped[int]
    image: Mapped[str]
    category: Mapped[str]
