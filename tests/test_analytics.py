"""Automated tests for Phase 3 SQL analytics views and 12 business questions."""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.analytics.business_questions import compute_all_business_questions
from src.analytics.database import get_connection


def test_all_12_business_questions_reconcile():
    answers = compute_all_business_questions()
    assert len(answers) == 12
    assert all(a["validation_status"] == "PASSED" for a in answers)


def test_duckdb_views_exist_and_nonempty():
    views = [
        "v_executive_kpis",
        "v_night_day_comparison",
        "v_city_profitability",
        "v_hourly_profitability",
        "v_store_profitability",
        "v_customer_segments",
        "v_night_repeat_rate",
        "v_experiment_summary",
        "v_weekly_performance",
        "v_refund_analysis",
    ]
    con = get_connection(read_only=True)
    try:
        for v in views:
            cnt = con.execute(f"SELECT COUNT(*) FROM {v}").fetchone()[0]
            assert cnt > 0, f"View {v} returned 0 rows"
    finally:
        con.close()
