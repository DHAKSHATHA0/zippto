"""Automated tests for Phase 8 Streamlit Dashboard components, filters, and integrations."""

import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.config import check_forecast_freshness
from app.data_loader import (
    _safe_read_csv,
    load_customer_features,
    load_forecast_tables,
    load_order_economics,
    load_stores,
    query_duckdb_view,
)
from app.filters import apply_customer_filters, apply_order_filters
from app.formatters import fmt_inr, fmt_int, fmt_pct
from src.ask_zippto.assistant import AskZipptoAssistant
from src.nightops.scenario_config import ScenarioConfig
from src.nightops.scenario_engine import prepare_base_night_orders, run_scenario


def test_01_02_data_loader_and_kpi_reconciliation():
    kpis = query_duckdb_view("v_executive_kpis").iloc[0]
    oe = load_order_economics()
    assert int(kpis["total_delivered_orders_16w"]) == len(oe) == 316981
    assert abs(float(kpis["net_gmv_since_launch_inr"]) - float(oe[oe["is_since_launch"]]["net_gmv"].sum())) < 1.0


def test_03_04_05_order_filters_city_date_hour():
    oe = load_order_economics()
    filters = {
        "cities": ["Bengaluru"],
        "weeks": (9, 16),
        "day_night": ["Night"],
        "hours": (0, 1),
        "experiment_groups": ["free_delivery", "control"],
        "segments": ["Hybrid", "Day-Only", "Night-Only"],
    }
    sub = apply_order_filters(oe, filters)
    assert not sub.empty
    assert set(sub["city"].unique()) == {"Bengaluru"}
    assert set(sub["order_hour"].unique()).issubset({0, 1})
    assert sub["week_number"].min() >= 9


def test_06_customer_segment_filter():
    cf = load_customer_features()
    filters = {
        "cities": ["Mumbai"],
        "experiment_groups": ["free_delivery", "control"],
        "segments": ["Hybrid"],
    }
    sub = apply_customer_filters(cf, filters)
    assert not sub.empty
    assert set(sub["city"].unique()) == {"Mumbai"}
    assert set(sub["segment"].unique()) == {"Hybrid"}


def test_07_formatters():
    assert fmt_inr(-714893.05, 2) == "-₹714,893.05"
    assert fmt_inr(1234, 0) == "₹1,234"
    assert fmt_pct(16.891, 2) == "16.89%"
    assert fmt_int(316981) == "316,981"
    assert fmt_inr(None) == "—"


def test_08_forecast_freshness_detection():
    fc = load_forecast_tables()["daily"]
    fresh_past = check_forecast_freshness(fc["date"].max(), reference_date=date(2026, 12, 26))
    assert fresh_past["is_historical"] is True
    assert fresh_past["days_since_end"] == 6

    fresh_curr = check_forecast_freshness("2026-12-31", reference_date=date(2026, 12, 26))
    assert fresh_curr["is_historical"] is False


def test_09_nightops_simulator_integration():
    oe = load_order_economics()
    cf = load_customer_features()
    stores = load_stores()
    base_night = prepare_base_night_orders(oe, cf)
    res = run_scenario(
        ScenarioConfig(name="BLR_00_02_Fee30", cities=["Bengaluru", "Mumbai"], operating_hours=[0, 1], delivery_fee_mode="flat", flat_delivery_fee_inr=30.0),
        base_night,
        stores,
    )
    assert res["summary"]["is_profitable"] is True


def test_10_ask_zippto_integration():
    bot = AskZipptoAssistant()
    res = bot.ask("Which city has the worst night margin?")
    assert "Hyderabad" in res["answer"]


def test_11_12_empty_data_and_missing_file_handling():
    oe = load_order_economics()
    empty_filters = {
        "cities": [],
        "weeks": (9, 16),
        "day_night": ["Night"],
        "hours": (0, 3),
        "experiment_groups": ["free_delivery"],
        "segments": ["Hybrid"],
    }
    sub = apply_order_filters(oe, empty_filters)
    assert sub.empty

    with pytest.raises(FileNotFoundError):
        _safe_read_csv(Path("nonexistent_dir/missing_file.csv"))
