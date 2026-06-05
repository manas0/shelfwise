from __future__ import annotations

import sqlite3


def inventory_valuation(conn: sqlite3.Connection) -> dict:
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(i.quantity_on_hand), 0) AS total_units_on_hand,
            COALESCE(SUM(i.quantity_reserved), 0) AS total_reserved_units,
            COALESCE(SUM(i.quantity_on_hand * p.price_cents), 0) AS total_value_cents
        FROM inventory i
        JOIN products p ON p.id = i.product_id
        WHERE p.active = 1
        """
    ).fetchone()
    return row


def dashboard_metrics(conn: sqlite3.Connection) -> dict:
    valuation = inventory_valuation(conn)
    counts = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM products WHERE active = 1) AS products,
            (SELECT COUNT(*) FROM warehouses) AS warehouses,
            (SELECT COUNT(*) FROM orders WHERE status IN ('draft', 'reserved')) AS open_orders,
            (SELECT COUNT(*) FROM orders WHERE status = 'shipped') AS shipped_orders
        """
    ).fetchone()
    return {
        **counts,
        "total_units_on_hand": valuation["total_units_on_hand"],
        "total_inventory_value_cents": valuation["total_value_cents"],
    }


def movement_history(conn: sqlite3.Connection, *, sku: str | None = None, limit: int = 50) -> list[dict]:
    if sku:
        return conn.execute(
            """
            SELECT sm.*, p.sku, w.code AS warehouse_code
            FROM stock_movements sm
            JOIN products p ON p.id = sm.product_id
            JOIN warehouses w ON w.id = sm.warehouse_id
            WHERE p.sku = ?
            ORDER BY sm.created_at DESC, sm.id DESC
            LIMIT ?
            """,
            (sku.upper(), limit),
        ).fetchall()
    return conn.execute(
        """
        SELECT sm.*, p.sku, w.code AS warehouse_code
        FROM stock_movements sm
        JOIN products p ON p.id = sm.product_id
        JOIN warehouses w ON w.id = sm.warehouse_id
        ORDER BY sm.created_at DESC, sm.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
