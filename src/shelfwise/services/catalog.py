from __future__ import annotations

import sqlite3
from shelfwise.audit import log_event
from shelfwise.exceptions import DuplicateError, NotFoundError, ValidationError


def _normalize_code(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValidationError("Code cannot be empty.")
    return value.upper()


def create_product(
    conn: sqlite3.Connection,
    *,
    sku: str,
    name: str,
    description: str = "",
    price_cents: int,
    reorder_point: int = 0,
    actor: str = "system",
) -> dict:
    sku = _normalize_code(sku)
    name = name.strip()
    if not name:
        raise ValidationError("Product name cannot be empty.")
    if price_cents < 0:
        raise ValidationError("price_cents must be non-negative.")
    if reorder_point < 0:
        raise ValidationError("reorder_point must be non-negative.")

    try:
        cur = conn.execute(
            """
            INSERT INTO products(sku, name, description, price_cents, reorder_point)
            VALUES (?, ?, ?, ?, ?)
            """,
            (sku, name, description.strip(), price_cents, reorder_point),
        )
    except sqlite3.IntegrityError as exc:
        raise DuplicateError(f"Product with SKU {sku} already exists.") from exc

    product = get_product_by_id(conn, cur.lastrowid)
    log_event(conn, action="product.created", entity_type="product", entity_id=product["id"], payload=product, actor=actor)
    return product


def list_products(conn: sqlite3.Connection, *, active_only: bool = True) -> list[dict]:
    query = "SELECT * FROM products"
    if active_only:
        query += " WHERE active = 1"
    query += " ORDER BY sku"
    rows = conn.execute(query).fetchall()
    return [{**row, "active": bool(row["active"])} for row in rows]


def get_product_by_sku(conn: sqlite3.Connection, sku: str) -> dict:
    row = conn.execute("SELECT * FROM products WHERE sku = ?", (_normalize_code(sku),)).fetchone()
    if row is None:
        raise NotFoundError(f"Product {sku} was not found.")
    return {**row, "active": bool(row["active"])}


def get_product_by_id(conn: sqlite3.Connection, product_id: int) -> dict:
    row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"Product id {product_id} was not found.")
    return {**row, "active": bool(row["active"])}


def create_warehouse(
    conn: sqlite3.Connection,
    *,
    code: str,
    name: str,
    location: str = "",
    actor: str = "system",
) -> dict:
    code = code.strip().lower()
    if not code:
        raise ValidationError("Warehouse code cannot be empty.")
    name = name.strip()
    if not name:
        raise ValidationError("Warehouse name cannot be empty.")

    try:
        cur = conn.execute(
            "INSERT INTO warehouses(code, name, location) VALUES (?, ?, ?)",
            (code, name, location.strip()),
        )
    except sqlite3.IntegrityError as exc:
        raise DuplicateError(f"Warehouse with code {code} already exists.") from exc

    warehouse = get_warehouse_by_id(conn, cur.lastrowid)
    log_event(conn, action="warehouse.created", entity_type="warehouse", entity_id=warehouse["id"], payload=warehouse, actor=actor)
    return warehouse


def list_warehouses(conn: sqlite3.Connection) -> list[dict]:
    return conn.execute("SELECT * FROM warehouses ORDER BY code").fetchall()


def get_warehouse_by_code(conn: sqlite3.Connection, code: str) -> dict:
    row = conn.execute("SELECT * FROM warehouses WHERE code = ?", (code.strip().lower(),)).fetchone()
    if row is None:
        raise NotFoundError(f"Warehouse {code} was not found.")
    return row


def get_warehouse_by_id(conn: sqlite3.Connection, warehouse_id: int) -> dict:
    row = conn.execute("SELECT * FROM warehouses WHERE id = ?", (warehouse_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"Warehouse id {warehouse_id} was not found.")
    return row
