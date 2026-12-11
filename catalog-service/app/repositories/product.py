from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Product


class ProductRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_all(self, *, offset: int = 0, limit: int = 100) -> list[Product]:
        stmt = (
            select(Product)
            .order_by(Product.name, Product.id)
            .offset(offset)
            .limit(limit)
        )
        return list(self.session.scalars(stmt))

    def get_by_id(self, product_id: UUID) -> Product | None:
        return self.session.get(Product, product_id)

    def create(
        self,
        *,
        name: str,
        description: str,
        price: int,
        image: str,
        category: str,
    ) -> Product:
        product = Product(
            name=name,
            description=description,
            price=price,
            image=image,
            category=category,
        )
        self.session.add(product)
        self.session.flush()
        return product
