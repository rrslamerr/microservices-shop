from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(max_length=5000)
    # Upper bound is PostgreSQL INTEGER max.
    price: int = Field(gt=0, le=2_147_483_647)
    image: str = Field(min_length=1, max_length=2048)
    category: str = Field(min_length=1, max_length=128)


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    price: int
    image: str
    category: str
