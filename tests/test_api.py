import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database import Base, get_db
from src.main import app


class TestQuickCartAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.TestingSessionLocal = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False
        )
        Base.metadata.create_all(bind=self.engine)

        def override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def test_list_products_and_filter(self) -> None:
        items = [
            {"title": "USB Cable", "price": 15.0, "stock": 10, "category": "Accessories"},
            {"title": "Gaming Monitor", "price": 299.0, "stock": 5, "category": "Electronics"},
            {"title": "Budget Mouse", "price": 45.0, "stock": 20, "category": "Electronics"},
            {"title": "Leather Sleeve", "price": 120.0, "stock": 8, "category": "Accessories"},
        ]
        for item in items:
            res = self.client.post("/products", json=item)
            self.assertEqual(res.status_code, 201)

        all_res = self.client.get("/products")
        self.assertEqual(all_res.status_code, 200)
        self.assertEqual(len(all_res.json()), 4)

        min_price_res = self.client.get("/products", params={"min_price": 100})
        self.assertEqual(min_price_res.status_code, 200)
        self.assertEqual(
            [p["title"] for p in min_price_res.json()],
            ["Gaming Monitor", "Leather Sleeve"],
        )

        category_res = self.client.get("/products", params={"category": "electronics"})
        self.assertEqual(category_res.status_code, 200)
        self.assertEqual(
            [p["title"] for p in category_res.json()],
            ["Gaming Monitor", "Budget Mouse"],
        )

        combined_res = self.client.get(
            "/products", params={"min_price": 100, "category": "Electronics"}
        )
        self.assertEqual(combined_res.status_code, 200)
        self.assertEqual(
            [p["title"] for p in combined_res.json()],
            ["Gaming Monitor"],
        )

    def test_create_product_and_get_by_id(self) -> None:
        create_res = self.client.post(
            "/products",
            json={
                "title": "Mechanical Keyboard",
                "price": 79.99,
                "stock": 10,
                "category": "Electronics",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        created = create_res.json()
        self.assertEqual(created["title"], "Mechanical Keyboard")
        self.assertEqual(created["price"], 79.99)
        self.assertEqual(created["stock"], 10)

        get_res = self.client.get(f"/products/{created['id']}")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()["id"], created["id"])

    def test_create_product_rejects_negative_price(self) -> None:
        res = self.client.post(
            "/products",
            json={"title": "Bad Item", "price": -5.0, "stock": 3},
        )
        self.assertEqual(res.status_code, 422)

    def test_get_missing_product_returns_404(self) -> None:
        res = self.client.get("/products/9999")
        self.assertEqual(res.status_code, 404)

    def test_patch_product_stock(self) -> None:
        created = self.client.post(
            "/products",
            json={"title": "USB-C Cable", "price": 12.5, "stock": 5},
        ).json()

        patch_res = self.client.patch(
            f"/products/{created['id']}/stock",
            json={"stock": 25},
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()["stock"], 25)

        missing_res = self.client.patch("/products/9999/stock", json={"stock": 10})
        self.assertEqual(missing_res.status_code, 404)

        negative_res = self.client.patch(
            f"/products/{created['id']}/stock", json={"stock": -1}
        )
        self.assertEqual(negative_res.status_code, 422)

    def test_delete_product(self) -> None:
        created = self.client.post(
            "/products",
            json={"title": "Desk Lamp", "price": 35.0, "stock": 6},
        ).json()
        product_id = created["id"]

        del_res = self.client.delete(f"/products/{product_id}")
        self.assertEqual(del_res.status_code, 204)

        get_res = self.client.get(f"/products/{product_id}")
        self.assertEqual(get_res.status_code, 404)

        missing_del = self.client.delete("/products/9999")
        self.assertEqual(missing_del.status_code, 404)

    def test_create_order_checks_and_decrements_stock(self) -> None:
        created = self.client.post(
            "/products",
            json={"title": "Wireless Mouse", "price": 25.0, "stock": 4},
        ).json()
        product_id = created["id"]

        order_res = self.client.post(
            "/orders",
            json={"product_id": product_id, "quantity": 3},
        )
        self.assertEqual(order_res.status_code, 201)
        order_data = order_res.json()
        self.assertEqual(order_data["quantity"], 3)
        self.assertEqual(order_data["total_price"], 75.0)
        self.assertEqual(order_data["remaining_stock"], 1)

        # Ordering more than remaining stock (1) should return 400 and leave stock untouched.
        fail_res = self.client.post(
            "/orders",
            json={"product_id": product_id, "quantity": 2},
        )
        self.assertEqual(fail_res.status_code, 400)

        product_after = self.client.get(f"/products/{product_id}").json()
        self.assertEqual(product_after["stock"], 1)

    def test_cors_allows_configured_frontend_origins(self) -> None:
        preflight = self.client.options(
            "/products",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        self.assertEqual(preflight.status_code, 200)
        self.assertEqual(
            preflight.headers.get("access-control-allow-origin"),
            "http://localhost:3000",
        )

        allowed_get = self.client.get(
            "/products", headers={"Origin": "http://127.0.0.1:3000"}
        )
        self.assertEqual(allowed_get.status_code, 200)
        self.assertEqual(
            allowed_get.headers.get("access-control-allow-origin"),
            "http://127.0.0.1:3000",
        )

        disallowed_get = self.client.get(
            "/products", headers={"Origin": "http://evil.example.com"}
        )
        self.assertIsNone(disallowed_get.headers.get("access-control-allow-origin"))

    def test_create_order_missing_product_returns_404(self) -> None:
        res = self.client.post(
            "/orders",
            json={"product_id": 9999, "quantity": 1},
        )
        self.assertEqual(res.status_code, 404)


if __name__ == "__main__":
    unittest.main()
