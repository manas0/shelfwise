from __future__ import annotations

import sqlite3
from shelfwise.audit import log_event
from shelfwise.exceptions import InsufficientInventoryError, ValidationError
from shelfwise.services.catalog import get_product_by_sku, get_warehouse_by_code


def ensure_inventory_row(conn: sqlite3.Connection, product_id: int, warehouse_id: int) -> None:
    conn.execute(
        """
        INSERT OR IGNORE INTO inventory(product_id, warehouse_id, quantity_on_hand, quantity_reserved)
        VALUES (?, ?, 0, 0)
        """,
        (product_id, warehouse_id),
    )


def get_stock(conn: sqlite3.Connection, *, sku: str, warehouse_code: str) -> dict:
    product = get_product_by_sku(conn, sku)
    warehouse = get_warehouse_by_code(conn, warehouse_code)
    ensure_inventory_row(conn, product["id"], warehouse["id"])
    row = conn.execute(
        """
        SELECT
            p.sku,
            p.name AS product_name,
            w.code AS warehouse_code,
            w.name AS warehouse_name,
            i.quantity_on_hand,
            i.quantity_reserved,
            i.quantity_on_hand - i.quantity_reserved AS quantity_available
        FROM inventory i
        JOIN products p ON p.id = i.product_id
        JOIN warehouses w ON w.id = i.warehouse_id
        WHERE p.id = ? AND w.id = ?
        """,
        (product["id"], warehouse["id"]),
    ).fetchone()
    return row


def list_stock(conn: sqlite3.Connection) -> list[dict]:
    return conn.execute(
        """
        SELECT
            p.sku,
            p.name AS product_name,
            w.code AS warehouse_code,
            w.name AS warehouse_name,
            i.quantity_on_hand,
            i.quantity_reserved,
            i.quantity_on_hand - i.quantity_reserved AS quantity_available
        FROM inventory i
        JOIN products p ON p.id = i.product_id
        JOIN warehouses w ON w.id = i.warehouse_id
        ORDER BY p.sku, w.code
        """
    ).fetchall()


def receive_stock(
    conn: sqlite3.Connection,
    *,
    sku: str,
    warehouse_code: str,
    quantity: int,
    reason: str = "",
    actor: str = "system",
) -> dict:
    if quantity <= 0:
        raise ValidationError("Received quantity must be positive.")
    product = get_product_by_sku(conn, sku)
    warehouse = get_warehouse_by_code(conn, warehouse_code)
    ensure_inventory_row(conn, product["id"], warehouse["id"])

    conn.execute(
        """
        UPDATE inventory
        SET quantity_on_hand = quantity_on_hand + ?, updated_at = CURRENT_TIMESTAMP
        WHERE product_id = ? AND warehouse_id = ?
        """,
        (quantity, product["id"], warehouse["id"]),
    )
    _movement(conn, product["id"], warehouse["id"], "receive", quantity, reason, "", actor)
    stock = get_stock(conn, sku=sku, warehouse_code=warehouse_code)
    log_event(conn, action="inventory.received", entity_type="product", entity_id=product["id"], payload=stock, actor=actor)
    return stock


def adjust_stock(
    conn: sqlite3.Connection,
    *,
    sku: str,
    warehouse_code: str,
    new_quantity_on_hand: int,
    reason: str = "manual adjustment",
    actor: str = "system",
) -> dict:
    if new_quantity_on_hand < 0:
        raise ValidationError("New quantity cannot be negative.")
    product = get_product_by_sku(conn, sku)
    warehouse = get_warehouse_by_code(conn, warehouse_code)
    ensure_inventory_row(conn, product["id"], warehouse["id"])
    current = get_stock(conn, sku=sku, warehouse_code=warehouse_code)
    if new_quantity_on_hand < current["quantity_reserved"]:
        raise ValidationError("New on-hand quantity cannot be lower than reserved quantity.")
    delta = new_quantity_on_hand - current["quantity_on_hand"]

    conn.execute(
        """
        UPDATE inventory
        SET quantity_on_hand = ?, updated_at = CURRENT_TIMESTAMP
        WHERE product_id = ? AND warehouse_id = ?
        """,
        (new_quantity_on_hand, product["id"], warehouse["id"]),
    )
    _movement(conn, product["id"], warehouse["id"], "adjust", delta, reason, "", actor)
    stock = get_stock(conn, sku=sku, warehouse_code=warehouse_code)
    log_event(conn, action="inventory.adjusted", entity_type="product", entity_id=product["id"], payload=stock, actor=actor)
    return stock


