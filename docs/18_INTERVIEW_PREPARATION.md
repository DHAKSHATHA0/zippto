# 18. Interview Preparation Guide

## A. Project Explanations

- **30-Second Pitch**: "I built Zippto NightOps Intelligence, an end-to-end analytics, experimentation, forecasting, and decision-simulation platform for a 10-minute grocery delivery company evaluating midnight-to-4 AM operations across 4 cities. Analyzing 340K raw orders and a 42K-user RCT, I proved that night delivery loses ₹714.9K (-₹24.36/order) and free delivery's +14.86% lift decays to zero by Week 8 while destroying margin. Using my NightOps simulator, I identified a profitable turnaround—Bengaluru + Mumbai, 00:00–02:00, ₹30 fee—projected at +₹290.4K (+₹23.15/order), deployed in a 9-page Streamlit app with a read-only Text-to-SQL AI analyst."
- **1-Minute / 3-Minute / 5-Minute Walkthrough**: Follow the natural arc: (1) ETL & data quality (UTC→IST, 3,702 dups, -R refunds), (2) Unit economics (22% margin, 896 store-nights), (3) RCT (ITT, bootstrap CIs, novelty decay), (4) Customer cohorts & chronological forecasting, (5) NightOps simulator & Ask Zippto SQL safety.

## B. Difficult Technical Interview Questions & Answers

1. **Why DuckDB instead of PostgreSQL?**  
   Zero-server embedded OLAP columnar engine ideal for analytical aggregations over 317K+ rows directly alongside Pandas/Parquet/CSV, with native `read_only=True` isolation for Ask Zippto and single-file portability for Streamlit Cloud.
2. **Why did you select a 14-day Moving Average instead of XGBoost?**  
   Model selection was strictly driven by out-of-sample chronological RMSE (`18.55` vs `20.88` for XGBoost) on a 42-day/14-day split. Because launch-week novelty decayed over Weeks 1–8, a trailing 14-day day-of-week average adapted faster to the steady state than tree splits on 35 lag rows.
3. **How did you prevent data leakage in forecasting?**  
   Strict chronological 42d/14d split (no random shuffling) and recursive one-step-ahead lag generation in `xgboost_model.py` using only previously predicted values.
4. **How did you validate the A/B test?**  
   User-level ITT aggregation (`N=42,000`) to avoid violating independence across repeat orders, SRM chi-square (`p=0.339`), city balance (`p=0.493`), pre-experiment Weeks 1–8 balance (`p=0.826`), Welch's t-test, Mann-Whitney U, and 2,000-resample user-level bootstrap 95% CIs.
5. **Why does free delivery increase orders (+14.86%) but reduce profitability (-33.13% var CM/user)?**  
   With ₹58 rider cost + ₹7 packaging = ₹65 variable cost, waiving the ₹25 delivery fee removes ₹25 of pure-margin revenue on *all* orders (including inframarginal ones), leaving only ~₹37/order variable margin in treatment vs ~₹62 in control.
6. **How does Ask Zippto prevent SQL injection and hallucinations?**  
   `sql_validator.py` enforces single-statement `SELECT`/`WITH`, blocks all DDL/DML and `read_csv`, restricts `FROM`/`JOIN` to 19 approved tables/views, caps `LIMIT <= 200`, and executes on `duckdb.connect(..., read_only=True)`. Numbers are fetched dynamically and tagged `actual`/`experimental`/`forecasted`/`simulated`.
7. **What happens when no LLM API key is configured?**  
   `sql_generator.py` detects missing env vars and routes seamlessly to `deterministic_fallback` using schema-aware SQL templates and direct NightOps/Forecast tools.
