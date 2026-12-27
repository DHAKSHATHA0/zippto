# 14. Setup and Reproduction Guide

## 1. Prerequisites
- Python `3.11+` (verified on Python `3.13.6`)
- Windows PowerShell or Unix shell

## 2. Installation
```powershell
python -m pip install -r requirements.txt
```
Optional LLM configuration: copy `.env.example` to `.env` and set `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `ANTHROPIC_API_KEY`. If unset, Ask Zippto runs in `deterministic_fallback` mode.

## 3. Full End-to-End Reproduction Order
```powershell
# Phase 1: Profile raw dataset
python src/ingestion/profile_data.py

# Phase 2: Run ETL & build DuckDB warehouse
python src/ingestion/run_etl.py

# Phase 3: Create 10 DuckDB views & answer 12 business questions
python src/analytics/business_questions.py

# Phase 4: Run Unit Economics & A/B Experimentation engines
python src/experimentation/experiment_report.py

# Phase 5: Run Customer Intelligence & 4-Week Forecasting
python src/forecasting/profitability_forecast.py

# Phase 6: Run 15 NightOps Simulator scenarios & sensitivity
python src/nightops/simulation_runner.py

# Phase 7: Verify Ask Zippto AI Analyst
python src/ask_zippto/assistant.py

# Phase 9: Run full 36-test Pytest suite
python -m pytest tests/ -v

# Phase 10: Regenerate PDF reports
python reports/build_pdfs.py

# Phase 8: Launch Streamlit dashboard
streamlit run app/app.py
```
