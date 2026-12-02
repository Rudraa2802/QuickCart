from fastapi.testclient import TestClient


def test_fixture_starts_with_empty_db_and_creates_item(client: TestClient) -> None:
    initial = client.get("/products")
    assert initial.status_code == 200
    assert initial.json() == []

    created = client.post(
        "/products",
        json={"title": "Test Mouse", "price": 19.99, "stock": 5, "category": "Electronics"},
    )
    assert created.status_code == 201
    assert len(client.get("/products").json()) == 1


def test_fixture_resets_db_between_tests(client: TestClient) -> None:
    # The item created in the previous test must not leak into this test.
    res = client.get("/products")
    assert res.status_code == 200
    assert res.json() == []
