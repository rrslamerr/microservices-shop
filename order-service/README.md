# Order Service

OrderFlow orders microservice: creates orders priced from Catalog Service and serves them over HTTP.
Built with FastAPI + SQLAlchemy 2.0 (async) + PostgreSQL, migrations via Alembic.

## Features

- Create an order and fetch it by ID;
- product prices are fetched from `catalog-service` in parallel, capped by `CATALOG_CONCURRENCY`;
- the order and its items are saved in one transaction, prices are fixed at creation time;
- JSON logs with `request_id` and the service name;
- Prometheus metrics at `/metrics`: HTTP metrics, order and item counters;
- health probes `/health/live` and `/health/ready` (checks the database connection).

## Quick start

### Docker Compose

```bash
cp order-service/.env.example order-service/.env
docker compose -f order-service/compose.dev.yml -f infra/compose.yml up -d --build
```

- API: <http://localhost:8001> (`127.0.0.1:8001`), Swagger at `/docs` when `DEBUG=true`;
- PostgreSQL: `127.0.0.1:15433`;
- creating orders requires a running `catalog-service`: in Compose `CATALOG_URL`
  is overridden to `http://catalog-api:8000`.

The whole project starts from the repository root: `docker compose -f compose.dev.yml up -d`.

### Local run

Requires PostgreSQL (port from `.env`, default `5433`), a running Catalog Service and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp order-service/.env.example order-service/.env
uv run alembic -c order-service/alembic.ini upgrade head
uv run uvicorn app.main:app --app-dir order-service --reload --no-access-log
```

Run commands from the repository root; `--app-dir` points at the `app` package.

## Configuration

Environment variables are read from `.env` (template: `.env.example`).

| Variable                | Default                 | Description                                        |
| ----------------------- | ----------------------- | -------------------------------------------------- |
| `POSTGRES_USER`         | —                       | PostgreSQL user                                    |
| `POSTGRES_PASSWORD`     | —                       | PostgreSQL password                                |
| `POSTGRES_DB`           | —                       | Database name                                      |
| `POSTGRES_HOST`         | `localhost`             | PostgreSQL host (`order-db` in Compose)            |
| `POSTGRES_PORT`         | `5432`                  | PostgreSQL port (`15433` on host in dev)           |
| `CATALOG_URL`           | `http://localhost:8000` | Catalog Service base URL                           |
| `CATALOG_PRODUCTS_PATH` | `/api/v1/products`      | Products resource path                             |
| `CATALOG_CONCURRENCY`   | `10`                    | Max parallel catalog requests (> 0)                |
| `LOG_LEVEL`             | `INFO`                  | Log level                                          |
| `JSON_LOGS`             | `true`                  | JSON logs (plain text otherwise)                   |
| `DEBUG`                 | `false`                 | Enables `/docs`, `/redoc`, `/openapi.json`         |

## API

Prefix: `/api/v1`.

| Method | Path           | Description                                   |
| ------ | -------------- | --------------------------------------------- |
| `POST` | `/orders`      | Create an order; `201` and the created order  |
| `GET`  | `/orders/{id}` | Order by UUID; `404` if not found             |

`POST /orders` body:

```json
{
  "items": [
    { "product_id": "9f1c2c1e-6a9f-4d1e-9b7a-2f6f2c9a1b3d", "quantity": 2 }
  ]
}
```

Limits: `items` 1..100, `quantity` 1..1,000,000, duplicate `product_id` values in one
order are rejected. Violations return `422`.

The response contains `id`, `status` (`created`), `created_at` and items with the fixed price:

```json
{
  "id": "…",
  "status": "created",
  "created_at": "2026-01-01T12:00:00Z",
  "items": [
    {
      "id": "…",
      "product_id": "9f1c2c1e-6a9f-4d1e-9b7a-2f6f2c9a1b3d",
      "quantity": 2,
      "price": 1999
    }
  ]
}
```

Errors:

| Status | When                                                             |
| ------ | ---------------------------------------------------------------- |
| `404`  | order not found or product not found in catalog                  |
| `502`  | catalog returned a malformed response                            |
| `503`  | catalog is unreachable or timed out                              |

> Order creation is not idempotent and not authenticated yet; both will come with the API Gateway.

Service endpoints:

| Method | Path            | Response                                   |
| ------ | --------------- | ------------------------------------------ |
| `GET`  | `/health/live`  | `200 {"status": "alive"}`                  |
| `GET`  | `/health/ready` | `200` if the database is reachable, `503` otherwise |
| `GET`  | `/metrics`      | Prometheus-format metrics                  |

## Migrations

```bash
uv run alembic -c order-service/alembic.ini upgrade head
uv run alembic -c order-service/alembic.ini revision --autogenerate -m "description"
uv run alembic -c order-service/alembic.ini check
```

## Observability

- **Logs** — JSON to stdout: `timestamp`, `level`, `logger`, `service` (`order-api`),
  `request_id` and event fields (e.g. `order_id` for "Order created").
  The incoming `X-Request-ID` is validated against `[A-Za-z0-9._-]{1,64}` and echoed back;
  successful `/health/*` and `/metrics` requests are not written to the access log.
- **Metrics** — `GET /metrics`:
  - `http_requests_total{handler,method,status}`, `http_request_duration_seconds` — HTTP;
  - `orders_created_total{status="created"}` — successfully created orders;
  - `order_items_total` — total item quantity in created orders
    (incremented only after the transaction commits).

## Development

```bash
uv run ruff check order-service
uv run ruff format --check order-service
uv run mypy order-service
uv run pytest order-service/tests -o pythonpath=order-service --cov=order-service/app
```

Tests need no database or Catalog Service: repositories, the session and the HTTP client
are replaced with fakes. If a test hits the real catalog it fails with `CATALOG_URL=http://127.0.0.1:1`.
Coverage threshold is 80% (configured in the root `pyproject.toml`).

## Architecture

```text
app/
├── api/            # FastAPI routers and dependencies
│   ├── routers/
│   └── dependencies/
├── services/       # business logic, transactions, metrics
├── repositories/   # data access protocols and implementations
├── models/         # SQLAlchemy ORM models
├── schemas/        # Pydantic request/response schemas
├── dto/            # objects passed between layers
├── clients/        # HTTP client for Catalog Service
├── core/           # config, logging, metrics, exceptions
├── middleware/     # access logging and X-Request-ID
└── db/             # engine and sessions
```

Layers go top-down: `api/` -> `services/` -> `repositories/` -> `models/`.
The service and its database live on `order_internal_net`; only `order-api` joins `gateway_net`,
which it uses to reach `catalog-api`.
