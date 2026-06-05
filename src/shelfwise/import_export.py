from __future__ import annotations

import csv
import sqlite3
from pathlib import Path
from shelfwise.services.catalog import create_product


def import_products_csv(conn: sqlite3.Connection, csv_path: str | Path, *, actor: str = "importer") -> int:
    count = 0
    with Path(csv_path).open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        required = {"sku", "name", "price_cents"}
        if not required.issubset(reader.fieldnames or []):
            missing = required - set(reader.fieldnames or [])
            raise ValueError(f"Missing required CSV columns: {', '.join(sorted(missing))}")
        for row in reader:
            create_product(
                conn,
                sku=row["sku"],
                name=row["name"],
                description=row.get("description", ""),
                price_cents=int(row["price_cents"]),
                reorder_point=int(row.get("reorder_point") or 0),
                actor=actor,
            )
            count += 1
    return count


def export_stock_csv(conn: sqlite3.Connection, csv_path: str | Path) -> int:
    rows = conn.execute(
        """
        SELECT p.sku, p.name, w.code AS warehouse_code, i.quantity_on_hand, i.quantity_reserved,
               i.quantity_on_hand - i.quantity_reserved AS quantity_available
        FROM inventory i
        JOIN products p ON p.id = i.product_id
        JOIN warehouses w ON w.id = i.warehouse_id
        ORDER BY p.sku, w.code
        """
    ).fetchall()
    fieldnames = ["sku", "name", "warehouse_code", "quantity_on_hand", "quantity_reserved", "quantity_available"]
    with Path(csv_path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)
