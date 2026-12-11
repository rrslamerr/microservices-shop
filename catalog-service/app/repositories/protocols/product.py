from typing import Protocol
from uuid import UUID

from app.models.product import Product


class ProductRepositoryProtocol(Protocol):
    def get_all(self, *, offset: int = 0, limit: int = 100) -> list[Product]: ...
    def get_by_id(self, product_id: UUID) -> Product | None: ...

    def create(
        self,
        *,
        name: str,
        description: str,
        price: int,
        image: str,
        category: str,
    ) -> Product: ...
