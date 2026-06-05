from __future__ import annotations

import sqlite3
from shelfwise.database import transaction
from shelfwise.exceptions import DuplicateError
from shelfwise.services.catalog import create_product, create_warehouse
from shelfwise.services.inventory import receive_stock


def seed_demo_data(conn: sqlite3.Connection) -> None:
    with transaction(conn):
        for warehouse in [
            {"code": "main", "name": "Main Warehouse", "location": "New York, NY"},
            {"code": "pop-up", "name": "Pop-up Store", "location": "Brooklyn, NY"},
        ]:
            try:
                create_warehouse(conn, **warehouse, actor="seed")
            except DuplicateError:
                pass

        products = [
            {"sku": "NOTEBOOK-A5", "name": "A5 Notebook", "description": "Lined notebook", "price_cents": 799, "reorder_point": 20},
            {"sku": "LAPTOP-STAND", "name": "Aluminum Laptop Stand", "description": "Portable stand", "price_cents": 2999, "reorder_point": 10},
            {"sku": "USB-C-HUB", "name": "USB-C Hub", "description": "7-in-1 USB-C adapter", "price_cents": 4499, "reorder_point": 12},
            {"sku": "DESK-LAMP", "name": "LED Desk Lamp", "description": "Dimmable LED lamp", "price_cents": 2599, "reorder_point": 8},
        ]
        for product in products:
            try:
                create_product(conn, **product, actor="seed")
            except DuplicateError:
                pass

        for sku, qty in [("NOTEBOOK-A5", 50), ("LAPTOP-STAND", 12), ("USB-C-HUB", 18), ("DESK-LAMP", 5)]:
            try:
                receive_stock(conn, sku=sku, warehouse_code="main", quantity=qty, reason="seed stock", actor="seed")
            except Exception:
                # Seed is intentionally idempotent enough for demo usage; duplicate stock additions are avoided by users creating fresh DBs.
                pass
