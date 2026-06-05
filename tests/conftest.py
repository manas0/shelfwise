from __future__ import annotations

import pytest
from shelfwise.database import connect, init_db
from shelfwise.services.catalog import create_product, create_warehouse


@pytest.fixture()
def conn():
    connection = connect(":memory:")
    init_db(connection)
    yield connection
    connection.close()


@pytest.fixture()
def seeded_conn(conn):
    create_warehouse(conn, code="main", name="Main Warehouse")
    create_product(conn, sku="NOTEBOOK-A5", name="A5 Notebook", price_cents=799, reorder_point=20)
    create_product(conn, sku="USB-C-HUB", name="USB-C Hub", price_cents=4499, reorder_point=10)
    conn.commit()
    return conn
