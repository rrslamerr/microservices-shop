from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

PAYLOAD: dict[str, Any] = {
    "name": "Mug",
    "description": "Ceramic",
    "price": 500,
    "image": "mug.png",
    "category": "kitchen",
}


@pytest.mark.asyncio
async def test_create_product_returns_201(client: AsyncClient) -> None:
    response = await client.post("/api/v1/products", json=PAYLOAD)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Mug"
    assert body["description"] == "Ceramic"
    assert str(UUID(body["id"])) == body["id"]


@pytest.mark.asyncio
async def test_create_product_with_null_description_returns_empty_string(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/products", json={**PAYLOAD, "description": None}
    )

    assert response.status_code == 201
    assert response.json()["description"] == ""


@pytest.mark.asyncio
async def test_get_product_returns_created_product(client: AsyncClient) -> None:
    created = (await client.post("/api/v1/products", json=PAYLOAD)).json()

    response = await client.get(f"/api/v1/products/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


@pytest.mark.asyncio
async def test_get_missing_product_returns_404(client: AsyncClient) -> None:
    product_id = uuid4()

    response = await client.get(f"/api/v1/products/{product_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": f"Product {product_id} not found."}


@pytest.mark.asyncio
async def test_list_products_returns_sorted_page(client: AsyncClient) -> None:
    for name in ("B", "A", "C"):
        await client.post("/api/v1/products", json={**PAYLOAD, "name": name})

    response = await client.get("/api/v1/products", params={"page": 1, "page_size": 2})

    assert response.status_code == 200
    assert [p["name"] for p in response.json()] == ["A", "B"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "overrides",
    [
        {"price": 0},
        {"price": -1},
        {"price": 2_147_483_648},
        {"name": ""},
        {"name": "x" * 256},
        {"description": "x" * 5001},
        {"image": ""},
        {"image": "x" * 2049},
        {"category": ""},
        {"category": "x" * 129},
    ],
)
async def test_create_product_rejects_invalid_fields(
    client: AsyncClient, overrides: dict[str, Any]
) -> None:
    response = await client.post("/api/v1/products", json={**PAYLOAD, **overrides})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_product_accepts_max_field_lengths(client: AsyncClient) -> None:
    payload = {
        **PAYLOAD,
        "name": "x" * 255,
        "description": "x" * 5000,
        "price": 2_147_483_647,
        "image": "x" * 2048,
        "category": "x" * 128,
    }

    response = await client.post("/api/v1/products", json=payload)

    assert response.status_code == 201


@pytest.mark.asyncio
async def test_create_product_requires_description_key(client: AsyncClient) -> None:
    payload = {key: value for key, value in PAYLOAD.items() if key != "description"}

    response = await client.post("/api/v1/products", json=payload)

    assert response.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page": 1_000_001},
        {"page_size": 0},
        {"page_size": 101},
    ],
)
async def test_list_products_rejects_invalid_pagination(
    client: AsyncClient, params: dict[str, int]
) -> None:
    response = await client.get("/api/v1/products", params=params)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_product_rejects_invalid_uuid(client: AsyncClient) -> None:
    response = await client.get("/api/v1/products/not-a-uuid")

    assert response.status_code == 422
