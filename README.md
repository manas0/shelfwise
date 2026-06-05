# ShelfWise

ShelfWise is a realistic Python backend for small-business inventory and order fulfillment. It models products, warehouses, stock movements, customer orders, reservations, shipping, audit logs, and reorder reports using a clean service-oriented architecture.

## Why this project is useful

Small shops and campus organizations often track inventory in spreadsheets. ShelfWise turns that workflow into a structured application:

- Track products and warehouses.
- Receive, adjust, reserve, and ship stock.
- Prevent overselling through reservation checks.
- Maintain an auditable stock movement history.
- Create customer orders and move them through a fulfillment lifecycle.
- Generate reorder reports and inventory valuation.
- Use either a REST API or command-line interface.

## Features

- FastAPI REST API with Pydantic validation.
- Typer-based command-line app.
- SQLite database with schema initialization.
- Domain services separated from API and CLI layers.
- Business logic for inventory reservations and shipping.
- CSV import and export utilities.
- Reorder and valuation reports.
- Audit logging for important actions.
- Unit tests for service logic and API endpoints.
- GitHub Actions CI workflow.
- Example seed data and API request examples.

## Project structure

```text
shelfwise/
├── src/shelfwise/
│   ├── api.py                 # FastAPI app and endpoints
│   ├── cli.py                 # Command-line interface
│   ├── config.py              # App settings
│   ├── database.py            # SQLite connection and schema setup
│   ├── exceptions.py          # Domain-specific exceptions
│   ├── schemas.py             # Pydantic request/response models
│   ├── security.py            # Simple API-key dependency
│   ├── import_export.py       # CSV utilities
│   ├── services/
│   │   ├── catalog.py         # Product and warehouse operations
│   │   ├── inventory.py       # Stock movement and reports
│   │   ├── orders.py          # Order lifecycle
│   │   └── reporting.py       # Valuation and dashboard metrics
│   └── sql/
│       └── schema.sql         # Database schema
├── tests/
├── examples/
├── docs/
└── .github/workflows/ci.yml
```

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

shelfwise init --db shelfwise.db
shelfwise seed --db shelfwise.db
shelfwise product list --db shelfwise.db
shelfwise stock receive --db shelfwise.db --sku LAPTOP-STAND --warehouse main --quantity 10 --reason "initial stock"
shelfwise report reorder --db shelfwise.db
```

## Run the API

```bash
shelfwise serve --db shelfwise.db --host 127.0.0.1 --port 8000
```

Then open:

```text
http://127.0.0.1:8000/docs
```

## Example API flow

```bash
curl -X POST http://127.0.0.1:8000/products \
  -H "Content-Type: application/json" \
  -d '{"sku":"NOTEBOOK-A5","name":"A5 Notebook","price_cents":799,"reorder_point":20}'

curl -X POST http://127.0.0.1:8000/warehouses \
  -H "Content-Type: application/json" \
  -d '{"code":"main","name":"Main Warehouse"}'

curl -X POST http://127.0.0.1:8000/inventory/receive \
  -H "Content-Type: application/json" \
  -d '{"sku":"NOTEBOOK-A5","warehouse_code":"main","quantity":50,"reason":"opening balance"}'
```

## Example CLI order flow

```bash
shelfwise order create \
  --db shelfwise.db \
  --warehouse main \
  --customer "Ada Lovelace" \
  --email ada@example.com \
  --line NOTEBOOK-A5:2

shelfwise order reserve --db shelfwise.db --order-number ORD-000001
shelfwise order ship --db shelfwise.db --order-number ORD-000001
```

## Tests

```bash
pytest
```

## Design notes

ShelfWise uses a layered architecture:

1. **API/CLI layer** receives input and formats output.
2. **Service layer** implements business rules.
3. **Persistence layer** stores data in SQLite.
4. **Reporting layer** computes summaries from the database.

This keeps the core business logic testable without depending on HTTP or command-line behavior.

## License

MIT License.