def reserve_units(
    conn: sqlite3.Connection,
    *,
    product_id: int,
    warehouse_id: int,
    quantity: int,
    reference: str,
    actor: str = "system",
) -> None:
    if quantity <= 0:
        raise ValidationError("Reservation quantity must be positive.")
    ensure_inventory_row(conn, product_id, warehouse_id)
    row = conn.execute(
        "SELECT quantity_on_hand, quantity_reserved FROM inventory WHERE product_id = ? AND warehouse_id = ?",
        (product_id, warehouse_id),
    ).fetchone()
    available = row["quantity_on_hand"] - row["quantity_reserved"]
    if available < quantity:
        raise InsufficientInventoryError(f"Only {available} units are available; cannot reserve {quantity}.")

    conn.execute(
        """
        UPDATE inventory
        SET quantity_reserved = quantity_reserved + ?, updated_at = CURRENT_TIMESTAMP
        WHERE product_id = ? AND warehouse_id = ?
        """,
        (quantity, product_id, warehouse_id),
    )
    _movement(conn, product_id, warehouse_id, "reserve", quantity, "order reservation", reference, actor)


def release_units(
    conn: sqlite3.Connection,
    *,
    product_id: int,
    warehouse_id: int,
    quantity: int,
    reference: str,
    actor: str = "system",
) -> None:
    if quantity <= 0:
        raise ValidationError("Release quantity must be positive.")
    row = conn.execute(
        "SELECT quantity_reserved FROM inventory WHERE product_id = ? AND warehouse_id = ?",
        (product_id, warehouse_id),
    ).fetchone()
    if row is None or row["quantity_reserved"] < quantity:
        raise ValidationError("Cannot release more units than are reserved.")
    conn.execute(
        """
        UPDATE inventory
        SET quantity_reserved = quantity_reserved - ?, updated_at = CURRENT_TIMESTAMP
        WHERE product_id = ? AND warehouse_id = ?
        """,
        (quantity, product_id, warehouse_id),
    )
    _movement(conn, product_id, warehouse_id, "release", quantity, "order cancelled", reference, actor)


def ship_reserved_units(
    conn: sqlite3.Connection,
    *,
    product_id: int,
    warehouse_id: int,
    quantity: int,
    reference: str,
    actor: str = "system",
) -> None:
    if quantity <= 0:
        raise ValidationError("Ship quantity must be positive.")
    row = conn.execute(
        "SELECT quantity_on_hand, quantity_reserved FROM inventory WHERE product_id = ? AND warehouse_id = ?",
        (product_id, warehouse_id),
    ).fetchone()
    if row is None or row["quantity_reserved"] < quantity:
        raise ValidationError("Cannot ship units that were not reserved.")
    conn.execute(
        """
        UPDATE inventory
        SET quantity_on_hand = quantity_on_hand - ?,
            quantity_reserved = quantity_reserved - ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE product_id = ? AND warehouse_id = ?
        """,
        (quantity, quantity, product_id, warehouse_id),
    )
    _movement(conn, product_id, warehouse_id, "ship", -quantity, "order shipped", reference, actor)


def reorder_report(conn: sqlite3.Connection) -> list[dict]:
    return conn.execute(
        """
        SELECT
            p.sku,
            p.name AS product_name,
            w.code AS warehouse_code,
            i.quantity_on_hand,
            i.quantity_reserved,
            i.quantity_on_hand - i.quantity_reserved AS quantity_available,
            p.reorder_point,
            CASE
                WHEN (i.quantity_on_hand - i.quantity_reserved) < p.reorder_point
                THEN p.reorder_point - (i.quantity_on_hand - i.quantity_reserved)
                ELSE 0
            END AS suggested_reorder_quantity
        FROM inventory i
        JOIN products p ON p.id = i.product_id
        JOIN warehouses w ON w.id = i.warehouse_id
        WHERE p.active = 1 AND (i.quantity_on_hand - i.quantity_reserved) < p.reorder_point
        ORDER BY suggested_reorder_quantity DESC, p.sku
        """
    ).fetchall()


def _movement(
    conn: sqlite3.Connection,
    product_id: int,
    warehouse_id: int,
    movement_type: str,
    quantity: int,
    reason: str,
    reference: str,
    actor: str,
) -> None:
    conn.execute(
        """
        INSERT INTO stock_movements(product_id, warehouse_id, movement_type, quantity, reason, reference, actor)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (product_id, warehouse_id, movement_type, quantity, reason, reference, actor),
    )
