from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.repositories.product import ProductRepository


def make_product(name: str, price: int = 100) -> Product:
    return Product(
        name=name,
        description=None,
        price=price,
        image=f"{name}.png",
        category="test",
    )


@pytest.mark.asyncio
async def test_get_all_orders_by_name_and_paginates(
    db_session: AsyncSession,
) -> None:
    db_session.add_all([make_product("B"), make_product("A"), make_product("C")])
    await db_session.flush()

    repository = ProductRepository(db_session)

    first_page = await repository.get_all(offset=0, limit=1)
    second_page = await repository.get_all(offset=1, limit=2)

    assert [p.name for p in first_page] == ["A"]
    assert [p.name for p in second_page] == ["B", "C"]


@pytest.mark.asyncio
async def test_get_all_uses_id_as_tiebreaker(db_session: AsyncSession) -> None:
    first = make_product("Same")
    second = make_product("Same")
    first.id = uuid4()
    second.id = uuid4()
    db_session.add_all([first, second])
    await db_session.flush()

    products = await ProductRepository(db_session).get_all()

    assert [p.id for p in products] == sorted([first.id, second.id])


@pytest.mark.asyncio
async def test_get_by_id_returns_none_for_missing(
    db_session: AsyncSession,
) -> None:
    assert await ProductRepository(db_session).get_by_id(uuid4()) is None


@pytest.mark.asyncio
async def test_create_assigns_id(db_session: AsyncSession) -> None:
    product = await ProductRepository(db_session).create(
        name="Mug",
        description="Ceramic",
        price=500,
        image="mug.png",
        category="kitchen",
    )

    assert product.id is not None
    assert product.price == 500
