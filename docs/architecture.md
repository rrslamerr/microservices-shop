# Architecture

## Implemented vs planned

- Implemented: `catalog-service/`, `order-service/`, `frontend/`, `monitoring/`.
- Planned but missing: `payment-service/`, API gateway, auth. Until then no service authenticates and order creation is not idempotent.
- Flow: frontend → `/api` → planned API gateway → catalog/order. No gateway service exists yet.

## Compose layout

- Root `compose.dev.yml` / `compose.prod.yml` include `infra`, `monitoring`, and every service.
- `<service>/compose.yml` is base (db, migrations, api); `compose.dev.yml` / `compose.prod.yml` are overlays.
- `infra/compose.yml` declares shared `gateway_net` once; all other stacks only reference it.
- Per-service files: `Dockerfile`, `compose.yml`, `compose.dev.yml`, `compose.prod.yml`, `.env.example`, `alembic.ini`, `pyproject.toml`, `README.md`, `tests/`.
- Copy each included dir's `.env` from `.env.example` (catalog, order, frontend, monitoring) before validating root compose; `.env` is gitignored.
- Inside Compose: `POSTGRES_HOST` = db service name; order `CATALOG_URL=http://catalog-api:8000`; `localhost` in `.env` only for host-run code.
- Single service stack: `docker compose -f <service>/compose.yml -f infra/compose.yml …`; service dir first so Compose reads its `.env`.

## Networks

- Separate `*_internal_net` per service for its db; `monitoring_internal_net` for monitoring.
- Only `*-api`, `frontend`, `prometheus` join `gateway_net`.
- order-service calls catalog-service over `gateway_net` via `app/clients/catalog.py` (httpx); tests fake HTTP calls.

## Host-published ports (127.0.0.1)

- catalog `8000` (db `15432`)
- order `8001` (db `15433`)
- frontend `8080`
- Grafana `3000`
- Bound `127.0.0.1` until API gateway exists.

## Services

- Root `pyproject.toml` is a uv workspace (`catalog-service`, `order-service`), one `uv.lock`, shared ruff/mypy/pytest/coverage config; Python 3.15.
- Each service has its own `app` package; scope imports per service (CI passes `-o pythonpath=<dir>`).
- APIs listen `0.0.0.0:8000`; `/health/live` for container healthcheck, `/health/ready` for smoke checks (DB only); API prefix `/api/v1`; `/docs` only when `DEBUG=true`.
- Catalog owns products; order stores its own copy of item prices fixed at order creation (catalog price changes do not affect existing orders).
- Order fetches catalog products in parallel, capped by `CATALOG_CONCURRENCY`; maps catalog failures: product missing → `404`, malformed response → `502`, unreachable/timeout → `503`.
- Order and items commit in one transaction; duplicate `product_id` in one order is rejected (`422`).
- Final order statuses (`paid`, `payment_failed`) are a frontend/gateway contract; order-service currently only creates `created`.

### Frontend

- React + TypeScript + Vite served by Nginx; same compose/env layout, `nginx.conf`, Node 22, no DB/tests.
- Listens `0.0.0.0:8000`, serves `/health/live` and `/health/ready`.
- Proxies `/api/*` to gateway `gateway:8000` via `frontend/nginx.conf` and resolves upstream lazily, so the container can start before the gateway exists.
- Vite dev proxies to `VITE_API_PROXY_TARGET` (default `http://localhost:8000`).

## Monitoring

- Stack: Prometheus, Loki, Alloy, Grafana; same compose/env layout.
- Configs: `prometheus/` (`prometheus.yml`, `rules.yml`), `loki/`, `alloy/`, `grafana/provisioning/`, `grafana/dashboards/`, `check.py`.
- Config checks: `promtool check config`, `loki -config.file=... -verify-config`, `alloy fmt --test`, `alloy validate` with `ENVIRONMENT=dev`; or `monitoring/check.py` (same checks, copies missing `.env` from `.env.example` before compose validation).
- Prometheus scrapes `catalog-api:8000/metrics` and `order-api:8000/metrics` over `gateway_net`, `loki:3100/metrics` over `monitoring_internal_net`.
- Loki has no Docker healthcheck (distroless image); `/metrics` is its liveness signal.
- `prometheus/rules.yml`: `LokiDown`, `ServiceDown`, `High5xxRate`, `HighLatencyP95`; evaluated every 60s, no notifications configured.
- Alloy reads Docker logs via `docker.sock` (host-wide, keeps `catalog-api|order-api`, `service` label from Compose, `level` from JSON), pushes to Loki over `monitoring_internal_net`.
- Grafana reads Prometheus/Loki; credentials from `monitoring/.env` (`monitoring/.env.example`).

### Grafana provisioning tripwires

- Dashboards `red.json` and `logs.json` use datasource uids `PBFA97CFB590B2093` (Prometheus) and `P8E80F9AEF21F6940` (Loki).
- Loki dashboard variables `service`/`level` need `allValue: ".+"` (Loki rejects empty-compatible regex matchers).
- After editing dashboard JSON run `docker compose -f compose.dev.yml restart grafana`.
- Never save provisioned dashboards from the UI (rewrites JSON in Grafana v2 format and can reset uids/`allValue`); edit dashboard JSON files only.

## Metrics

- `/metrics` via prometheus-fastapi-instrumentator; `/health` and `/metrics` excluded from HTTP metrics.
- Business counters in `app/core/metrics.py` with fixed label values only (no ids/paths).
- Catalog: `products_created_total{status=created|failed}`.
- Order: `orders_created_total{status=created}` and `order_items_total` (incremented only after commit; no `failed` label yet).

## Logs

- JSON to stdout with `service` (`setup_logging(..., service=...)` in `main.py`), `level`, `logger`, `request_id`.
- Loki takes `service` from Compose label and `level` from JSON.
- Successful `/health/*` and `/metrics` excluded from access log (`app/middleware/logging.py`).

## CI/CD

- `_changes.yml` builds service matrix from path filters; add a filter for new services; `force` list hardcoded.
- `_changes.yml` outputs `python_matrix`/`node_matrix` with `has_python`/`has_node` (no `kind` field).
- `_changes.yml` has a `monitoring` filter and `has_monitoring` output (also forced); `monitoring` is not in the service matrix and has no CD.
- `ci.yml`: Python lint/types/tests, frontend lint/format/typecheck/build, Docker build on PRs, `monitoring` job running `monitoring/check.py` with pinned images (keep tags synced with `monitoring/compose.yml`).
- CI test setup: `alembic upgrade head`, `alembic check`, pytest with coverage, `CATALOG_URL=http://127.0.0.1:1` (fails on unmocked catalog calls).
- `cd.yml` deploys only changed services via `_deploy.yml`: build, compose smoke test, push to GHCR.
- Smoke test resolves published port and built service names from `docker compose config`, but assumes `/health/ready`.
- `pre-commit` runs ruff, mypy, per-service pytest on changed Python services, oxlint/oxfmt/build for frontend, and `monitoring/check.py`.
- Adding a service requires: uv workspace member, `_changes.yml` filter + `force` entry, root `compose.dev.yml` and `compose.prod.yml` `include` entries.
