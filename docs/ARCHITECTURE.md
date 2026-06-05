# Architecture

ShelfWise is intentionally designed like a small production backend rather than a script collection.

## Layers

### 1. API layer

`api.py` exposes HTTP endpoints with FastAPI. It validates request bodies with Pydantic and delegates business operations to services.

### 2. CLI layer

`cli.py` exposes the same functionality from the terminal with Typer. This makes the app usable locally without running a web server.

### 3. Service layer

The service modules contain the actual business logic:

- `catalog.py`: products and warehouses.
- `inventory.py`: stock receipt, adjustment, reservation, release, shipment, and reorder logic.
- `orders.py`: order lifecycle.
- `reporting.py`: dashboard and valuation metrics.

Both the API and CLI reuse these services.

### 4. Persistence layer

`database.py` manages SQLite connections and schema initialization. SQL lives in `sql/schema.sql`.

## Key domain decisions

### Reservations prevent overselling

When an order is reserved, ShelfWise increases `quantity_reserved` but does not reduce `quantity_on_hand`. When the order ships, it reduces both reserved and on-hand quantities. This mirrors common warehouse systems and separates promise-to-customer from physical shipment.

### Stock movements are append-only

Every receive, adjust, reserve, release, and ship operation writes to `stock_movements`. This makes debugging easier because inventory changes can be audited after the fact.

### API and CLI share core logic

The CLI is not a second implementation. It calls the same services as the API, making behavior consistent and testable.

## Possible extensions

- JWT authentication and user roles.
- Barcode scanning workflow.
- Web dashboard frontend.
- Background jobs for nightly reports.
- Postgres support.
- Alembic migrations.
- Forecast-based replenishment.
