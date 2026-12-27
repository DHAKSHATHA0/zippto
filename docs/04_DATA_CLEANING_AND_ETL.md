# 04. Data Cleaning and ETL

Orchestrator: [`src/ingestion/run_etl.py`](../src/ingestion/run_etl.py) | Modules: [`src/cleaning/`](../src/cleaning/) | Tests: [`tests/test_cleaning.py`](../tests/test_cleaning.py), [`tests/test_data_quality.py`](../tests/test_data_quality.py).

## 1. Cleaning Steps & Rationale

1. **Timestamp Normalization ([`normalize_timestamps.py`](../src/cleaning/normalize_timestamps.py))**:
   - `legacy_pos` (`102,224` rows) carries UTC `Z`; converted via `utc=True` → `tz_convert("Asia/Kolkata")`.
   - `app` (`238,025` rows) carries naive IST; localized via `tz_localize("Asia/Kolkata")` (never shifted).
   - Preserves `created_at_raw` and `timestamp_source`; produces `created_at_ist` (`2026-08-03 06:00:31+05:30` to `2026-11-23 05:03:47+05:30`, 0 nulls).
2. **Deduplication ([`deduplicate.py`](../src/cleaning/deduplicate.py))**:
   - Investigates `3,702` duplicate `order_id` groups (`7,404` rows; `0` business-attribute mismatches).
   - Deterministic rule: prefer `app` over `legacy_pos`, then earliest row index. Removes **3,702** extra rows (`3,477` `DELIVERED`, `123` `REFUNDED`, `102` `CANCELLED`; `17` extra `is_test=True`) into `excluded_records.csv`.
3. **City Normalization ([`normalize_cities.py`](../src/cleaning/normalize_cities.py))**:
   - Maps `13` raw variants (`BLR`, `Bangalore`, `bengaluru `, `Bombay`, `mumbai`, `Gurgaon`, `gurugram`, `Hyd`, `hyderabad `, etc.) to `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` (`101,201` rows transformed; `0` unknown cities). Preserves `original_city`.
4. **Test Order Exclusion ([`remove_test_orders.py`](../src/cleaning/remove_test_orders.py))**:
   - Removes `900` unique `is_test=True` orders (`917` raw rows; `870` `DELIVERED`, `30` `CANCELLED`) into `excluded_records.csv`.
5. **Refund Extraction & Linkage ([`process_refunds.py`](../src/cleaning/process_refunds.py))**:
   - Separates `10,005` unique `REFUNDED` rows (`refunds_cleaned.csv`), strips `-R` suffix, verifies `0` orphans, and aggregates positive `refunded_gmv_inr` (`₹3,374,553.45`) in `order_refunds.csv`.
6. **Foreign Key Validation ([`validate_foreign_keys.py`](../src/cleaning/validate_foreign_keys.py))**:
   - Verifies `0` missing `customer_id`, `rider_id`, `store_id`, or `experiment_assignment` FKs on the `325,642` non-test orders.
7. **Analytical Table & DuckDB Load ([`build_analytics_table.py`](../src/cleaning/build_analytics_table.py))**:
   - Filters `cleaned_orders` (`325,642`) to `DELIVERED` (`316,981` rows; `8,661` `CANCELLED` retained separately in `cleaned_orders.csv`).
   - Enriches with `net_gmv`, `order_hour`, `is_night` (`order_hour < 4`), `is_since_launch`, `week_number` (`1–16`), `is_on_time`, `night_enabled`, `experiment_group`, and `rider_cost_per_order`.
   - Writes `data/processed/zippto_analytics.duckdb` and reconciles Pandas vs. DuckDB totals (`PASSED`).

## 2. Execution & Outputs
```powershell
python src/ingestion/run_etl.py
```
Outputs in `data/processed/`: `cleaned_orders.csv` (`325,642`), `analytical_orders.csv` (`316,981`), `refunds_cleaned.csv` (`10,005`), `order_refunds.csv` (`10,005`), `excluded_records.csv` (`4,602`), `data_quality_audit.csv`, `phase2_audit.json`, `zippto_analytics.duckdb`.
