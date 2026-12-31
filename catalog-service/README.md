# Catalog Service

OrderFlow product catalog microservice: stores and serves products over HTTP.
Built with FastAPI + SQLAlchemy 2.0 (async) + PostgreSQL, migrations via Alembic.

## Features

- Create, fetch by ID and paginate products;
- input validation with Pydantic and database CHECK constraints;
- JSON logs with `request_id` and the service name;
- Prometheus metrics at `/metrics`: HTTP metrics and product creation counters;
- health probes `/health/live` and `/health/ready` (checks the database connection).

## Quick start

### Docker Compose

```bash
cp catalog-service/.env.example catalog-service/.env
docker compose -f catalog-service/compose.dev.yml -f infra/compose.yml up -d --build
```

- API: <http://localhost:8000> (`127.0.0.1:8000`), Swagger at `/docs` when `DEBUG=true`;
- PostgreSQL: `127.0.0.1:15432`;
- migrations (`catalog-migrations`) run automatically before the API starts.

The whole project starts from the repository root: `docker compose -f compose.dev.yml up -d`.

### Local run

Requires PostgreSQL (port from `.env`, default `5432`) and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp catalog-service/.env.example catalog-service/.env
uv run alembic -c catalog-service/alembic.ini upgrade head
uv run uvicorn app.main:app --app-dir catalog-service --reload --no-access-log
```

Run commands from the repository root; `--app-dir` points at the `app` package.

## Configuration

Environment variables are read from `.env` (template: `.env.example`).

| Variable            | Default     | Description                                   |
| ------------------- | ----------- | --------------------------------------------- |
| `POSTGRES_USER`     | —           | PostgreSQL user                               |
| `POSTGRES_PASSWORD` | —           | PostgreSQL password                           |
| `POSTGRES_DB`       | —           | Database name                                 |
| `POSTGRES_HOST`     | `localhost` | PostgreSQL host (`catalog-db` in Compose)     |
| `POSTGRES_PORT`     | `5432`      | PostgreSQL port (`15432` on host in dev)      |
| `LOG_LEVEL`         | `INFO`      | Log level                                     |
| `JSON_LOGS`         | `true`      | JSON logs (plain text otherwise)              |
| `DEBUG`             | `false`     | Enables `/docs`, `/redoc`, `/openapi.json`    |

## API

Prefix: `/api/v1`.

| Method | Path                        | Description                                                        |
| ------ | --------------------------- | ------------------------------------------------------------------ |
| `GET`  | `/products`                 | List products. `page` >= 1 (<= 1,000,000), `page_size` 1..100      |
| `GET`  | `/products/{id}`            | Product by UUID; `404` if not found                                |
| `POST` | `/products`                 | Create a product; `201` and the created product                    |

`POST /products` body:

```json
{
  "name": "Example",
  "description": "Optional text",
  "price": 1999,
  "image": "https://example.com/image.jpg",
  "category": "books"
}
```

Limits: `name` 1..255, `description` up to 5000, `price` 1..2,147,483,647,
`image` 1..2048, `category` 1..128. Violations return `422`.

Service endpoints:

| Method | Path            | Response                                   |
| ------ | --------------- | ------------------------------------------ |
| `GET`  | `/health/live`  | `200 {"status": "alive"}`                  |
| `GET`  | `/health/ready` | `200` if the database is reachable, `503` otherwise |
| `GET`  | `/metrics`      | Prometheus-format metrics                  |

> `POST /products` is not authenticated yet — auth will be enforced at the API Gateway.

## Migrations

```bash
uv run alembic -c catalog-service/alembic.ini upgrade head
uv run alembic -c catalog-service/alembic.ini revision --autogenerate -m "description"
uv run alembic -c catalog-service/alembic.ini check
```

## Observability

- **Logs** — JSON to stdout: `timestamp`, `level`, `logger`, `service` (`catalog-api`),
  `request_id` and event fields (e.g. `product_id`, `category` for "Product created").
  The incoming `X-Request-ID` is validated against `[A-Za-z0-9._-]{1,64}` and echoed back;
  successful `/health/*` and `/metrics` requests are not written to the access log.
- **Metrics** — `GET /metrics`:
  - `http_requests_total{handler,method,status}`, `http_request_duration_seconds` — HTTP;
  - `products_created_total{status="created"|"failed"}` — product creation outcome.

## Development

```bash
uv run ruff check catalog-service
uv run ruff format --check catalog-service
uv run mypy catalog-service
uv run pytest catalog-service/tests -o pythonpath=catalog-service --cov=catalog-service/app
```

Tests need no database: repositories and the session are replaced with fakes. Coverage
threshold is 80% (configured in the root `pyproject.toml`).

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
├── core/           # config, logging, metrics, exceptions
├── middleware/     # access logging and X-Request-ID
└── db/             # engine and sessions
```

Layers go top-down: `api/` -> `services/` -> `repositories/` -> `models/`.
The service and its database live on `catalog_internal_net`; only `catalog-api` joins `gateway_net`.
