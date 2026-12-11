from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ProductCreateDTO:
    name: str
    description: str | None
    price: int
    image: str
    category: str


@dataclass(frozen=True, slots=True)
class ProductDTO:
    id: UUID
    name: str
    description: str | None
    price: int
    image: str
    category: str
