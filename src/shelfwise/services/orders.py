from __future__ import annotations

import sqlite3
from shelfwise.audit import log_event
from shelfwise.exceptions import NotFoundError, ValidationError
from shelfwise.services.catalog import get_product_by_sku, get_warehouse_by_code
from shelfwise.services.inventory import reserve_units, release_units, ship_reserved_units


def _next_order_number(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT COUNT(*) AS count FROM orders").fetchone()
    return f"ORD-{row['count'] + 1:06d}"


def create_order(
    conn: sqlite3.Connection,
    *,
    warehouse_code: str,
    customer_name: str,
    customer_email: str = "",
    lines: list[dict],
    actor: str = "system",
) -> dict:
    if not lines:
        raise ValidationError("Order must contain at least one line.")
    warehouse = get_warehouse_by_code(conn, warehouse_code)
    customer_name = customer_name.strip()
    if not customer_name:
        raise ValidationError("Customer name cannot be empty.")

    order_number = _next_order_number(conn)
    cur = conn.execute(
        """
        INSERT INTO orders(order_number, warehouse_id, customer_name, customer_email)
        VALUES (?, ?, ?, ?)
        """,
        (order_number, warehouse["id"], customer_name, customer_email.strip()),
    )
    order_id = cur.lastrowid

    for line in lines:
        product = get_product_by_sku(conn, line["sku"])
        quantity = int(line["quantity"])
        if quantity <= 0:
            raise ValidationError("Line quantities must be positive.")
        conn.execute(
            """
            INSERT INTO order_lines(order_id, product_id, quantity, unit_price_cents)
            VALUES (?, ?, ?, ?)
            """,
            (order_id, product["id"], quantity, product["price_cents"]),
        )

    order = get_order_by_id(conn, order_id)
    log_event(conn, action="order.created", entity_type="order", entity_id=order_id, payload=order, actor=actor)
    return order


def get_order_by_id(conn: sqlite3.Connection, order_id: int) -> dict:
    header = conn.execute(
        """
        SELECT o.*, w.code AS warehouse_code
        FROM orders o
        JOIN warehouses w ON w.id = o.warehouse_id
        WHERE o.id = ?
        """,
        (order_id,),
    ).fetchone()
    if header is None:
        raise NotFoundError(f"Order id {order_id} was not found.")
    return _hydrate_order(conn, header)


def get_order_by_number(conn: sqlite3.Connection, order_number: str) -> dict:
    header = conn.execute(
        """
        SELECT o.*, w.code AS warehouse_code
        FROM orders o
        JOIN warehouses w ON w.id = o.warehouse_id
        WHERE o.order_number = ?
        """,
        (order_number,),
    ).fetchone()
    if header is None:
        raise NotFoundError(f"Order {order_number} was not found.")
    return _hydrate_order(conn, header)


def list_orders(conn: sqlite3.Connection, *, status: str | None = None) -> list[dict]:
    if status:
        rows = conn.execute(
            """
            SELECT o.*, w.code AS warehouse_code
            FROM orders o JOIN warehouses w ON w.id = o.warehouse_id
            WHERE o.status = ?
            ORDER BY o.created_at DESC, o.id DESC
            """,
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT o.*, w.code AS warehouse_code
            FROM orders o JOIN warehouses w ON w.id = o.warehouse_id
            ORDER BY o.created_at DESC, o.id DESC
            """
        ).fetchall()
    return [_hydrate_order(conn, row) for row in rows]


def reserve_order(conn: sqlite3.Connection, *, order_number: str, actor: str = "system") -> dict:
    order = get_order_by_number(conn, order_number)
    if order["status"] != "draft":
        raise ValidationError("Only draft orders can be reserved.")

    warehouse_id = _warehouse_id(conn, order["warehouse_code"])
    for line in order["lines"]:
        product = get_product_by_sku(conn, line["sku"])
        reserve_units(
            conn,
            product_id=product["id"],
            warehouse_id=warehouse_id,
            quantity=line["quantity"],
            reference=order["order_number"],
            actor=actor,
        )

    conn.execute(
        "UPDATE orders SET status = 'reserved', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (order["id"],),
    )
    updated = get_order_by_id(conn, order["id"])
    log_event(conn, action="order.reserved", entity_type="order", entity_id=order["id"], payload=updated, actor=actor)
    return updated


def cancel_order(conn: sqlite3.Connection, *, order_number: str, actor: str = "system") -> dict:
    order = get_order_by_number(conn, order_number)
    if order["status"] == "shipped":
        raise ValidationError("Shipped orders cannot be cancelled.")
    if order["status"] == "cancelled":
        return order

    warehouse_id = _warehouse_id(conn, order["warehouse_code"])
    if order["status"] == "reserved":
        for line in order["lines"]:
            product = get_product_by_sku(conn, line["sku"])
            release_units(
                conn,
                product_id=product["id"],
                warehouse_id=warehouse_id,
                quantity=line["quantity"],
                reference=order["order_number"],
                actor=actor,
            )

    conn.execute(
        "UPDATE orders SET status = 'cancelled', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (order["id"],),
    )
    updated = get_order_by_id(conn, order["id"])
    log_event(conn, action="order.cancelled", entity_type="order", entity_id=order["id"], payload=updated, actor=actor)
    return updated


def ship_order(conn: sqlite3.Connection, *, order_number: str, actor: str = "system") -> dict:
    order = get_order_by_number(conn, order_number)
    if order["status"] != "reserved":
        raise ValidationError("Only reserved orders can be shipped.")

    warehouse_id = _warehouse_id(conn, order["warehouse_code"])
    for line in order["lines"]:
        product = get_product_by_sku(conn, line["sku"])
        ship_reserved_units(
            conn,
            product_id=product["id"],
            warehouse_id=warehouse_id,
            quantity=line["quantity"],
            reference=order["order_number"],
            actor=actor,
        )

    conn.execute(
        "UPDATE orders SET status = 'shipped', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (order["id"],),
    )
    updated = get_order_by_id(conn, order["id"])
    log_event(conn, action="order.shipped", entity_type="order", entity_id=order["id"], payload=updated, actor=actor)
    return updated


def _hydrate_order(conn: sqlite3.Connection, header: dict) -> dict:
    rows = conn.execute(
        """
        SELECT
            p.sku,
            p.name AS product_name,
            ol.quantity,
            ol.unit_price_cents,
            ol.quantity * ol.unit_price_cents AS line_total_cents
        FROM order_lines ol
        JOIN products p ON p.id = ol.product_id
        WHERE ol.order_id = ?
        ORDER BY ol.id
        """,
        (header["id"],),
    ).fetchall()
    total = sum(line["line_total_cents"] for line in rows)
    return {
        "id": header["id"],
        "order_number": header["order_number"],
        "warehouse_code": header["warehouse_code"],
        "customer_name": header["customer_name"],
        "customer_email": header["customer_email"],
        "status": header["status"],
        "total_cents": total,
        "created_at": header["created_at"],
        "updated_at": header["updated_at"],
        "lines": rows,
    }


def _warehouse_id(conn: sqlite3.Connection, warehouse_code: str) -> int:
    return conn.execute("SELECT id FROM warehouses WHERE code = ?", (warehouse_code,)).fetchone()["id"]
