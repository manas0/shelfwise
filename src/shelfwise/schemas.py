from __future__ import annotations

from pydantic import BaseModel, Field, ConfigDict
from typing import Literal


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    price_cents: int = Field(ge=0)
    reorder_point: int = Field(default=0, ge=0)


class ProductOut(ProductCreate):
    id: int
    active: bool
    created_at: str


class WarehouseCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    location: str = ""


class WarehouseOut(WarehouseCreate):
    id: int
    created_at: str


class ReceiveStockRequest(BaseModel):
    sku: str
    warehouse_code: str
    quantity: int = Field(gt=0)
    reason: str = ""
    actor: str = "system"


class AdjustStockRequest(BaseModel):
    sku: str
    warehouse_code: str
    new_quantity_on_hand: int = Field(ge=0)
    reason: str = "manual adjustment"
    actor: str = "system"


class StockOut(BaseModel):
    sku: str
    product_name: str
    warehouse_code: str
    warehouse_name: str
    quantity_on_hand: int
    quantity_reserved: int
    quantity_available: int


class OrderLineIn(BaseModel):
    sku: str
    quantity: int = Field(gt=0)


class OrderCreate(BaseModel):
    warehouse_code: str
    customer_name: str = Field(min_length=1)
    customer_email: str = ""
    lines: list[OrderLineIn] = Field(min_length=1)


class OrderLineOut(BaseModel):
    sku: str
    product_name: str
    quantity: int
    unit_price_cents: int
    line_total_cents: int


class OrderOut(BaseModel):
    id: int
    order_number: str
    warehouse_code: str
    customer_name: str
    customer_email: str
    status: Literal["draft", "reserved", "shipped", "cancelled"]
    total_cents: int
    created_at: str
    updated_at: str
    lines: list[OrderLineOut]


class ReorderItem(BaseModel):
    sku: str
    product_name: str
    warehouse_code: str
    quantity_on_hand: int
    quantity_reserved: int
    quantity_available: int
    reorder_point: int
    suggested_reorder_quantity: int


class InventoryValuation(BaseModel):
    total_units_on_hand: int
    total_reserved_units: int
    total_value_cents: int


class DashboardMetrics(BaseModel):
    products: int
    warehouses: int
    open_orders: int
    shipped_orders: int
    total_units_on_hand: int
    total_inventory_value_cents: int
