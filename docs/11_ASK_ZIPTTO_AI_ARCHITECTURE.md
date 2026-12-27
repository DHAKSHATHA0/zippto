# 11. Ask Zippto AI Architecture

Modules: [`src/ask_zippto/`](../src/ask_zippto/) (14 modules) | Tests: [`tests/test_ask_zippto.py`](../tests/test_ask_zippto.py).

## 1. Pipeline & Sequence Diagram

```mermaid
sequenceDiagram
    participant U as User
    participant G as Guardrails & Intent
    participant P as Query Planner
    participant V as SQL Validator (Read-Only)
    participant D as DuckDB / NightOps / Forecast
    participant R as 5-Part Response Generator
    U->>G: Natural-language question (+ follow-up memory)
    G->>P: Intent + entities (city, fee, MOV)
    alt SQL Analytics
        P->>V: Generated SELECT/WITH query
        V->>D: Execute read-only (LIMIT <= 200)
    else NightOps Simulation
        P->>D: Call src/nightops/scenario_engine.py
    else Forecast Retrieval
        P->>D: Read Phase 5 forecast CSVs
    end
    D->>R: Verified rows / simulation / forecast dict
    R-->>U: Direct Answer + Numbers + Interpretation + Limitations + Source
```

## 2. SQL Safety & LLM Fallback
- **`sql_validator.py`**: Rejects multi-statement `;`, write/DDL keywords (`DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, `CREATE`, `ATTACH`, `COPY`, `PRAGMA`), file readers (`read_csv`), and unapproved tables; enforces `LIMIT <= 200`.
- **`database_executor.py`**: Connects with `duckdb.connect(..., read_only=True)`.
- **`sql_generator.py`**: Detects `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `ANTHROPIC_API_KEY` from environment variables; runs in `deterministic_fallback` mode offline with zero loss of core functionality.
- **Metric Registry (`metric_registry.py`)**: Centralizes 14 metrics with `actual`, `experimental`, `forecasted`, and `simulated` tags so simulated results are never presented as actuals.
