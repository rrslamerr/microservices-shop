# Monitoring

Observability stack for OrderFlow microservices: metrics, logs and dashboards.
Runs with the full project or standalone on top of the shared `gateway_net` network.

| Component  | Image                     | Purpose                                                      | Host access    |
| ---------- | ------------------------- | ------------------------------------------------------------ | -------------- |
| Prometheus | `prom/prometheus:v3.17.0` | Scrapes metrics from `catalog-api`, `order-api` and `loki`   | none           |
| Loki       | `grafana/loki:3.7.11`     | Log storage (7 days retention)                               | none           |
| Alloy      | `grafana/alloy:v1.23.0`   | Reads Docker logs and ships them to Loki                     | none           |
| Grafana    | `grafana/grafana:13.4.1`  | Dashboards and metric/log exploration                        | `127.0.0.1:3000` |

## Quick start

```bash
cp monitoring/.env.example monitoring/.env
# set GF_ADMIN_PASSWORD in monitoring/.env
docker compose -f monitoring/compose.dev.yml -f infra/compose.yml up -d
```

Open Grafana at <http://localhost:3000>; login is `GF_ADMIN_USER` (default `admin`),
password is `GF_ADMIN_PASSWORD` from `monitoring/.env`. Prometheus and Loki are not
published; reach them through Grafana data sources.

The whole project starts from the repository root:

```bash
docker compose -f compose.dev.yml up -d
```

You need `monitoring/.env` and a `.env` for each included service
(copy from `.env.example`).

## What is collected

### Metrics

Prometheus scrapes `/metrics` every 15 seconds and keeps data for 15 days.

| Job           | Target             | Source                                                     |
| ------------- | ------------------ | ---------------------------------------------------------- |
| `catalog-api` | `catalog-api:8000` | HTTP metrics + `products_created_total{status}`            |
| `order-api`   | `order-api:8000`   | HTTP metrics + `orders_created_total`, `order_items_total` |
| `loki`        | `loki:3100`        | Loki's own metrics                                         |

HTTP metrics come from `prometheus-fastapi-instrumentator`: `http_requests_total`
(`handler`, `method`, `status`) and `http_request_duration_seconds`. Successful requests
to `/health/*` and `/metrics` are excluded from both metrics and access logs.

Alerts live in `prometheus/rules.yml` and are evaluated every minute:

| Alert            | Condition                                            | `for` | Severity |
| ---------------- | ---------------------------------------------------- | ----- | -------- |
| `LokiDown`       | `up{job="loki"} == 0`                                | 1m    | critical |
| `ServiceDown`    | `up{job=~"catalog-api\|order-api"} == 0`             | 1m    | critical |
| `High5xxRate`    | 5xx share of a service's requests over 5m above 5%   | 5m    | warning  |
| `HighLatencyP95` | p95 `http_request_duration_seconds` above 1s         | 5m    | warning  |

No notifications are configured; alerts are visible in Prometheus (`/alerts`) and Grafana.

### Logs

Alloy reads the Docker socket, keeps only the `catalog-api` and `order-api` containers,
attaches `service` (from the Compose service name), `container` and `env` labels, extracts
the JSON `level` field and pushes logs to Loki. Retention is 168 hours.

## Grafana

Dashboards are provisioned from `grafana/dashboards/`:

- `red.json` — service RED metrics (requests, errors, latency);
- `logs.json` — log search and viewer from Loki with `service` and `level` filters.

Data sources and dashboards are read-only. **Do not save dashboards from the UI** —
Grafana rewrites the JSON in its own format and can reset data source UIDs and `allValue`.
Edit the JSON in the repository, then restart Grafana:

```bash
docker compose -f compose.dev.yml restart grafana
```

Data source UIDs: Prometheus — `PBFA97CFB590B2093`, Loki — `P8E80F9AEF21F6940`.

## Configuration

| Variable            | Default | Description                              |
| ------------------- | ------- | ---------------------------------------- |
| `GF_ADMIN_USER`     | `admin` | Grafana admin login                      |
| `GF_ADMIN_PASSWORD` | —       | Grafana admin password, required         |

In `compose.prod.yml` containers run with a read-only rootfs, `cap_drop: ALL`,
`no-new-privileges` and CPU/memory limits; Alloy is not connected to `gateway_net`.

## Networks

- `gateway_net` — shared network with the services; Prometheus scrapes `catalog-api` and `order-api` over it;
- `monitoring_internal_net` — internal stack network: Prometheus, Loki, Alloy, Grafana.

## Configuration checks

One script validates the compose files and every component config using the same images as CI:

```bash
uv run --no-project python monitoring/check.py
```

It checks `compose.dev.yml`/`compose.prod.yml`, Prometheus (`promtool check config`),
Loki (`-verify-config`) and Alloy (`fmt --test`, `validate`). Image tags must match
`monitoring/compose.yml`.

## Layout

```text
monitoring/
├── compose.yml            # base stack: prometheus, loki, alloy, grafana
├── compose.dev.yml        # ENVIRONMENT=dev for Alloy
├── compose.prod.yml       # hardening and resource limits
├── alloy/config.alloy     # Docker logs -> Loki
├── loki/loki.yml          # log storage, 7d retention
├── prometheus/
│   ├── prometheus.yml     # scrape config
│   └── rules.yml          # alerts
├── grafana/
│   ├── provisioning/      # data sources and dashboard provider
│   └── dashboards/        # red.json, logs.json
├── check.py               # config validation
└── .env.example
```
