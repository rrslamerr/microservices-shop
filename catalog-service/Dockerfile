# syntax=docker/dockerfile:1

FROM python:3.15-slim AS python-base
ENV PYTHONUNBUFFERED=1

# --- Builder stage ---
FROM python-base AS builder
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /uvx /bin/
WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

COPY pyproject.toml uv.lock ./
COPY catalog-service/pyproject.toml ./catalog-service/pyproject.toml
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --package catalog-service --no-dev --no-install-project

# --- Runtime stage ---
FROM python-base AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH" \
    HOME=/tmp

RUN useradd --uid 10001 appuser

COPY --from=builder --chown=10001:10001 /app/.venv /app/.venv
COPY --chown=10001:10001 ./catalog-service/app /app/app
COPY --chown=10001:10001 ./catalog-service/alembic /app/alembic
COPY --chown=10001:10001 ./catalog-service/alembic.ini /app/alembic.ini

USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
