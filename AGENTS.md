# AGENTS.md

## Layout

- `catalog-service/` and `order-service/` are implemented; `payment-service/` does not exist yet.
- `frontend/` is a React + TypeScript + Vite app served by Nginx; it has the same compose/env layout as services (no DB/tests).
- `infra/compose.yml` owns the shared `gateway_net` network (declared once).
- `<service>/compose.yml` — base stack (db, migrations, api); `compose.dev.yml` / `compose.prod.yml` — overlays.
- Root `compose.dev.yml` / `compose.prod.yml` combine `infra` and every service via `include`.
- Root `pyproject.toml` is a uv workspace (`catalog-service`, `order-service`) with one `uv.lock`, shared ruff/mypy/pytest/coverage config. Python 3.15.

## Running

- Dev stack: `docker compose -f compose.dev.yml up -d`.
- Single service stack: `docker compose -f <service>/compose.yml -f infra/compose.yml …` — list the service dir first, so Compose reads `.env` from it.
- Service `.env` comes from `.env.example`; `.env` is gitignored.
- Inside Compose, `POSTGRES_HOST` is overridden to the db service name and `CATALOG_URL` (order-service) to `http://catalog-api:8000`; `localhost` in `.env` is for host-run code only.
- Host-published ports: catalog `8000` (db `15432`), order `8001` (db `15433`), frontend `8080`; bound to `127.0.0.1` until the API gateway exists.
- order-service calls catalog-service over `gateway_net` (`app/clients/catalog.py`, httpx); tests fake the HTTP calls.

## Service conventions

- Files per service: `Dockerfile`, `compose.yml`, `compose.dev.yml`, `compose.prod.yml`, `.env.example`, `alembic.ini`, `pyproject.toml`, `README.md`, `tests/`.
- Frontend uses the same compose/env files plus `nginx.conf`; Node 22, `oxlint`, `oxfmt`, `tsc`/Vite build, no tests yet. Its container listens on `0.0.0.0:8000` and serves `/health/live` and `/health/ready`.
- Layers: `api/` (routers, dependencies) → `services/` → `repositories/` (protocol + impl) → `models/`; `clients/`, `dto/`, `schemas/`, `core/`, `middleware/`, `db/`.
- Separate `*_internal_net` per service for db; only `*-api` joins `gateway_net`.
- API listens on `0.0.0.0:8000`; `/health/live` for container healthcheck, `/health/ready` for smoke checks (checks DB only).
- Each service has its own `app` package; scope imports per service (CI passes `-o pythonpath=<dir>`).

## CI/CD

- `_changes.yml` produces the service matrix from path filters — add a filter when adding a service; `force` list is hardcoded (`shortcut`).
- `ci.yml`: Python lint (`ruff`), types (`mypy`), tests (`alembic upgrade head`, `alembic check`, `pytest` with coverage, `CATALOG_URL=http://127.0.0.1:1` to fail on unmocked catalog calls), frontend lint/format/typecheck/build, and Docker build on PRs. Matrix entries carry `kind: python|node`.
- `cd.yml` deploys each changed service via `_deploy.yml`: build, compose smoke test, push to GHCR.
- Smoke resolves the published port and the built service names from `docker compose config`, but still assumes `/health/ready`.
- When adding a service, add it to the uv workspace, `_changes.yml` filters/force list, and root `compose.dev.yml` / `compose.prod.yml` `include` lists.

## Checks

- `uv run ruff check <dir>` and `uv run ruff format --check <dir>`
- `uv run mypy <dir>`
- `uv run pytest <dir>/tests -o pythonpath=<dir> --cov=<dir>/app`
- `npm --prefix frontend run lint`, `format:check`, `typecheck`, `build`
- `docker compose -f compose.dev.yml config` / `docker compose -f compose.prod.yml config`
- `pre-commit` hooks run ruff, mypy and per-service pytest on changed Python services, plus oxlint, oxfmt and build for frontend.
