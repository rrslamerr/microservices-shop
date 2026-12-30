from uuid import UUID

import httpx

from app.core.exceptions import (
    CatalogInvalidResponseError,
    CatalogUnavailableError,
    ProductNotFoundError,
)

# Upper bound is PostgreSQL INTEGER max.
MAX_PRICE = 2_147_483_647


class CatalogClient:
    def __init__(
        self, base_url: str, client: httpx.AsyncClient, *, products_path: str
    ) -> None:
        self._products_url = f"{base_url.rstrip('/')}/{products_path.strip('/')}"
        self._client = client

    async def get_product_price(self, product_id: UUID) -> int:
        try:
            response = await self._client.get(f"{self._products_url}/{product_id}")
        except httpx.TimeoutException as exc:
            raise CatalogUnavailableError("Catalog request timed out.") from exc
        except httpx.RequestError as exc:
            raise CatalogUnavailableError("Catalog is unreachable.") from exc

        if response.status_code == 404:
            raise ProductNotFoundError(f"Product {product_id} not found.")
        if not response.is_success:
            raise CatalogUnavailableError(
                f"Catalog returned unexpected status {response.status_code}."
            )

        try:
            price = response.json()["price"]
        except (ValueError, KeyError, TypeError) as exc:
            raise CatalogInvalidResponseError(
                "Catalog returned malformed product."
            ) from exc

        if (
            isinstance(price, bool)
            or not isinstance(price, int)
            or not 0 < price <= MAX_PRICE
        ):
            raise CatalogInvalidResponseError("Catalog returned invalid price.")
        return price
