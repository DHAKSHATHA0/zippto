# 13. System Architecture

## End-to-End Architecture Diagram

```mermaid
flowchart LR
    A["Raw Data (data/*.csv, cost_sheet.json)"] --> B["Phase 1-2 ETL (src/ingestion, src/cleaning)"]
    B --> C["DuckDB Warehouse (zippto_analytics.duckdb) & Processed CSVs"]
    C --> D["Phase 3 SQL Engine (10 Views, 12 Questions)"]
    C --> E["Phase 4 Unit Economics & RCT Engine"]
    E --> F["Phase 5 Customer Intelligence & Forecasting"]
    E --> G["Phase 6 NightOps Simulator (src/nightops)"]
    D --> H["Phase 7 Ask Zippto AI (src/ask_zippto)"]
    F --> H
    G --> H
    C --> I["Phase 8 Streamlit Dashboard (app/)"]
    G --> I
    H --> I
```

## Module Responsibilities
- `config/settings.py`: Canonical paths, launch timestamp (`2026-09-28 00:00:00+05:30`), canonical cities.
- `src/ingestion/` & `src/cleaning/`: Profiling, timestamp normalization, deduplication, city mapping, refund linkage, FK checks, DuckDB load.
- `src/analytics/` & `sql/`: 10 DuckDB views and 12 cross-validated business questions.
- `src/unit_economics/` & `src/experimentation/`: Cost allocation, break-even, sensitivity, ITT hypothesis tests, bootstrap CIs, novelty decay.
- `src/customer_intelligence/` & `src/forecasting/`: Segmentation, cohorts, spillover, 4-model chronological forecasting.
- `src/nightops/`: Evidence-tiered scenario simulator (`scenario_engine.py`).
- `src/ask_zippto/`: Guardrails, intent classifier, read-only SQL validator, NightOps & forecast tools.
- `app/`: Cached data loader, shared `session_state` filters, 9 Streamlit pages.
