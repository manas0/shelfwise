from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient
from shelfwise.api import create_app
from shelfwise.config import Settings


def test_api_health(tmp_path: Path):
    app = create_app(Settings(database_url=str(tmp_path / "test.db")))
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_create_product_and_warehouse_and_stock(tmp_path: Path):
    app = create_app(Settings(database_url=str(tmp_path / "test.db")))
    client = TestClient(app)

    product = client.post("/products", json={"sku": "PEN-BLUE", "name": "Blue Pen", "price_cents": 199, "reorder_point": 5})
    assert product.status_code == 200
    assert product.json()["sku"] == "PEN-BLUE"

    warehouse = client.post("/warehouses", json={"code": "main", "name": "Main Warehouse"})
    assert warehouse.status_code == 200

    stock = client.post("/inventory/receive", json={"sku": "PEN-BLUE", "warehouse_code": "main", "quantity": 12})
    assert stock.status_code == 200
    assert stock.json()["quantity_available"] == 12
