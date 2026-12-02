import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_post_products_returns_201_and_created_json(
    async_client: AsyncClient,
) -> None:
    payload = {
        "title": "Mechanical Keyboard",
        "price": 79.99,
        "stock": 10,
        "category": "Electronics",
    }
    response = await async_client.post("/products", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert data["id"] >= 1
    assert data["title"] == "Mechanical Keyboard"
    assert data["price"] == 79.99
    assert data["stock"] == 10
    assert data["category"] == "Electronics"


@pytest.mark.asyncio
async def test_get_non_existent_product_returns_404(
    async_client: AsyncClient,
) -> None:
    response = await async_client.get("/products/9999")

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_order_more_than_available_stock_returns_400(
    async_client: AsyncClient,
) -> None:
    create_res = await async_client.post(
        "/products",
        json={"title": "USB-C Hub", "price": 45.0, "stock": 3, "category": "Accessories"},
    )
    assert create_res.status_code == 201
    product_id = create_res.json()["id"]

    order_res = await async_client.post(
        "/orders",
        json={"product_id": product_id, "quantity": 10},
    )
    assert order_res.status_code == 400
    assert "insufficient stock" in order_res.json()["detail"].lower()

    # Confirm stock was not decremented after the rejected order.
    product_res = await async_client.get(f"/products/{product_id}")
    assert product_res.status_code == 200
    assert product_res.json()["stock"] == 3


@pytest.mark.asyncio
async def test_root_and_health_endpoints(async_client: AsyncClient) -> None:
    root_res = await async_client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["docs"] == "/docs"

    health_res = await async_client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "healthy"
