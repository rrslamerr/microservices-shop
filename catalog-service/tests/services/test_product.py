import logging
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProductNotFoundError
from app.dto.product import ProductCreateDTO
from app.models.product import Product
from app.services.product import ProductService


class FakeProductRepository:
    def __init__(self, products: list[Product] | None = None) -> None:
        self.products = products or []
        self.offset: int | None = None
        self.limit: int | None = None
        self.created: dict[str, object] | None = None

    async def get_all(self, *, offset: int = 0, limit: int = 100) -> list[Product]:
        self.offset = offset
        self.limit = limit
        return self.products

    async def get_by_id(self, product_id: UUID) -> Product | None:
        return next((p for p in self.products if p.id == product_id), None)

    async def create(
        self,
        *,
        name: str,
        description: str,
        price: int,
        image: str,
        category: str,
    ) -> Product:
        self.created = {
            "name": name,
            "description": description,
            "price": price,
            "image": image,
            "category": category,
        }
        product = Product(
            id=uuid4(),
            name=name,
            description=description,
            price=price,
            image=image,
            category=category,
        )
        self.products.append(product)
        return product


class FakeSession:
    def __init__(self, *, fail_commit: bool = False) -> None:
        self.fail_commit = fail_commit
        self.commits = 0
        self.rollbacks = 0
        self.refreshed: list[Product] = []

    async def commit(self) -> None:
        if self.fail_commit:
            raise RuntimeError("commit failed")
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1

    async def refresh(self, instance: Product) -> None:
        self.refreshed.append(instance)


def make_product(**overrides: Any) -> Product:
    fields: dict[str, Any] = {
        "id": uuid4(),
        "name": "Mug",
        "description": None,
        "price": 500,
        "image": "mug.png",
        "category": "kitchen",
    }
    return Product(**(fields | overrides))


def make_create_dto(**overrides: Any) -> ProductCreateDTO:
    fields: dict[str, Any] = {
        "name": "Mug",
        "description": "Ceramic",
        "price": 500,
        "image": "mug.png",
        "category": "kitchen",
    }
    return ProductCreateDTO(**(fields | overrides))


def make_service(
    repository: FakeProductRepository, *, fail_commit: bool = False
) -> tuple[ProductService, FakeSession]:
    session = FakeSession(fail_commit=fail_commit)
    service = ProductService(
        session=cast(AsyncSession, session),
        repository=repository,
    )
    return service, session


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("page", "page_size", "offset"),
    [(1, 100, 0), (2, 10, 10), (3, 25, 50)],
)
async def test_get_all_translates_page_to_offset(
    page: int, page_size: int, offset: int
) -> None:
    repository = FakeProductRepository()
    service, _ = make_service(repository)

    await service.get_all(page=page, page_size=page_size)

    assert repository.offset == offset
    assert repository.limit == page_size


@pytest.mark.asyncio
async def test_get_all_returns_dtos_with_empty_description() -> None:
    service, _ = make_service(FakeProductRepository([make_product() for _ in range(3)]))

    dtos = await service.get_all()

    assert [p.description for p in dtos] == [""] * 3


@pytest.mark.asyncio
async def test_get_by_id_returns_dto_with_empty_description() -> None:
    product = make_product()
    service, _ = make_service(FakeProductRepository([product]))

    dto = await service.get_by_id(product.id)

    assert dto.id == product.id
    assert dto.description == ""


@pytest.mark.asyncio
async def test_get_by_id_raises_not_found() -> None:
    product_id = uuid4()
    service, _ = make_service(FakeProductRepository())

    with pytest.raises(ProductNotFoundError):
        await service.get_by_id(product_id)


@pytest.mark.asyncio
async def test_create_passes_fields_normalizes_description_and_commits() -> None:
    repository = FakeProductRepository()
    service, session = make_service(repository)

    dto = await service.create(make_create_dto(description=None))

    assert repository.created == {
        "name": "Mug",
        "description": "",
        "price": 500,
        "image": "mug.png",
        "category": "kitchen",
    }
    assert session.commits == 1
    assert len(session.refreshed) == 1
    assert dto.id == session.refreshed[0].id
    assert dto.description == ""


@pytest.mark.asyncio
async def test_create_rolls_back_when_commit_fails() -> None:
    repository = FakeProductRepository()
    service, session = make_service(repository, fail_commit=True)

    with pytest.raises(RuntimeError, match="commit failed"):
        await service.create(make_create_dto())

    assert session.rollbacks == 1
    assert session.commits == 0
    assert session.refreshed == []


@pytest.mark.asyncio
async def test_create_logs_product_created(
    caplog: pytest.LogCaptureFixture,
) -> None:
    repository = FakeProductRepository()
    service, _ = make_service(repository)

    with caplog.at_level(logging.INFO, logger="app.services.product"):
        dto = await service.create(make_create_dto())

    records = [r for r in caplog.records if r.name == "app.services.product"]
    assert len(records) == 1
    assert records[0].product_id == str(dto.id)  # type: ignore[attr-defined]
