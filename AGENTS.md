# AGENTS.md

## Layout

- `catalog-service/` is the only implemented service; `order-service/` and `payment-service/` are placeholders.
- `frontend/` is a separate app — do not touch it unless asked.
- `infra/compose.yml` owns the shared `gateway_net` network (declared once).
- `<service>/compose.yml` — base stack (db, migrations, api); `compose.dev.yml` / `compose.prod.yml` — overlays.
- Root `compose.dev.yml` / `compose.prod.yml` combine `infra` and every service via `include`.

## Running

- Dev stack: `docker compose -f compose.dev.yml up -d`.
- Single service stack: `docker compose -f <service>/compose.yml -f infra/compose.yml …` — list the service dir first, so Compose reads `.env` from it.
- Service `.env` comes from `.env.example`; `.env` is gitignored.
- Inside Compose, `POSTGRES_HOST` is overridden to the db service name; `localhost` in `.env` is for host-run code only.

## Service conventions

- Files per service: `Dockerfile`, `compose.yml`, `compose.dev.yml`, `compose.prod.yml`, `.env.example`, `alembic.ini`, `tests/`.
- API listens on `0.0.0.0:8000`; `/health/live` for container healthcheck, `/health/ready` for smoke checks.

## CI/CD

- `_changes.yml` produces the service matrix from path filters — add a filter when adding a service.
- `ci.yml`: lint (`ruff`), types (`mypy`), tests (`alembic upgrade head`, `alembic check`, `pytest`), and Docker build on PRs.
- `cd.yml` deploys each changed service via `_deploy.yml`: build, smoke test, push to GHCR.
- Smoke currently assumes port `8000` and `/health/ready` — adjust `_deploy.yml` if a service differs (marked `shortcut`).
- When adding a service, also add its `compose.prod.yml` to the root `compose.prod.yml` `include` list.

## Checks

- `uv run ruff check <dir>` and `uv run ruff format --check <dir>`
- `uv run mypy <dir>`
- `uv run pytest <dir>/tests -o pythonpath=<dir> --cov=<dir>/app`
- `docker compose -f compose.dev.yml config` / `docker compose -f compose.prod.yml config`
