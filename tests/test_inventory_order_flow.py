from __future__ import annotations

import pytest
from shelfwise.database import transaction
from shelfwise.exceptions import InsufficientInventoryError, ValidationError
from shelfwise.services import inventory, orders


def test_receive_reserve_and_ship_order(seeded_conn):
    with transaction(seeded_conn):
        stock = inventory.receive_stock(seeded_conn, sku="NOTEBOOK-A5", warehouse_code="main", quantity=10)
    assert stock["quantity_on_hand"] == 10
    assert stock["quantity_available"] == 10

    with transaction(seeded_conn):
        order = orders.create_order(
            seeded_conn,
            warehouse_code="main",
            customer_name="Ada Lovelace",
            lines=[{"sku": "NOTEBOOK-A5", "quantity": 3}],
        )
        reserved = orders.reserve_order(seeded_conn, order_number=order["order_number"])
    assert reserved["status"] == "reserved"

    stock = inventory.get_stock(seeded_conn, sku="NOTEBOOK-A5", warehouse_code="main")
    assert stock["quantity_on_hand"] == 10
    assert stock["quantity_reserved"] == 3
    assert stock["quantity_available"] == 7

    with transaction(seeded_conn):
        shipped = orders.ship_order(seeded_conn, order_number=order["order_number"])
    assert shipped["status"] == "shipped"

    stock = inventory.get_stock(seeded_conn, sku="NOTEBOOK-A5", warehouse_code="main")
    assert stock["quantity_on_hand"] == 7
    assert stock["quantity_reserved"] == 0
    assert stock["quantity_available"] == 7


def test_reservation_prevents_overselling(seeded_conn):
    with transaction(seeded_conn):
        inventory.receive_stock(seeded_conn, sku="USB-C-HUB", warehouse_code="main", quantity=2)
        order = orders.create_order(
            seeded_conn,
            warehouse_code="main",
            customer_name="Grace Hopper",
            lines=[{"sku": "USB-C-HUB", "quantity": 3}],
        )
        with pytest.raises(InsufficientInventoryError):
            orders.reserve_order(seeded_conn, order_number=order["order_number"])


def test_cancel_reserved_order_releases_stock(seeded_conn):
    with transaction(seeded_conn):
        inventory.receive_stock(seeded_conn, sku="NOTEBOOK-A5", warehouse_code="main", quantity=5)
        order = orders.create_order(
            seeded_conn,
            warehouse_code="main",
            customer_name="Alan Turing",
            lines=[{"sku": "NOTEBOOK-A5", "quantity": 4}],
        )
        orders.reserve_order(seeded_conn, order_number=order["order_number"])
        cancelled = orders.cancel_order(seeded_conn, order_number=order["order_number"])

    assert cancelled["status"] == "cancelled"
    stock = inventory.get_stock(seeded_conn, sku="NOTEBOOK-A5", warehouse_code="main")
    assert stock["quantity_reserved"] == 0
    assert stock["quantity_available"] == 5


def test_shipped_order_cannot_be_cancelled(seeded_conn):
    with transaction(seeded_conn):
        inventory.receive_stock(seeded_conn, sku="NOTEBOOK-A5", warehouse_code="main", quantity=5)
        order = orders.create_order(
            seeded_conn,
            warehouse_code="main",
            customer_name="Katherine Johnson",
            lines=[{"sku": "NOTEBOOK-A5", "quantity": 1}],
        )
        orders.reserve_order(seeded_conn, order_number=order["order_number"])
        orders.ship_order(seeded_conn, order_number=order["order_number"])
        with pytest.raises(ValidationError):
            orders.cancel_order(seeded_conn, order_number=order["order_number"])
