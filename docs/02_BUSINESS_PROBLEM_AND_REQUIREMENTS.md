# 02. Business Problem and Requirements

## Business Context
Zippto operates 28 dark stores (7 per city) across Bengaluru, Mumbai, Gurugram, and Hyderabad. On **28 September 2026 (Week 9 Monday, 00:00 IST)**, Zippto launched **Night Owl** overnight delivery (00:00 to before 04:00 IST) at 16 night-enabled stores (4 per city), while continuing standard daytime operations (04:00–24:00 IST) across all 28 stores.

Simultaneously, all **42,000** registered customers were randomly assigned (`2026-09-28`) into two experiment arms:
- **`free_delivery` (21,098 users)**: ₹0 delivery fee on night orders.
- **`control` (20,902 users)**: Standard ₹25 delivery fee on night orders.

## Core Definitions (`data/questions.md`)
- **Night**: Orders placed between `00:00` and before `04:00` IST (`order_hour < 4`). Everything else is **Day**.
- **Since Launch**: Orders placed on or after `2026-09-28 00:00:00+05:30` (Weeks 9–16, spanning 56 nights through `2026-11-22`).
- **Pre-Launch**: Weeks 1–8 (`2026-08-03` to `2026-09-27`).
- **Cleaned Data**: Unique non-test `DELIVERED` orders with canonical cities, IST timestamps, and `-R` refund rows linked without double-counting.

## The 7 Management Questions & 12 Analytical Questions
Management needed to determine:
1. Is night delivery profitable?
2. Which cities and hours generate losses?
3. Does free delivery increase customer demand?
4. Does night delivery improve customer retention?
5. Does night delivery create additional daytime orders?
6. What operational changes would improve profitability?
7. What will night demand and profitability look like over the next four weeks?

These map directly to the 12 standardized SQL questions in `data/questions.md` (documented with SQL and results in [05_SQL_AND_BUSINESS_ANALYTICS.md](05_SQL_AND_BUSINESS_ANALYTICS.md)).
