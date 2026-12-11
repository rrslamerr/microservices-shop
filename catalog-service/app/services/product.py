from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ProductNotFoundError
from app.dto.product import ProductCreateDTO, ProductDTO
from app.models.product import Product
from app.repositories.protocols.product import ProductRepositoryProtocol


class ProductService:
    def __init__(
        self,
        session: Session,
        repository: ProductRepositoryProtocol,
    ) -> None:
        self.session = session
        self.repository = repository

    def get_all(self, *, page: int = 1, page_size: int = 100) -> list[ProductDTO]:
        offset = (page - 1) * page_size
        products = self.repository.get_all(offset=offset, limit=page_size)
        return [self._to_dto(product) for product in products]

    def get_by_id(self, product_id: UUID) -> ProductDTO:
        product = self.repository.get_by_id(product_id)
        if product is None:
            raise ProductNotFoundError(f"Product {product_id} not found.")
        return self._to_dto(product)

    def create(self, data: ProductCreateDTO) -> ProductDTO:
        product = self.repository.create(
            name=data.name,
            description=data.description or "",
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
        return self._to_dto(product)

    @staticmethod
    def _to_dto(product: Product) -> ProductDTO:
        return ProductDTO(
            id=product.id,
            name=product.name,
            description=product.description or "",
            price=product.price,
            image=product.image,
            category=product.category,
        )
