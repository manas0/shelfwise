from __future__ import annotations

from shelfwise.database import connect, init_db, transaction
from shelfwise.services.catalog import create_product, create_warehouse
from shelfwise.services.inventory import receive_stock, get_stock
from shelfwise.services.orders import create_order, reserve_order, ship_order


def main() -> None:
    conn = connect(":memory:")
    init_db(conn)

    with transaction(conn):
        create_warehouse(conn, code="main", name="Main Warehouse")
        create_product(conn, sku="NOTEBOOK-A5", name="A5 Notebook", price_cents=799, reorder_point=20)
        receive_stock(conn, sku="NOTEBOOK-A5", warehouse_code="main", quantity=50)
        order = create_order(
            conn,
            warehouse_code="main",
            customer_name="Ada Lovelace",
            lines=[{"sku": "NOTEBOOK-A5", "quantity": 2}],
        )
        reserve_order(conn, order_number=order["order_number"])
        ship_order(conn, order_number=order["order_number"])

    print(get_stock(conn, sku="NOTEBOOK-A5", warehouse_code="main"))


if __name__ == "__main__":
    main()
