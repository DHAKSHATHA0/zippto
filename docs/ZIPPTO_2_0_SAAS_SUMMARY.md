# Zippto 2.0 — Multi-Tenant Retail Profit Intelligence SaaS Summary

## Architecture Overview
- **Frontend**: Streamlit `1.48.0` (`app/app.py` + 17 pages in `app/pages/`) with dark-navy enterprise theme (`.streamlit/config.toml`), grouped sidebar navigation (`app/components.py`), and compact expandable filters (`app/filters.py`).
- **Backend**: FastAPI modular monolith (`backend/main.py`) with Argon2id + HS256 JWT + `TokenBlocklist` (`backend/core/security.py`), RBAC (`backend/core/permissions.py`), structured JSON logging + `X-Request-ID` (`backend/core/logging_config.py`), and server-side subscription limits (`backend/services/subscription_service.py`).
- **Database & Tenant Isolation**: PostgreSQL 16+ / SQLAlchemy 2.x / Alembic (`0001_initial_saas_schema` -> `0002_action_recommendations` -> `0003_commercial_readiness`), `FORCE ROW LEVEL SECURITY` on tenant-owned tables, and connection-pool GUC reset on `checkin` (`backend/database/connection.py`).
- **Core Intelligence Engines (`src/` & `backend/`)**:
  - `src/profit_intelligence/`: Canonical retail profitability engine (Gross/Net Sales, COGS, Gross Profit, Operating Profit).
  - `backend/profit_radar/`: Automated margin-leakage detection.
  - `src/demand_intelligence/`: Data readiness, daily/weekly aggregation, chronological model selection.
  - `src/stockout_intelligence/`: Stockout risk, excess/slow-moving/dead stock, inventory aging, turnover, advisory reorder quantities.
  - `src/action_agent/`: `Observe -> Diagnose -> Recommend -> Simulate -> Approve/Reject -> Track` with immutable `ActionAuditEvent` log.
  - `src/nightops/` & `src/ask_zippto/`: Preserved Zippto Night Owl demonstration case study.

## Verification Summary
- **PostgreSQL 18.3 RLS Integration**: Verified clean `alembic upgrade/downgrade/upgrade`, non-superuser `NOBYPASSRLS` role, `FORCE ROW LEVEL SECURITY`, `pg_dump`/`pg_restore`, and pooled connection tenant isolation.
- **Test Suite**: `66 passed` across `tests/` and `src/profit_intelligence/tests/`.
- **Streamlit `AppTest`**: All 18 entrypoints (`app/app.py` + `app/pages/00`–`16`) verified with zero exceptions.
