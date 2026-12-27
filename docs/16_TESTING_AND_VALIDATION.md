# 16. Testing and Validation

## 1. Automated Pytest Suite (`36 / 36 PASSED`)
Command: `python -m pytest tests/ -v` (`80.01s`).
- [`tests/test_cleaning.py`](../tests/test_cleaning.py) (4 tests): Deduplication, UTC/IST conversion, city mapping, refund/test removal.
- [`tests/test_data_quality.py`](../tests/test_data_quality.py) (4 tests): Raw file immutability (`340,249`), Phase 2 audit counts, DuckDB reconciliation.
- [`tests/test_analytics.py`](../tests/test_analytics.py) (2 tests): All 12 business questions & 10 DuckDB views.
- [`tests/test_phase4.py`](../tests/test_phase4.py) (3 tests): Revenue/refund math, zero-order store-nights, Phase 3–4 reconciliation.
- [`tests/test_phase5.py`](../tests/test_phase5.py) (2 tests): Customer segment reconciliation, chronological CV, forecast intervals.
- [`tests/test_nightops.py`](../tests/test_nightops.py) (10 tests): Baseline reconciliation, refund non-duplication, zero-order & closed-store fixed costs, shorter hours, city exclusions, MOV/fee logic, capacity shortages, sensitivity monotonicity.
- [`tests/test_ask_zippto.py`](../tests/test_ask_zippto.py) (3 tests): Metric registry, SQL injection/write rejection, end-to-end Q&A & follow-up city resolution.
- [`tests/test_dashboard.py`](../tests/test_dashboard.py) (8 tests): Data loader, KPI reconciliation, filters, formatters, forecast freshness, NightOps & Ask Zippto integrations, empty/missing data.

## 2. Streamlit UI Verification (`AppTest`)
`streamlit.testing.v1.AppTest` verified `app/app.py` and all 9 pages (`01_Executive_Overview.py`–`09_Data_Quality.py`) run end-to-end with zero exceptions. Live browser rendering was started outside the sandbox on `http://localhost:8501`.

## 3. Data & Financial Reconciliation (`15 / 15 PASSED`)
Verified in [`reports/phase9_reconciliation.csv`](../reports/phase9_reconciliation.csv) with `0.00` discrepancy across raw CSVs, DuckDB, `order_economics.csv`, and NightOps Scenario G.
