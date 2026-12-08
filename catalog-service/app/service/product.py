from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ProductNotFoundError
from app.models.product import Product
from app.repositories.product import ProductRepository
from app.schemas.product import ProductCreate


class ProductService:
    def __init__(self, repository: ProductRepository, session: Session) -> None:
        self.session = session
        self.repository = repository

    def get_all(self) -> list[Product]:
        return self.repository.get_all()

    def get_by_id(self, product_id: UUID) -> Product:
        product = self.repository.get_by_id(product_id)
        if product is None:
            raise ProductNotFoundError(f"Product {product_id} not found.")
        return product

    def create(self, data: ProductCreate) -> Product:
        product = self.repository.create(
            name=data.name,
            description=data.description,
            price=data.price,
            image=data.image,
            category=data.category,
        )
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        self.session.refresh(product)
        return product
