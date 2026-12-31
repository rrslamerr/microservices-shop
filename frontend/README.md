# OrderFlow Frontend

A minimal storefront built with React + TypeScript + Vite for the OrderFlow learning project.
The UI looks like a regular shop: catalog, cart, checkout, order status and processing history.
Microservice details are never shown to the shopper directly.

## Quick start

### Docker Compose

```bash
cp frontend/.env.example frontend/.env
docker compose -f frontend/compose.dev.yml -f infra/compose.yml up -d --build
```

- Storefront: <http://localhost:8080> (`127.0.0.1:8080`); Nginx inside the container listens on `0.0.0.0:8000`;
- `/health/live` and `/health/ready` return `200 ok` (container healthcheck uses `/health/live`);
- `/api/*` is proxied to the API Gateway at `gateway:8000` (resolved lazily, so the container can start before the gateway exists).

The whole project starts from the repository root: `docker compose -f compose.dev.yml up -d`.

### Local development

```bash
cp frontend/.env.example frontend/.env
npm ci
npm run dev
```

Vite serves the app and proxies `/api` to `VITE_API_PROXY_TARGET` (default `http://localhost:8000`).

## Commands

```bash
npm ci
npm run dev
npm run build
npm run preview
npm run lint
npm run format
npm run format:check
npm run typecheck
```

`npm run build` runs `tsc -b` and then the Vite production build. CI checks lint, format, typecheck and build.

## Configuration

| Variable                | Default                 | Description                                                               |
| ----------------------- | ----------------------- | ------------------------------------------------------------------------- |
| `VITE_API_PROXY_TARGET` | `http://localhost:8000` | Dev server proxy target for `/api` (`npm run dev` only)                   |
| `VITE_API_BASE_URL`     | empty                   | Build-time public API prefix; empty means same-origin `/api` behind Nginx |

## API

All requests go through `/api` so the frontend works behind Nginx on the same origin:

- `POST /api/auth/register` — register and receive a JWT;
- `POST /api/auth/login` — sign in and receive a JWT;
- `GET /api/auth/me` — verify the stored session;
- `GET /api/products` — load products;
- `POST /api/orders` — create an order with a Bearer token;
- `GET /api/orders/{id}` — poll with a Bearer token every 1.5 seconds until status `paid` or `payment_failed`.

In production Nginx proxies `/api` (`frontend/nginx.conf`, upstream `gateway:8000`). With `npm run dev`
Vite proxies `/api` to `http://localhost:8000`; override it via `VITE_API_PROXY_TARGET`.
If the frontend and Gateway are published on different origins, pass the full public API prefix
at build time via `VITE_API_BASE_URL`.

> The auth, payment and gateway endpoints are planned and not all services exist yet.

## Structure

```text
frontend/
├── src/            # React app (App.tsx, styles, assets)
├── nginx.conf      # production Nginx: static files, /api proxy, health endpoints
├── Dockerfile      # Node 22 build stage + nginx:1.27 runtime (runs as nginx user)
├── compose.yml     # base stack (frontend only, joins gateway_net)
├── compose.dev.yml # dev overlay (same built image; use npm run dev on host for HMR)
├── compose.prod.yml# hardening: read-only rootfs, cap_drop ALL, resource limits
└── .env.example
```
