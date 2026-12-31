# AGENTS.md

## Layout

- `catalog-service/` and `order-service/` are implemented; `payment-service/` does not exist yet.
- `frontend/` is a React + TypeScript + Vite app served by Nginx; it has the same compose/env layout as services (no DB/tests).
- `infra/compose.yml` owns the shared `gateway_net` network (declared once).
- `monitoring/` is the observability stack: Prometheus, Loki, Alloy, Grafana; same compose/env layout as services, configs in `prometheus/` (`prometheus.yml`, `rules.yml`), `loki/`, `alloy/`, `grafana/provisioning/` + `grafana/dashboards/`, and `check.py` for config validation. It references `gateway_net` like services do (only `infra/compose.yml` declares it).
- `<service>/compose.yml` - base stack (db, migrations, api); `compose.dev.yml` / `compose.prod.yml` - overlays.
- Root `compose.dev.yml` / `compose.prod.yml` combine `infra`, `monitoring` and every service via `include`.
- Root `pyproject.toml` is a uv workspace (`catalog-service`, `order-service`) with one `uv.lock`, shared ruff/mypy/pytest/coverage config. Python 3.15.

## Running

- Dev stack: `docker compose -f compose.dev.yml up -d`.
- Single service stack: `docker compose -f <service>/compose.yml -f infra/compose.yml …` — list the service dir first, so Compose reads `.env` from it.
- Service `.env` comes from `.env.example`; `.env` is gitignored.
- Inside Compose, `POSTGRES_HOST` is overridden to the db service name and `CATALOG_URL` (order-service) to `http://catalog-api:8000`; `localhost` in `.env` is for host-run code only.
- Host-published ports: catalog `8000` (db `15432`), order `8001` (db `15433`), frontend `8080`, Grafana `3000`; bound to `127.0.0.1` until the API gateway exists.
- order-service calls catalog-service over `gateway_net` (`app/clients/catalog.py`, httpx); tests fake the HTTP calls.
- Monitoring: Prometheus scrapes `catalog-api:8000/metrics`, `order-api:8000/metrics` over `gateway_net` and `loki:3100/metrics` over `monitoring_internal_net` (Loki has no Docker healthcheck — its image is distroless; `/metrics` is the liveness signal); `prometheus/rules.yml` has `LokiDown`, `ServiceDown`, `High5xxRate`, `HighLatencyP95` (evaluated every 60s, no notifications configured); Alloy reads Docker logs via `docker.sock` (host-wide, keeps `catalog-api|order-api`, `service` label from Compose, `level` from JSON) and pushes to Loki over `monitoring_internal_net`; Grafana reads Prometheus/Loki and sets credentials from `monitoring/.env` (`monitoring/.env.example`).
- Grafana provisioning: dashboards `red.json` and `logs.json` in `monitoring/grafana/dashboards/` reference datasource uids `PBFA97CFB590B2093` (Prometheus) and `P8E80F9AEF21F6940` (Loki); Loki dashboard variables `service`/`level` need `allValue: ".+"` (Loki rejects empty-compatible regex matchers). Do not save provisioned dashboards from the UI (it overwrites the JSON in Grafana's v2 format and can reset uids/`allValue`); edit the JSON and `docker compose -f compose.dev.yml restart grafana`.

## Service conventions

- Files per service: `Dockerfile`, `compose.yml`, `compose.dev.yml`, `compose.prod.yml`, `.env.example`, `alembic.ini`, `pyproject.toml`, `README.md`, `tests/`.
- Frontend uses the same compose/env files plus `nginx.conf`; Node 22, `oxlint`, `oxfmt`, `tsc`/Vite build, no tests yet. Its container listens on `0.0.0.0:8000` and serves `/health/live` and `/health/ready`.
- Layers: `api/` (routers, dependencies) → `services/` → `repositories/` (protocol + impl) → `models/`; `clients/`, `dto/`, `schemas/`, `core/`, `middleware/`, `db/`.
- Separate `*_internal_net` per service for db (and `monitoring_internal_net` for the monitoring stack); only `*-api`, `frontend` and `prometheus` join `gateway_net`.
- API listens on `0.0.0.0:8000`; `/health/live` for container healthcheck, `/health/ready` for smoke checks (checks DB only).
- Each service has its own `app` package; scope imports per service (CI passes `-o pythonpath=<dir>`).
- Services expose `/metrics` (prometheus-fastapi-instrumentator, `/health` and `/metrics` excluded from HTTP metrics); business counters live in `app/core/metrics.py` with fixed label values only (no ids/paths): catalog has `products_created_total{status=created|failed}`, order has `orders_created_total{status=created}` and `order_items_total` (incremented only after commit; no `failed` label in order yet).
- Logs are JSON to stdout with `service` (set via `setup_logging(..., service=...)` in `main.py`), `level`, `logger`, `request_id`; Loki takes `service` from the Docker Compose label and `level` from the JSON field. Successful `/health/*` and `/metrics` requests are not written to the access log (`app/middleware/logging.py`).

## CI/CD

- `_changes.yml` produces the service matrix from path filters — add a filter when adding a service; `force` list is hardcoded (`shortcut`).
- `ci.yml`: Python lint (`ruff`), types (`mypy`), tests (`alembic upgrade head`, `alembic check`, `pytest` with coverage, `CATALOG_URL=http://127.0.0.1:1` to fail on unmocked catalog calls), frontend lint/format/typecheck/build, and Docker build on PRs. `_changes.yml` outputs split `python_matrix`/`node_matrix` with `has_python`/`has_node` (no `kind` field).
- `cd.yml` deploys each changed service via `_deploy.yml`: build, compose smoke test, push to GHCR.
- Smoke resolves the published port and the built service names from `docker compose config`, but still assumes `/health/ready`.
- `monitoring` is not in the service matrix and has no CD: `_changes.yml` has a `monitoring` filter and `has_monitoring` output (forced too); `ci.yml` `monitoring` job runs `monitoring/check.py`, which validates root `compose.dev.yml`/`compose.prod.yml` and runs `promtool check config`, `loki -verify-config`, `alloy fmt --test`, `alloy validate` using the pinned images (keep those tags in sync with `monitoring/compose.yml`).
- When adding a service, add it to the uv workspace, `_changes.yml` filters/force list, and root `compose.dev.yml` / `compose.prod.yml` `include` lists.

## Checks

- `uv run ruff check <dir>` and `uv run ruff format --check <dir>`
- `uv run mypy <dir>`
- `uv run pytest <dir>/tests -o pythonpath=<dir> --cov=<dir>/app`
- `npm --prefix frontend run lint`, `format:check`, `typecheck`, `build`
- `docker compose -f compose.dev.yml config` / `docker compose -f compose.prod.yml config` (needs `.env` in every included dir — catalog, order, frontend, monitoring — copy from `.env.example`; `.env` is gitignored)
- Monitoring configs: `promtool check config` (prom/prometheus), `loki -config.file=... -verify-config` (grafana/loki), `alloy fmt --test` and `alloy validate` (grafana/alloy, with `ENVIRONMENT=dev`) — same commands as the CI `monitoring` job.
- `pre-commit` hooks run ruff, mypy and per-service pytest on changed Python services, plus oxlint, oxfmt and build for frontend, and `monitoring/check.py` (same monitoring config checks; before validating compose it copies every missing `<dir>/.env` from `.env.example`, because root compose includes every service and `env_file: .env` is required).
