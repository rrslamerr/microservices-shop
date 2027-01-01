Shop microservices (`catalog-service`, `order-service`, `frontend`, `monitoring`); no auth; order creation not idempotent; planned but missing: `payment-service`, API gateway.

Read `docs/architecture.md` before touching Compose, networks, Nginx, metrics/logs, monitoring, CI/CD, or adding a service.

## Commands & Verification

- Python per service: `uv run ruff check <dir>`; `uv run ruff format --check <dir>`; `uv run mypy <dir>`; `uv run pytest <dir>/tests -o pythonpath=<dir> --cov=<dir>/app` with `$env:CATALOG_URL = "http://127.0.0.1:1"` (fails on unmocked catalog call).
- CI also runs `alembic upgrade head` and `alembic check` per changed service.
- Frontend: `npm --prefix frontend run lint`; `npm --prefix frontend run format:check`; `npm --prefix frontend run typecheck`; `npm --prefix frontend run build`.
- Monitoring: `monitoring/check.py` (promtool/Loki/Alloy checks + compose validation; copies missing `.env` from `.env.example`).
- Compose: copy each included dir's `.env` from `.env.example` first; validate with `docker compose -f compose.dev.yml config` and `compose.prod.yml`.
- Dev stack: `docker compose -f compose.dev.yml up -d`.
- Single service: `docker compose -f <service>/compose.yml -f infra/compose.yml …` (service dir first so Compose reads its `.env`).
- `pre-commit`: ruff, mypy, per-service pytest on changed Python services, oxlint/oxfmt/build, `monitoring/check.py`.
- Gate: before finishing run every relevant check for each changed area and report actual results; never claim pass without running.

## Rules & Tripwires

- uv workspace (`catalog-service`, `order-service`), Python 3.15, one `uv.lock`, shared ruff/mypy/pytest config; each service has its own `app` package — scope imports per service (`-o pythonpath=<dir>`).
- API prefix `/api/v1`; `/docs` only when `DEBUG=true`; `/health/live` + `/health/ready` on every service.
- Ports: catalog `8000` (db `15432`), order `8001` (db `15433`), frontend `8080`, Grafana `3000`.
- Catalog owns products; order stores prices fixed at creation — catalog price changes never affect existing orders.
- Order fetches products in parallel capped by `CATALOG_CONCURRENCY`; catalog failures: missing → `404`, malformed → `502`, unreachable/timeout → `503`.
- Order + items commit in one transaction; duplicate `product_id` in one order → `422`.
- `paid` / `payment_failed` are a frontend/gateway contract; order-service only creates `created`.
- Business counters in `app/core/metrics.py` use fixed label values only (no ids/paths).
- Adding a service: uv workspace member, `_changes.yml` filter + `force` entry, both root compose `include` entries.

## Hard Boundaries

- Never save provisioned Grafana dashboards from the UI (rewrites JSON, resets uids/`allValue`); edit dashboard JSON files only, then restart grafana.
- Keep image tags in `monitoring/check.py` synced with `monitoring/compose.yml`.
- Host ports only `127.0.0.1` until the API gateway exists; never expose db ports publicly; never commit `.env`.
- `infra/compose.yml` declares `gateway_net` once; all other stacks only reference it.
