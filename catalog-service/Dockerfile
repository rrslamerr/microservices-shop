# syntax=docker/dockerfile:1

FROM python:3.15-slim AS python-base
ENV PYTHONUNBUFFERED=1

FROM python-base AS builder
WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /bin/

# The venv is copied into the runtime stage, so hardlinks won't survive.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

COPY pyproject.toml uv.lock ./
# uv resolves the whole workspace, so every member's manifest must be present.
COPY catalog-service/pyproject.toml ./catalog-service/pyproject.toml
COPY order-service/pyproject.toml ./order-service/pyproject.toml
# Install deps only: app code is copied later so it doesn't invalidate this layer.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --package catalog-service --no-dev --no-install-project

FROM python-base AS runtime
WORKDIR /app

# Non-root processes need a writable HOME; in prod /tmp is a tmpfs.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH" \
    HOME=/tmp

RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 --no-create-home appuser

COPY --from=builder --chown=10001:10001 /app/.venv /app/.venv
COPY --chown=10001:10001 ./catalog-service/app /app/app
COPY --chown=10001:10001 ./catalog-service/alembic /app/alembic
COPY --chown=10001:10001 ./catalog-service/alembic.ini /app/alembic.ini

USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
