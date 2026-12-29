import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProductNotFoundError
from app.dto.product import ProductCreateDTO, ProductDTO
from app.models.product import Product
from app.repositories.protocols.product import ProductRepositoryProtocol

logger = logging.getLogger(__name__)


class ProductService:
    def __init__(
        self,
        session: AsyncSession,
        repository: ProductRepositoryProtocol,
    ) -> None:
        self._session = session
        self._repository = repository

    async def get_all(self, *, page: int = 1, page_size: int = 100) -> list[ProductDTO]:
        offset = (page - 1) * page_size
        products = await self._repository.get_all(offset=offset, limit=page_size)
        return [self._to_dto(product) for product in products]

    async def get_by_id(self, product_id: UUID) -> ProductDTO:
        product = await self._repository.get_by_id(product_id)
        if product is None:
            raise ProductNotFoundError(f"Product {product_id} not found.")
        return self._to_dto(product)

    async def create(self, data: ProductCreateDTO) -> ProductDTO:
        product = await self._repository.create(
            name=data.name,
            description=data.description or "",
            price=data.price,
            image=data.image,
            category=data.category,
        )

        try:
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            raise
        await self._session.refresh(product)

        logger.info(
            "Product created",
            extra={"product_id": str(product.id), "category": product.category},
        )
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
