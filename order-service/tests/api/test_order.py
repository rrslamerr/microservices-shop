from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from app.core.exceptions import CatalogUnavailableError

PRODUCT_ID = "00000000-0000-0000-0000-000000000001"
ITEM: dict[str, Any] = {
    "product_id": PRODUCT_ID,
    "quantity": 2,
}
PAYLOAD: dict[str, Any] = {"items": [ITEM]}


@pytest.mark.asyncio
async def test_create_order_returns_201(
    client: AsyncClient, catalog_prices: dict[UUID, int]
) -> None:
    catalog_prices[UUID(PRODUCT_ID)] = 500

    response = await client.post("/api/v1/orders", json=PAYLOAD)

    assert response.status_code == 201
    body = response.json()
    assert str(UUID(body["id"])) == body["id"]
    assert body["status"] == "created"
    assert body["created_at"]
    assert len(body["items"]) == 1
    assert body["items"][0]["product_id"] == PRODUCT_ID
    assert body["items"][0]["quantity"] == 2
    assert body["items"][0]["price"] == 500


@pytest.mark.asyncio
async def test_create_order_returns_404_for_unknown_product(
    client: AsyncClient, catalog_prices: dict[UUID, int]
) -> None:
    product_id = uuid4()

    response = await client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": str(product_id), "quantity": 1}]},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": f"Product {product_id} not found."}


@pytest.mark.asyncio
async def test_create_order_returns_503_when_catalog_unavailable(
    client: AsyncClient, catalog_client: Any
) -> None:
    catalog_client.error = CatalogUnavailableError("Catalog is unreachable.")

    response = await client.post("/api/v1/orders", json=PAYLOAD)

    assert response.status_code == 503
    assert response.json() == {"detail": "Catalog is unreachable."}


@pytest.mark.asyncio
async def test_get_order_returns_created_order_with_items_in_request_order(
    client: AsyncClient, catalog_prices: dict[UUID, int]
) -> None:
    product_ids = [str(uuid4()) for _ in range(3)]
    for index, product_id in enumerate(product_ids):
        catalog_prices[UUID(product_id)] = 100 + index
    payload = {
        "items": [
            {"product_id": product_id, "quantity": index + 1}
            for index, product_id in enumerate(product_ids)
        ]
    }

    created_response = await client.post("/api/v1/orders", json=payload)
    created = created_response.json()

    assert created_response.status_code == 201
    assert [item["product_id"] for item in created["items"]] == product_ids

    response = await client.get(f"/api/v1/orders/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


@pytest.mark.asyncio
async def test_get_missing_order_returns_404(client: AsyncClient) -> None:
    order_id = uuid4()

    response = await client.get(f"/api/v1/orders/{order_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": f"Order {order_id} not found."}


@pytest.mark.asyncio
async def test_get_order_rejects_invalid_uuid(client: AsyncClient) -> None:
    response = await client.get("/api/v1/orders/not-a-uuid")

    assert response.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"items": []},
        {"items": [ITEM] * 101},
        {"items": [ITEM, {**ITEM, "quantity": 3}]},
        {"items": [{**ITEM, "quantity": 0}]},
        {"items": [{**ITEM, "quantity": 1_000_001}]},
        {"items": [{**ITEM, "product_id": "not-a-uuid"}]},
    ],
)
async def test_create_order_rejects_invalid_payload(
    client: AsyncClient, payload: dict[str, Any]
) -> None:
    response = await client.post("/api/v1/orders", json=payload)

    assert response.status_code == 422
