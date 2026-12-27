"""Automated tests for Phase 7 Ask Zippto AI Analyst."""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.ask_zippto.assistant import AskZipptoAssistant
from src.ask_zippto.database_executor import execute_safe_sql
from src.ask_zippto.metric_registry import METRIC_REGISTRY
from src.ask_zippto.sql_validator import validate_sql


def test_metric_registry_complete():
    for key in ["delivered_orders", "net_gmv", "contribution_margin", "experiment_lift", "forecasted_orders", "scenario_contribution_margin"]:
        assert key in METRIC_REGISTRY


def test_sql_safety_validator_rejects_writes_and_injection():
    bad_queries = [
        "DROP TABLE analytical_orders",
        "DELETE FROM analytical_orders WHERE 1=1",
        "SELECT * FROM analytical_orders; DROP TABLE stores;",
        "SELECT * FROM secret_table",
        "SELECT * FROM read_csv_auto('data/orders.csv')",
    ]
    for q in bad_queries:
        ok, _, _ = validate_sql(q)
        assert not ok, f"Validator failed to reject: {q}"

    ok, safe, _ = validate_sql("SELECT * FROM v_night_day_comparison")
    assert ok and "LIMIT 100" in safe
    res = execute_safe_sql(safe)
    assert res["ok"] and len(res["data"]) == 2


def test_ask_zippto_end_to_end_and_followup():
    bot = AskZipptoAssistant()

    r1 = bot.ask("Are night deliveries profitable?")
    assert r1["intent"] == "profitability"
    assert "-714,893.05" in r1["answer"]

    r2 = bot.ask("Which city is losing the most money?")
    assert "Hyderabad" in r2["answer"]

    r3 = bot.ask("Why is it underperforming?")
    assert r3["intent"] == "profitability"
    assert "Hyderabad" in r3["answer"]

    r4 = bot.ask("What happens if we charge ₹30 delivery fees?")
    assert r4["intent"] == "simulation"
    assert "Simulated" in r4["answer"]

    r5 = bot.ask("What is the expected night demand over the next four weeks?")
    assert r5["intent"] == "forecast"
    assert "14,210" in r5["answer"]

    r6 = bot.ask("What is the impact of free delivery in the A/B experiment?")
    assert r6["intent"] == "experiment"
    assert "14.86%" in r6["answer"]

    r7 = bot.ask("What is the weather in Bengaluru today?")
    assert r7["intent"] == "unsupported"
