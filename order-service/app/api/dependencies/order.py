from typing import Annotated

from fastapi import Depends, Request

from app.api.dependencies.db import SessionDep
from app.clients.catalog import CatalogClient
from app.core.config import get_settings
from app.repositories.order import OrderRepository
from app.repositories.protocols.order import OrderRepositoryProtocol
from app.services.order import OrderService


def get_order_repository(session: SessionDep) -> OrderRepositoryProtocol:
    return OrderRepository(session)


OrderRepositoryDep = Annotated[OrderRepositoryProtocol, Depends(get_order_repository)]


def get_catalog_client(request: Request) -> CatalogClient:
    settings = get_settings()
    return CatalogClient(
        settings.catalog_url,
        request.app.state.catalog_http_client,
        products_path=settings.catalog_products_path,
    )


CatalogClientDep = Annotated[CatalogClient, Depends(get_catalog_client)]


def get_order_service(
    session: SessionDep,
    repository: OrderRepositoryDep,
    catalog_client: CatalogClientDep,
) -> OrderService:
    return OrderService(
        session=session,
        repository=repository,
        catalog_client=catalog_client,
        catalog_concurrency=get_settings().catalog_concurrency,
    )


OrderServiceDep = Annotated[OrderService, Depends(get_order_service)]
