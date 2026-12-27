# 05. SQL and Business Analytics

Engine: [`src/analytics/business_questions.py`](../src/analytics/business_questions.py) | Views: [`src/analytics/database.py`](../src/analytics/database.py) | SQL: [`sql/`](../sql/) | Tests: [`tests/test_analytics.py`](../tests/test_analytics.py).

## 1. DuckDB Analytical Views (10 Reusable Views)
`v_executive_kpis`, `v_night_day_comparison`, `v_city_profitability`, `v_hourly_profitability`, `v_store_profitability`, `v_customer_segments`, `v_night_repeat_rate`, `v_experiment_summary`, `v_weekly_performance`, `v_refund_analysis`.

## 2. All 12 Business Questions (SQL + Pandas Cross-Validated)

| Q# | Question | Verified Result | Source View / Query |
| :--- | :--- | :--- | :--- |
| **Q1** | Total delivered orders (16 weeks) | **316,981** | `analytical_orders` |
| **Q2** | Net GMV by city since launch (ranked) | **#1 Bengaluru** `₹32,123,771.74`; **#2 Mumbai** `₹29,164,027.49`; **#3 Gurugram** `₹17,017,372.66`; **#4 Hyderabad** `₹16,815,852.52` | `analytical_orders` (`is_since_launch`) |
| **Q3** | Night-order share since launch | **16.89%** (`29,343 / 173,726`) | `analytical_orders` |
| **Q4** | Average order value (Night vs Day) | **Night**: `₹475.08` \| **Day**: `₹575.30` | `v_night_day_comparison` |
| **Q5** | On-time delivery % (Night vs Day) | **Night**: `80.31%` \| **Day**: `66.58%` | `v_night_day_comparison` |
| **Q6** | Contribution margin/order (Night vs Day) | **Night**: `-₹24.36/order` (`-₹714,893.05`) \| **Day**: `+₹94.88/order` (`+₹13,699,481.55`) | `v_night_day_comparison` |
| **Q7** | Most negative night CM/order city | **Hyderabad** (`-₹54.67/order`, `-₹276,700.42` total) | `v_city_profitability` |
| **Q8** | Night repeat rate | **85.72%** (`7,687 / 8,968` night customers) | `v_night_repeat_rate` |
| **Q9** | Refund rate (Night vs Day) | **Night**: `2.72%` \| **Day**: `1.81%` | `v_night_day_comparison` |
| **Q10** | Duplicate order rows removed | **3,702** | `excluded_records.csv` |
| **Q11** | Raw UTC-stamped timestamp rows | **102,224** | `data/orders.csv` (`created_at LIKE '%Z'`) |
| **Q12** | Experiment night orders/user & lift | **Free Delivery**: `0.7467` \| **Control**: `0.6501` \| **Lift**: **+14.86%** | `v_experiment_summary` |

## 3. Key SQL Example (City Night Contribution Margin — Q7)
```sql
SELECT city, orders, net_gmv_inr, store_cost_inr, contribution_margin_inr, contribution_margin_per_order_inr
FROM v_city_profitability
WHERE day_night = 'Night'
ORDER BY contribution_margin_per_order_inr ASC;
```
Run `python src/analytics/business_questions.py` to refresh all 10 views and CSV exports (`business_answers.csv`, `city_profitability.csv`, `hourly_profitability.csv`, `customer_segments.csv`, `experiment_summary.csv`, `weekly_performance.csv`).
