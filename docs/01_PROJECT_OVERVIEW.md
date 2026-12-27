# 01. Project Overview

## What is Zippto?
Zippto is a 10-minute quick-commerce grocery delivery company operating across four Indian metropolitan markets: **Bengaluru, Mumbai, Gurugram, and Hyderabad**.

## What is Zippto NightOps Intelligence?
**Zippto NightOps Intelligence** is an end-to-end, production-grade business intelligence, unit economics, experimentation, demand forecasting, simulation, and conversational AI platform built to evaluate whether Zippto's **midnight-to-4 AM (00:00–04:00 IST)** delivery service creates sustainable economic value or destroys margin.

## Business Problem
Eight weeks prior to analysis (launch on **28 September 2026, 00:00 IST**), Zippto enabled 16 dark stores (4 per city) for overnight delivery and ran a 42,000-customer randomized A/B test (`free_delivery` vs. `control`). Leadership needed rigorous answers on profitability, city/hour losses, free-delivery causality, customer retention, daytime spillover, 4-week demand, and operational turnarounds.

## End-to-End Capabilities
1. **Reproducible ETL & Data Quality (`src/ingestion/`, `src/cleaning/`)**: Cleans 340,249 raw order rows into 316,981 canonical delivered orders in a DuckDB analytical warehouse (`data/processed/zippto_analytics.duckdb`).
2. **SQL Analytics Engine (`src/analytics/`, `sql/`)**: 10 reusable DuckDB views answering all 12 core business questions, cross-validated against Pandas.
3. **Unit Economics & A/B Experimentation (`src/unit_economics/`, `src/experimentation/`)**: Order-level contribution margin accounting (including 896 store-nights), break-even analysis, sensitivity, user-level ITT hypothesis tests, bootstrap 95% CIs, and weekly novelty decay.
4. **Customer Intelligence & 4-Week Forecasting (`src/customer_intelligence/`, `src/forecasting/`)**: Mutually exclusive customer segments, cohort retention, spillover analysis, and 4-model chronological forecasting.
5. **NightOps Decision Simulator (`src/nightops/`)**: Interactive scenario engine evaluating 15 operational, pricing, MOV, and targeting strategies.
6. **Ask Zippto AI Analyst (`src/ask_zippto/`)**: Read-only Text-to-SQL + NightOps + Forecast conversational assistant with deterministic offline fallback.
7. **9-Page Streamlit Dashboard (`app/`)**: Dark-navy enterprise BI application (`streamlit run app/app.py`).

## Headline Results (Audited)
- **Night Profitability (Actuals, 56 nights)**: **-₹714,893.05** contribution margin (**-₹24.36/order**) across 29,343 night orders, vs. **+₹94.88/order** during daytime.
- **Free Delivery A/B Test (`N=42,000`, ITT)**: **+14.86%** lift in night orders/assigned user (`p = 1.66e-10`), but decays from **+36.57%** (Week 1) to **-0.03%** (Week 8) and reduces variable margin by **-₹12.73/assigned user** (`-33.13%`).
- **NightOps Optimal Strategy (Simulated Scenario G)**: Operating **Bengaluru + Mumbai** during **00:00–02:00 IST** with a **₹30 delivery fee** yields **+₹290,388.56** CM (**+₹23.15/order**) across 12,544.5 simulated orders.

## Technology Stack
- **Data & SQL**: Python 3.13, Pandas, NumPy, DuckDB
- **Statistics & ML**: SciPy, Statsmodels, Scikit-learn, XGBoost
- **Visualization & UI**: Streamlit (`1.48+`), Plotly, Matplotlib, ReportLab
- **Testing**: Pytest (36 automated tests + `AppTest` UI verification)
