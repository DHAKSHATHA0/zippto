# 03. Dataset and Data Dictionary

Source profiler: [`src/ingestion/profile_data.py`](../src/ingestion/profile_data.py) | Output: `data/processed/phase1_profile.json`. Raw files in `data/` are never modified.

## 1. Input File Inventory

| File | Rows | Cols | Primary Key | Role |
| :--- | ---: | ---: | :--- | :--- |
| `data/orders.csv` | 340,249 | 15 | `order_id` (post-dedup) | Orders, cancellations, and `-R` refunds over 16 weeks |
| `data/customers.csv` | 42,000 | 3 | `customer_id` | Customer city and `signup_date` (`2025-06-30` to `2026-08-03`) |
| `data/stores.csv` | 28 | 3 | `store_id` | 7 stores/city; 16 `night_enabled=True` (4/city) |
| `data/riders.csv` | 240 | 2 | `rider_id` | 60 riders per city |
| `data/experiment_assignment.csv` | 42,000 | 3 | `customer_id` | `free_delivery` (21,098) vs `control` (20,902), `assigned_at=2026-09-28` |
| `data/cost_rider_by_hour.csv` | 24 | 2 | `hour` | ₹58 (0–3h), ₹42 (4–5h, 22–23h), ₹34 (6–21h) |
| `data/cost_sheet.json` | — | 4 keys | — | 22% goods margin, ₹7 packaging, ₹2,300/store-night |
| `data/questions.md` & `data/README.md` | — | — | — | Business definitions and 12 analytical questions |

## 2. `orders.csv` Schema & Raw Quality Profile

| Column | Type | Nulls | Unique | Values / Range & Quality Issues |
| :--- | :--- | ---: | ---: | :--- |
| `order_id` | string | 0 | 336,547 | `O0000000`–`O0336546` + `-R` refunds; 3,702 duplicate IDs (7,404 rows) |
| `customer_id` | string | 0 | 40,403 | 917 test rows do not exist in `customers.csv` |
| `store_id` | string | 0 | 28 | 100% FK match to `stores.csv` |
| `rider_id` | string | 0 | 240 | 100% FK match to `riders.csv` |
| `city` | string | 0 | 13 | 13 raw variants (`BLR`, `Bangalore`, `bengaluru `, `Bombay`, `Hyd`, etc.) |
| `created_at` | string | 0 | 333,070 | Mixed `legacy_pos` UTC (`...Z`, 102,224 rows) & `app` naive IST (238,025 rows) |
| `source_system` | string | 0 | 2 | `app` (238,025), `legacy_pos` (102,224) |
| `status` | string | 0 | 3 | `DELIVERED` (321,328), `REFUNDED` (10,128), `CANCELLED` (8,793) |
| `gmv` | float64 | 0 | 105,242 | `-3166.67` to `4088.40` (negative only for `REFUNDED` rows) |
| `discount` | float64 | 0 | 5,120 | `0.0` to `75.0` |
| `delivery_fee` | float64 | 0 | 3 | `0.0`, `15.0`, `25.0` |
| `promo_code` | string | 280,899 | 2 | `SAVE15` (53,726), `NIGHT15` (5,624) |
| `promised_minutes` | int64 | 0 | 2 | `10` (307,854), `15` (32,395) |
| `delivered_minutes` | float64 | 18,921 | 24 | `4.0` to `27.0`; null only for `CANCELLED` (8,793) and `REFUNDED` (10,128) |
| `is_test` | bool | 0 | 2 | `False` (339,332), `True` (917) |

## 3. Data Relationship Diagram

```mermaid
erDiagram
    customers ||--o{ orders : "customer_id"
    customers ||--|| experiment_assignment : "customer_id"
    stores ||--o{ orders : "store_id"
    riders ||--o{ orders : "rider_id"
    cost_rider_by_hour ||--o{ orders : "order_hour = hour"
    orders ||--o| order_refunds : "order_id = original_order_id"
```
