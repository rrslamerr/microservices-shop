from typing import Annotated

from fastapi import Depends

from app.api.dependencies.db import SessionDep
from app.repositories.product import ProductRepository
from app.services.product import ProductRepositoryProtocol, ProductService


def get_product_repository(session: SessionDep) -> ProductRepositoryProtocol:
    return ProductRepository(session)


ProductRepositoryDep = Annotated[
    ProductRepositoryProtocol, Depends(get_product_repository)
]


def get_product_service(
    session: SessionDep,
    repository: ProductRepositoryDep,
) -> ProductService:

    return ProductService(
        session=session,
        repository=repository,
    )


ProductServiceDep = Annotated[ProductService, Depends(get_product_service)]
