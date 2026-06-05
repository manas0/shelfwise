# API Overview

ShelfWise exposes a REST API for product catalog, warehouse, inventory, order, and reporting workflows.

## Health

`GET /health`

Returns `{ "status": "ok" }`.

## Products

`POST /products`

```json
{
  "sku": "NOTEBOOK-A5",
  "name": "A5 Notebook",
  "description": "Lined notebook",
  "price_cents": 799,
  "reorder_point": 20
}
```

`GET /products`

Returns active products.

## Warehouses

`POST /warehouses`

```json
{
  "code": "main",
  "name": "Main Warehouse",
  "location": "New York, NY"
}
```

`GET /warehouses`

Returns warehouses.

## Inventory

`POST /inventory/receive`

Adds stock to a product at a warehouse.

```json
{
  "sku": "NOTEBOOK-A5",
  "warehouse_code": "main",
  "quantity": 50,
  "reason": "opening balance"
}
```

`POST /inventory/adjust`

Sets the physical on-hand quantity to a corrected value.

`GET /inventory/stock`

Lists all known stock rows.

## Orders

`POST /orders`

Creates a draft order.

```json
{
  "warehouse_code": "main",
  "customer_name": "Ada Lovelace",
  "customer_email": "ada@example.com",
  "lines": [
    {"sku": "NOTEBOOK-A5", "quantity": 2}
  ]
}
```

`POST /orders/{order_number}/reserve`

Reserves stock for the order. If insufficient inventory exists, the API returns a conflict error.

`POST /orders/{order_number}/ship`

Ships a reserved order and decrements physical stock.

`POST /orders/{order_number}/cancel`

Cancels a draft or reserved order. Reserved orders release stock.

## Reports

`GET /reports/reorder`

Shows products below their reorder point.

`GET /reports/valuation`

Shows total inventory units and monetary value.

`GET /reports/dashboard`

Shows compact operational metrics.
