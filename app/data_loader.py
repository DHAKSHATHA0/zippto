"""Centralized cached data-access layer for Zippto NightOps Intelligence."""

import json
from pathlib import Path
from typing import Dict, Optional

import duckdb
import pandas as pd
import streamlit as st

from app.config import PROCESSED_DIR, RAW_FILES


def _safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required dataset not found: {path}")
    return pd.read_csv(path)


@st.cache_data(show_spinner=False)
def load_order_economics() -> pd.DataFrame:
    df = _safe_read_csv(PROCESSED_DIR / "order_economics.csv")
    df["order_date_dt"] = pd.to_datetime(df["order_date"])
    return df


@st.cache_data(show_spinner=False)
def load_customer_features() -> pd.DataFrame:
    return _safe_read_csv(PROCESSED_DIR / "customer_features.csv")


@st.cache_data(show_spinner=False)
def load_customer_segments() -> pd.DataFrame:
    return _safe_read_csv(PROCESSED_DIR / "customer_segments.csv")


@st.cache_data(show_spinner=False)
def load_customer_cohorts() -> pd.DataFrame:
    return _safe_read_csv(PROCESSED_DIR / "customer_cohorts.csv")


@st.cache_data(show_spinner=False)
def load_customer_retention() -> pd.DataFrame:
    return _safe_read_csv(PROCESSED_DIR / "customer_retention.csv")


@st.cache_data(show_spinner=False)
def load_spillover_analysis() -> pd.DataFrame:
    return _safe_read_csv(PROCESSED_DIR / "spillover_analysis.csv")


@st.cache_data(show_spinner=False)
def load_experiment_tables() -> Dict[str, pd.DataFrame]:
    return {
        "user_metrics": _safe_read_csv(PROCESSED_DIR / "experiment_user_metrics.csv"),
        "weekly": _safe_read_csv(PROCESSED_DIR / "experiment_weekly_metrics.csv"),
        "stats": _safe_read_csv(PROCESSED_DIR / "experiment_statistical_results.csv"),
    }


@st.cache_data(show_spinner=False)
def load_phase4_summary() -> Dict:
    p = PROCESSED_DIR / "phase4_summary.json"
    if not p.exists():
        raise FileNotFoundError(f"Required file not found: {p}")
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def load_forecast_tables() -> Dict[str, pd.DataFrame]:
    return {
        "daily": _safe_read_csv(PROCESSED_DIR / "daily_forecast.csv"),
        "city": _safe_read_csv(PROCESSED_DIR / "city_forecast.csv"),
        "hourly": _safe_read_csv(PROCESSED_DIR / "hourly_forecast.csv"),
        "evaluation": _safe_read_csv(PROCESSED_DIR / "forecast_evaluation.csv"),
        "profitability": _safe_read_csv(PROCESSED_DIR / "profitability_forecast.csv"),
    }


@st.cache_data(show_spinner=False)
def load_nightops_tables() -> Dict[str, pd.DataFrame]:
    return {
        "comparison": _safe_read_csv(PROCESSED_DIR / "scenario_comparison.csv"),
        "sensitivity": _safe_read_csv(PROCESSED_DIR / "scenario_sensitivity.csv"),
        "assumptions": _safe_read_csv(PROCESSED_DIR / "scenario_assumptions.csv"),
    }


@st.cache_data(show_spinner=False)
def load_data_quality_audit() -> Dict:
    audit_df = _safe_read_csv(PROCESSED_DIR / "data_quality_audit.csv")
    p = PROCESSED_DIR / "phase2_audit.json"
    if not p.exists():
        raise FileNotFoundError(f"Required file not found: {p}")
    with open(p, "r", encoding="utf-8") as f:
        summary = json.load(f)
    return {"audit_df": audit_df, "summary": summary}


@st.cache_data(show_spinner=False)
def load_stores() -> pd.DataFrame:
    return _safe_read_csv(RAW_FILES["stores"])


@st.cache_data(show_spinner=False)
def query_duckdb_view(view_name: str) -> pd.DataFrame:
    db_path = PROCESSED_DIR / "zippto_analytics.duckdb"
    if not db_path.exists():
        raise FileNotFoundError(f"DuckDB database not found: {db_path}")
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        return con.execute(f"SELECT * FROM {view_name}").fetchdf()
    finally:
        con.close()
