# Lab 10: Deploying the City Map with Containers and Nginx

This project is a copy of the Week 9 `advanced_js_mapping_project`, packaged for a
production-style local deployment: Nginx in front of Gunicorn/Django, with PostGIS
behind an internal network. It listens only on `127.0.0.1:8080` over HTTP and is not
internet-ready.

## Deployment files

| File | Purpose |
|------|---------|
| `Dockerfile.deploy` | Immutable application image (Python 3.12, GDAL, Gunicorn). No source bind mount. |
| `.dockerignore` | Keeps `.env`, `.git`, caches and collected static files out of the build context. |
| `compose.deploy.yaml` | `db`, `web` and `nginx` services, `frontend`/`backend` networks, named volumes. |
| `nginx/default.conf` | Serves `/static/` from the shared volume; proxies everything else to `web:8000`. |
| `hello_map/deployment_settings.py` | `DEBUG=False`, restricted `ALLOWED_HOSTS`, `STATIC_ROOT`. |
| `hello_map/health.py` | `/health/ready/` readiness endpoint (runs `SELECT 1`). |
| `advanced_js_mapping/tests.py` | Smoke tests for readiness, map page, cities API and polygon search. |

## Request path

1. The browser requests `http://localhost:8080/...`. Only Nginx publishes a host port,
   and it is bound to `127.0.0.1`.
2. Nginx serves `/static/...` itself from the read-only `static_files` volume.
3. Nginx proxies every other request over the `frontend` network to Gunicorn at
   `web:8000`. It keeps the original `Host` header so Django's `ALLOWED_HOSTS` and
   CSRF origin checks see `localhost:8080`.
4. Django queries PostGIS at `db:5432` over the `backend` network, which is
   `internal: true`. Neither port 8000 nor port 5432 is published to the host.

## Release steps

All commands run from this directory and always use `-p week10lab -f compose.deploy.yaml`.

```sh
docker compose -p week10lab -f compose.deploy.yaml build web
docker compose -p week10lab -f compose.deploy.yaml up -d db            # wait for healthy
docker compose -p week10lab -f compose.deploy.yaml run --rm web python manage.py migrate
docker compose -p week10lab -f compose.deploy.yaml run --rm web python manage.py collectstatic --noinput
docker compose -p week10lab -f compose.deploy.yaml run --rm web python manage.py populate_cities
docker compose -p week10lab -f compose.deploy.yaml run --rm web python manage.py createsuperuser
docker compose -p week10lab -f compose.deploy.yaml up -d
```

Migrations and static collection are one-off release operations, not part of web
container startup. Health checks gate startup order: `web` waits for a healthy `db`,
and `nginx` waits for a healthy `web`.

## Verification results (1 December 2026)

| Check | Result |
|-------|--------|
| `GET /health/ready/` | 200, `{"status": "ready"}` |
| `HEAD /static/admin/css/base.css` | 200, served by Nginx |
| `HEAD /static/advanced_js_mapping/js/map-interface.js` | 200, served by Nginx |
| `GET /health/ready/` with `Host: unexpected.example` | 400, rejected by Django |
| `GET /advanced-js-mapping/map/` | 200 |
| `GET /admin/login/` | 200 |
| `POST /advanced-js-mapping/api/polygon-search/` (Ireland polygon) | 200 |
| Ports 8000 and 5432 from the host | Not reachable |
| `manage.py test advanced_js_mapping` | 6 tests, OK |
| `restart web`, then reload | 33 cities still present (data lives in `postgis_data`) |
| Released a heading change (build, migrate, collectstatic, `up -d web`, restart nginx) | New heading served |

Note: Lab 10 assumes a Week 9 app with login, a city editor (`city-editor.js`) and
viewer/editor permissions. This project's Week 9 app does not have those features, so
the viewer/editor editing checks do not apply. `map-interface.js` was used for the
application static-asset check instead.

## Changes needed before a cloud deployment

- A real DNS name with trusted TLS termination (for example, Azure Container Apps
  ingress). Update `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`. Set
  `SECURE_PROXY_SSL_HEADER` only behind a proxy that strips client-supplied forwarding
  headers.
- `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, HTTPS redirects and HSTS, enabled
  after HTTPS is verified.
- Secrets in a cloud secret store (for example, Azure Key Vault) with managed
  identities, not a plaintext `.env`.
- Versioned, scanned images in a registry (for example, Azure Container Registry),
  with all dependencies locked and base images pinned by digest. Run the container as
  a non-root user.
- A managed PostgreSQL with PostGIS, private networking, a least-privilege database
  user, and tested backups and restores.
- Static files on object storage or a CDN, using versioned asset names.
- Remove `@csrf_exempt` from `polygon_search` and send the CSRF token from the
  JavaScript client.
- Run `python manage.py check --deploy` with the real settings and fix every warning.
- Monitoring, log redaction, and a rollout/rollback strategy. Compose alone does not
  provide high availability or CI/CD.

## Stopping

```sh
docker compose -p week10lab -f compose.deploy.yaml down      # keeps volumes
```

`down -v` deletes the database and static volumes. Use it only to discard the data on
purpose.
