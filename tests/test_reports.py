from __future__ import annotations

from shelfwise.database import transaction
from shelfwise.services import inventory, reporting


def test_reorder_report_identifies_low_stock(seeded_conn):
    with transaction(seeded_conn):
        inventory.receive_stock(seeded_conn, sku="NOTEBOOK-A5", warehouse_code="main", quantity=5)
    report = inventory.reorder_report(seeded_conn)
    assert len(report) == 1
    assert report[0]["sku"] == "NOTEBOOK-A5"
    assert report[0]["suggested_reorder_quantity"] == 15


def test_inventory_valuation(seeded_conn):
    with transaction(seeded_conn):
        inventory.receive_stock(seeded_conn, sku="NOTEBOOK-A5", warehouse_code="main", quantity=2)
        inventory.receive_stock(seeded_conn, sku="USB-C-HUB", warehouse_code="main", quantity=1)
    value = reporting.inventory_valuation(seeded_conn)
    assert value["total_units_on_hand"] == 3
    assert value["total_value_cents"] == 2 * 799 + 4499
