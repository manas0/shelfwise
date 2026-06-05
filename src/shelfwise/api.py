from __future__ import annotations

import sqlite3
from fastapi import Depends, FastAPI, Query
from fastapi.responses import JSONResponse
from shelfwise.config import Settings
from shelfwise.database import connect, init_db, transaction
from shelfwise.exceptions import DuplicateError, InsufficientInventoryError, NotFoundError, ShelfWiseError, ValidationError
from shelfwise.schemas import (
    AdjustStockRequest,
    DashboardMetrics,
    InventoryValuation,
    OrderCreate,
    OrderOut,
    ProductCreate,
    ProductOut,
    ReceiveStockRequest,
    ReorderItem,
    StockOut,
    WarehouseCreate,
    WarehouseOut,
)
from shelfwise.security import require_api_key
from shelfwise.services import catalog, inventory, orders, reporting


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(
        title="ShelfWise API",
        version="0.1.0",
        description="Inventory and order fulfillment API built with Python, FastAPI, and SQLite.",
    )

    def get_conn():
        conn = connect(settings.db_path)
        init_db(conn)
        try:
            yield conn
        finally:
            conn.close()

    @app.exception_handler(ShelfWiseError)
    async def shelfwise_error_handler(_, exc: ShelfWiseError):
        status_code = 400
        if isinstance(exc, NotFoundError):
            status_code = 404
        elif isinstance(exc, DuplicateError):
            status_code = 409
        elif isinstance(exc, InsufficientInventoryError):
            status_code = 409
        elif isinstance(exc, ValidationError):
            status_code = 422
        return JSONResponse(status_code=status_code, content={"detail": str(exc)})

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/products", response_model=ProductOut, dependencies=[Depends(require_api_key)])
    def create_product(payload: ProductCreate, conn: sqlite3.Connection = Depends(get_conn)):
        with transaction(conn):
            return catalog.create_product(conn, **payload.model_dump())

    @app.get("/products", response_model=list[ProductOut])
    def list_products(conn: sqlite3.Connection = Depends(get_conn)):
        return catalog.list_products(conn)

    @app.post("/warehouses", response_model=WarehouseOut, dependencies=[Depends(require_api_key)])
    def create_warehouse(payload: WarehouseCreate, conn: sqlite3.Connection = Depends(get_conn)):
        with transaction(conn):
            return catalog.create_warehouse(conn, **payload.model_dump())

    @app.get("/warehouses", response_model=list[WarehouseOut])
    def list_warehouses(conn: sqlite3.Connection = Depends(get_conn)):
        return catalog.list_warehouses(conn)

    @app.post("/inventory/receive", response_model=StockOut, dependencies=[Depends(require_api_key)])
    def receive_stock(payload: ReceiveStockRequest, conn: sqlite3.Connection = Depends(get_conn)):
        with transaction(conn):
            return inventory.receive_stock(conn, **payload.model_dump())

    @app.post("/inventory/adjust", response_model=StockOut, dependencies=[Depends(require_api_key)])
    def adjust_stock(payload: AdjustStockRequest, conn: sqlite3.Connection = Depends(get_conn)):
        with transaction(conn):
            return inventory.adjust_stock(conn, **payload.model_dump())

    @app.get("/inventory/stock", response_model=list[StockOut])
    def list_stock(conn: sqlite3.Connection = Depends(get_conn)):
        return inventory.list_stock(conn)

    @app.get("/inventory/stock/{warehouse_code}/{sku}", response_model=StockOut)
    def get_stock(warehouse_code: str, sku: str, conn: sqlite3.Connection = Depends(get_conn)):
        return inventory.get_stock(conn, sku=sku, warehouse_code=warehouse_code)

    @app.post("/orders", response_model=OrderOut, dependencies=[Depends(require_api_key)])
    def create_order(payload: OrderCreate, conn: sqlite3.Connection = Depends(get_conn)):
        with transaction(conn):
            lines = [line.model_dump() for line in payload.lines]
            return orders.create_order(
                conn,
                warehouse_code=payload.warehouse_code,
                customer_name=payload.customer_name,
                customer_email=payload.customer_email,
                lines=lines,
            )

    @app.get("/orders", response_model=list[OrderOut])
    def list_orders(status: str | None = Query(default=None), conn: sqlite3.Connection = Depends(get_conn)):
        return orders.list_orders(conn, status=status)

    @app.get("/orders/{order_number}", response_model=OrderOut)
    def get_order(order_number: str, conn: sqlite3.Connection = Depends(get_conn)):
        return orders.get_order_by_number(conn, order_number)

    @app.post("/orders/{order_number}/reserve", response_model=OrderOut, dependencies=[Depends(require_api_key)])
    def reserve_order(order_number: str, conn: sqlite3.Connection = Depends(get_conn)):
        with transaction(conn):
            return orders.reserve_order(conn, order_number=order_number)

    @app.post("/orders/{order_number}/ship", response_model=OrderOut, dependencies=[Depends(require_api_key)])
    def ship_order(order_number: str, conn: sqlite3.Connection = Depends(get_conn)):
        with transaction(conn):
            return orders.ship_order(conn, order_number=order_number)

    @app.post("/orders/{order_number}/cancel", response_model=OrderOut, dependencies=[Depends(require_api_key)])
    def cancel_order(order_number: str, conn: sqlite3.Connection = Depends(get_conn)):
        with transaction(conn):
            return orders.cancel_order(conn, order_number=order_number)

    @app.get("/reports/reorder", response_model=list[ReorderItem])
    def reorder_report(conn: sqlite3.Connection = Depends(get_conn)):
        return inventory.reorder_report(conn)

    @app.get("/reports/valuation", response_model=InventoryValuation)
    def valuation(conn: sqlite3.Connection = Depends(get_conn)):
        return reporting.inventory_valuation(conn)

    @app.get("/reports/dashboard", response_model=DashboardMetrics)
    def dashboard(conn: sqlite3.Connection = Depends(get_conn)):
        return reporting.dashboard_metrics(conn)

    return app


app = create_app()
