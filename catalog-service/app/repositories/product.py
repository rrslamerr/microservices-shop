from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product


class ProductRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_all(self, *, offset: int = 0, limit: int = 100) -> list[Product]:
        stmt = (
            select(Product)
            .order_by(Product.name, Product.id)
            .offset(offset)
            .limit(limit)
        )
        return list(await self._session.scalars(stmt))

    async def get_by_id(self, product_id: UUID) -> Product | None:
        return await self._session.get(Product, product_id)

    async def create(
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
        self._session.add(product)
        await self._session.flush()
        return product
