from uuid import uuid4

import httpx
import pytest

from app.clients.catalog import CatalogClient
from app.core.exceptions import (
    CatalogInvalidResponseError,
    CatalogUnavailableError,
    ProductNotFoundError,
)


def make_client(
    handler: httpx.MockTransport, products_path: str = "/api/v1/products"
) -> CatalogClient:
    return CatalogClient(
        "http://catalog:8000/",
        httpx.AsyncClient(transport=handler),
        products_path=products_path,
    )


@pytest.mark.asyncio
async def test_get_product_price_returns_catalog_price() -> None:
    product_id = uuid4()
    urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        return httpx.Response(200, json={"price": 750})

    price = await make_client(httpx.MockTransport(handler)).get_product_price(
        product_id
    )

    assert price == 750
    assert urls == [f"http://catalog:8000/api/v1/products/{product_id}"]


@pytest.mark.asyncio
async def test_get_product_price_uses_configured_products_path() -> None:
    product_id = uuid4()
    urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        return httpx.Response(200, json={"price": 100})

    await make_client(
        httpx.MockTransport(handler), products_path="/internal/v2/products"
    ).get_product_price(product_id)

    assert urls == [f"http://catalog:8000/internal/v2/products/{product_id}"]


@pytest.mark.asyncio
async def test_get_product_price_raises_not_found() -> None:
    client = make_client(httpx.MockTransport(lambda _: httpx.Response(404)))

    with pytest.raises(ProductNotFoundError):
        await client.get_product_price(uuid4())


@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", [400, 429, 500, 503])
async def test_get_product_price_maps_non_404_errors_to_unavailable(
    status_code: int,
) -> None:
    client = make_client(httpx.MockTransport(lambda _: httpx.Response(status_code)))

    with pytest.raises(CatalogUnavailableError):
        await client.get_product_price(uuid4())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc",
    [httpx.ReadTimeout("timeout"), httpx.ConnectError("refused")],
)
async def test_get_product_price_maps_transport_errors_to_unavailable(
    exc: httpx.RequestError,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc

    client = make_client(httpx.MockTransport(handler))

    with pytest.raises(CatalogUnavailableError):
        await client.get_product_price(uuid4())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"not json"),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"price": 0}),
        httpx.Response(200, json={"price": -1}),
        httpx.Response(200, json={"price": 2_147_483_648}),
        httpx.Response(200, json={"price": "500"}),
        httpx.Response(200, json={"price": True}),
    ],
)
async def test_get_product_price_rejects_malformed_response(
    response: httpx.Response,
) -> None:
    client = make_client(httpx.MockTransport(lambda _: response))

    with pytest.raises(CatalogInvalidResponseError):
        await client.get_product_price(uuid4())
