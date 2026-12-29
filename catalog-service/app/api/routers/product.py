from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.dependencies.product import ProductServiceDep
from app.dto.product import ProductCreateDTO, ProductDTO
from app.schemas.product import ProductCreate, ProductResponse

router = APIRouter(prefix="/products", tags=["products"])


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: UUID, service: ProductServiceDep) -> ProductDTO:
    return await service.get_by_id(product_id)


@router.get("", response_model=list[ProductResponse])
async def get_products(
    service: ProductServiceDep,
    # Cap page so OFFSET cannot overflow PostgreSQL bigint.
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[ProductDTO]:
    return await service.get_all(page=page, page_size=page_size)


# TODO: Require auth (API Gateway) before exposing this route.
@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(data: ProductCreate, service: ProductServiceDep) -> ProductDTO:
    create_dto = ProductCreateDTO(**data.model_dump())
    return await service.create(create_dto)
