from __future__ import annotations

from pathlib import Path
import sqlite3
import typer
import uvicorn
from shelfwise.config import Settings
from shelfwise.database import connect, init_db, transaction
from shelfwise.formatting import cents_to_dollars, print_table
from shelfwise.import_export import export_stock_csv, import_products_csv
from shelfwise.seed import seed_demo_data
from shelfwise.services import catalog, inventory, orders, reporting

app = typer.Typer(help="ShelfWise inventory and fulfillment CLI")
product_app = typer.Typer(help="Product catalog commands")
warehouse_app = typer.Typer(help="Warehouse commands")
stock_app = typer.Typer(help="Inventory commands")
order_app = typer.Typer(help="Order lifecycle commands")
report_app = typer.Typer(help="Reports")

app.add_typer(product_app, name="product")
app.add_typer(warehouse_app, name="warehouse")
app.add_typer(stock_app, name="stock")
app.add_typer(order_app, name="order")
app.add_typer(report_app, name="report")


def _conn(db: str) -> sqlite3.Connection:
    conn = connect(db)
    init_db(conn)
    return conn


@app.command()
def init(db: str = typer.Option("shelfwise.db", help="SQLite database path")) -> None:
    conn = _conn(db)
    conn.close()
    typer.echo(f"Initialized database at {db}")


@app.command()
def seed(db: str = typer.Option("shelfwise.db", help="SQLite database path")) -> None:
    conn = _conn(db)
    seed_demo_data(conn)
    conn.close()
    typer.echo("Seed data inserted.")


@app.command()
def serve(
    db: str = typer.Option("shelfwise.db", help="SQLite database path"),
    host: str = "127.0.0.1",
    port: int = 8000,
) -> None:
    import os
    os.environ["SHELFWISE_DB"] = db
    uvicorn.run("shelfwise.api:app", host=host, port=port, reload=False)


@product_app.command("add")
def product_add(
    sku: str,
    name: str,
    price_cents: int,
    description: str = "",
    reorder_point: int = 0,
    db: str = typer.Option("shelfwise.db"),
) -> None:
    conn = _conn(db)
    with transaction(conn):
        product = catalog.create_product(conn, sku=sku, name=name, description=description, price_cents=price_cents, reorder_point=reorder_point, actor="cli")
    conn.close()
    typer.echo(f"Created product {product['sku']} ({product['name']}).")


@product_app.command("list")
def product_list(db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    rows = catalog.list_products(conn)
    conn.close()
    for row in rows:
        row["price"] = cents_to_dollars(row["price_cents"])
    print_table(rows, ["sku", "name", "price", "reorder_point"])


@product_app.command("import")
def product_import(csv_path: Path, db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    with transaction(conn):
        count = import_products_csv(conn, csv_path)
    conn.close()
    typer.echo(f"Imported {count} products.")


@warehouse_app.command("add")
def warehouse_add(code: str, name: str, location: str = "", db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    with transaction(conn):
        warehouse = catalog.create_warehouse(conn, code=code, name=name, location=location, actor="cli")
    conn.close()
    typer.echo(f"Created warehouse {warehouse['code']}.")


@warehouse_app.command("list")
def warehouse_list(db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    rows = catalog.list_warehouses(conn)
    conn.close()
    print_table(rows, ["code", "name", "location"])


@stock_app.command("receive")
def stock_receive(
    sku: str,
    warehouse: str,
    quantity: int,
    reason: str = "",
    db: str = typer.Option("shelfwise.db"),
) -> None:
    conn = _conn(db)
    with transaction(conn):
        stock = inventory.receive_stock(conn, sku=sku, warehouse_code=warehouse, quantity=quantity, reason=reason, actor="cli")
    conn.close()
    typer.echo(f"{stock['sku']} now has {stock['quantity_available']} available units in {stock['warehouse_code']}.")


@stock_app.command("adjust")
def stock_adjust(
    sku: str,
    warehouse: str,
    new_quantity_on_hand: int,
    reason: str = "manual adjustment",
    db: str = typer.Option("shelfwise.db"),
) -> None:
    conn = _conn(db)
    with transaction(conn):
        stock = inventory.adjust_stock(conn, sku=sku, warehouse_code=warehouse, new_quantity_on_hand=new_quantity_on_hand, reason=reason, actor="cli")
    conn.close()
    typer.echo(f"{stock['sku']} now has {stock['quantity_on_hand']} on hand in {stock['warehouse_code']}.")


@stock_app.command("list")
def stock_list(db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    rows = inventory.list_stock(conn)
    conn.close()
    print_table(rows, ["sku", "warehouse_code", "quantity_on_hand", "quantity_reserved", "quantity_available"])


@stock_app.command("export")
def stock_export(csv_path: Path, db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    count = export_stock_csv(conn, csv_path)
    conn.close()
    typer.echo(f"Exported {count} inventory rows to {csv_path}.")


@order_app.command("create")
def order_create(
    warehouse: str,
    customer: str,
    email: str = "",
    line: list[str] = typer.Option(..., help="Order line in SKU:QTY format; may be repeated"),
    db: str = typer.Option("shelfwise.db"),
) -> None:
    parsed_lines = []
    for item in line:
        sku, qty = item.split(":", maxsplit=1)
        parsed_lines.append({"sku": sku, "quantity": int(qty)})
    conn = _conn(db)
    with transaction(conn):
        order = orders.create_order(conn, warehouse_code=warehouse, customer_name=customer, customer_email=email, lines=parsed_lines, actor="cli")
    conn.close()
    typer.echo(f"Created order {order['order_number']} totaling {cents_to_dollars(order['total_cents'])}.")


@order_app.command("reserve")
def order_reserve(order_number: str, db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    with transaction(conn):
        order = orders.reserve_order(conn, order_number=order_number, actor="cli")
    conn.close()
    typer.echo(f"Reserved {order['order_number']}.")


@order_app.command("ship")
def order_ship(order_number: str, db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    with transaction(conn):
        order = orders.ship_order(conn, order_number=order_number, actor="cli")
    conn.close()
    typer.echo(f"Shipped {order['order_number']}.")


@order_app.command("cancel")
def order_cancel(order_number: str, db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    with transaction(conn):
        order = orders.cancel_order(conn, order_number=order_number, actor="cli")
    conn.close()
    typer.echo(f"Cancelled {order['order_number']}.")


@order_app.command("list")
def order_list(status: str | None = None, db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    rows = orders.list_orders(conn, status=status)
    conn.close()
    slim = [{"order_number": row["order_number"], "customer_name": row["customer_name"], "status": row["status"], "total": cents_to_dollars(row["total_cents"])} for row in rows]
    print_table(slim, ["order_number", "customer_name", "status", "total"])


@report_app.command("reorder")
def report_reorder(db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    rows = inventory.reorder_report(conn)
    conn.close()
    print_table(rows, ["sku", "warehouse_code", "quantity_available", "reorder_point", "suggested_reorder_quantity"])


@report_app.command("valuation")
def report_valuation(db: str = typer.Option("shelfwise.db")) -> None:
    conn = _conn(db)
    data = reporting.inventory_valuation(conn)
    conn.close()
    typer.echo(f"Units on hand: {data['total_units_on_hand']}")
    typer.echo(f"Reserved units: {data['total_reserved_units']}")
    typer.echo(f"Inventory value: {cents_to_dollars(data['total_value_cents'])}")


if __name__ == "__main__":
    app()
