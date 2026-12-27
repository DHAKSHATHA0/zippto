# Zippto 2.0 — Production & Pilot Deployment Guide

## 1. Environment & Secrets Configuration
Copy `.env.example` to `.env` (never commit `.env`) and set strong production values:
- `APP_ENV=production`
- `AUTH_SECRET_KEY`: >=32-byte cryptographically random secret (`openssl rand -hex 32`). Startup fails if the dev key is used in production.
- `DATABASE_URL`: PostgreSQL 16+ connection string using a dedicated **non-superuser** role (`NOSUPERUSER NOBYPASSRLS`) so Row-Level Security (`FORCE ROW LEVEL SECURITY`) is strictly enforced.
- `ALLOWED_ORIGINS`: Exact HTTPS frontend origin(s), never `*` with credentials.
- `MAX_UPLOAD_MB`: Upload size ceiling (default `25`).

## 2. Database Role & Migrations
```sql
CREATE ROLE zippto_app WITH LOGIN PASSWORD 'strong-random-password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE DATABASE zippto_saas OWNER zippto_app;
```
Run Alembic migrations:
```bash
python -m alembic upgrade head
```
Rollback one revision if required:
```bash
python -m alembic downgrade -1
```

## 3. Container Deployment (Docker Compose)
```bash
docker compose up -d --build
docker compose ps
```
Health & readiness endpoints:
- `GET /api/v1/health` (liveness)
- `GET /api/v1/health/ready` (database + tenant storage readiness)
- `GET /api/v1/health/metrics` (request count, 4xx/5xx counts, avg/max latency)

## 4. Reverse Proxy & HTTPS
Use [nginx.conf.example](file:///c:/Users/DHAKSHATHA%20SELVARAJ/OneDrive/Desktop/zippto-%20night_inteligence/docker/nginx.conf.example) with Let's Encrypt TLS (`TLSv1.2+`), `client_max_body_size` aligned with `MAX_UPLOAD_MB`, and WebSocket upgrade headers for Streamlit.

## 5. Backup & Restoration
> **Important (RLS)**: Because tenant tables enforce `FORCE ROW LEVEL SECURITY` and the application role has `NOBYPASSRLS`, full-database backups must run as a backup/admin role with `BYPASSRLS` (e.g. `postgres`), not `zippto_app`.

Backup PostgreSQL + tenant storage:
```bash
pg_dump -Fc -U postgres -d zippto_saas -f zippto_saas_$(date +%F).dump
tar -czf tenant_data_$(date +%F).tar.gz ./storage/tenant_data
```
Restore:
```bash
pg_restore -U postgres -d zippto_saas --clean --if-exists zippto_saas_YYYY-MM-DD.dump
```
