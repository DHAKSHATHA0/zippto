"""Phase 13.1 Retail Demand Intelligence tests."""

import pandas as pd
from src.demand_intelligence.aggregation import aggregate_demand
from src.demand_intelligence.forecaster import generate_tenant_demand_forecast
from src.demand_intelligence.models import _unconstrained_series
from src.demand_intelligence.readiness import assess_demand_readiness
from tests.saas_test_helpers import make_test_client, register_and_login


def _make_21d_sales() -> pd.DataFrame:
    dates = pd.date_range("2026-10-01", periods=21, freq="D")
    rows = []
    for i, d in enumerate(dates):
        if i == 5:
            # Missing date (no sales on day 5)
            continue
        rows.append({
            "transaction_id": f"T{i}",
            "store_id": "S1",
            "product_id": "P1",
            "category": "Dairy",
            "transaction_timestamp": d.strftime("%Y-%m-%dT10:00:00Z"),
            "quantity": 10 + (i % 3),
            "gross_amount": 100.0,
            "net_amount": 95.0,
            "status": "COMPLETED",
            "currency": "INR",
            "timezone": "Asia/Kolkata",
        })
    # Add 1 return row
    rows.append({
        "transaction_id": "T_RET",
        "store_id": "S1",
        "product_id": "P1",
        "category": "Dairy",
        "transaction_timestamp": "2026-10-10T12:00:00Z",
        "quantity": 2,
        "gross_amount": 20.0,
        "net_amount": -20.0,
        "status": "RETURNED",
        "currency": "INR",
        "timezone": "Asia/Kolkata",
    })
    return pd.DataFrame(rows)


def test_daily_weekly_aggregation_returns_missing_dates_and_stockouts():
    tx = _make_21d_sales()
    inv = pd.DataFrame([
        {"store_id": "S1", "product_id": "P1", "available_quantity": 0, "snapshot_timestamp": "2026-10-06T08:00:00Z"}
    ])

    daily = aggregate_demand(tx, inv, group_cols=[], freq="D")
    assert len(daily) == 21  # missing date filled!
    assert daily["returned_units"].sum() == 2.0
    assert daily["gross_units_sold"].sum() > daily["net_units_sold"].sum()
    assert bool(daily.loc[daily["date"] == "2026-10-06", "is_stockout_day"].iloc[0]) is True

    # Stockout masking prevents 0 from dragging down demand baseline
    unconstrained = _unconstrained_series(daily)
    assert unconstrained[daily["date"] == "2026-10-06"][0] > 0

    weekly = aggregate_demand(tx, inv, group_cols=[], freq="W")
    assert len(weekly) >= 3


def test_insufficient_history_blocks_forecast():
    short_tx = pd.DataFrame([
        {"transaction_id": f"T{i}", "store_id": "S1", "product_id": "P1", "transaction_timestamp": f"2026-10-0{i+1}T10:00:00Z", "quantity": 5, "gross_amount": 50, "net_amount": 50, "currency": "INR"}
        for i in range(5)
    ])
    res = generate_tenant_demand_forecast(short_tx, horizon_days=7)
    assert res["status"] == "BLOCKED_INSUFFICIENT_DATA"
    assert res["readiness"]["is_ready"] is False
    assert res["forecast"] == []


def test_forecast_generation_accuracy_and_tenant_isolation(tmp_path):
    tx = _make_21d_sales()
    res = generate_tenant_demand_forecast(tx, horizon_days=7)
    assert res["status"] == "OK"
    assert len(res["forecast"]) == 7
    assert len(res["evaluation"]) == 4  # <28d so XGBoost is not included
    assert all("wape_pct" in r and "rmse" in r for r in res["evaluation"])

    # API & Tenant Isolation
    with make_test_client(tmp_path) as client:
        owner = register_and_login(client, "dem@co.com", "Demand Owner")
        other = register_and_login(client, "oth@co.com", "Other")
        bid = client.post("/api/v1/businesses", headers=owner["headers"], json={"business_name": "DemCo"}).json()["business_id"]

        csv_bytes = tx.to_csv(index=False).encode("utf-8")
        assert client.post(
            f"/api/v1/businesses/{bid}/imports", headers=owner["headers"],
            data={"dataset_type": "sales_transactions"}, files={"file": ("sales.csv", csv_bytes, "text/csv")},
        ).status_code == 201

        assert client.get(f"/api/v1/businesses/{bid}/demand/readiness", headers=owner["headers"]).json()["readiness"]["is_ready"] is True
        fc_resp = client.get(f"/api/v1/businesses/{bid}/demand/forecast?horizon_days=7", headers=owner["headers"])
        assert fc_resp.status_code == 200
        assert len(fc_resp.json()["forecast"]) == 7
        assert client.get(f"/api/v1/businesses/{bid}/demand/forecast/accuracy", headers=owner["headers"]).status_code == 200

        # Cross-tenant blocked
        assert client.get(f"/api/v1/businesses/{bid}/demand/readiness", headers=other["headers"]).status_code == 403
        assert client.get(f"/api/v1/businesses/{bid}/demand/forecast", headers=other["headers"]).status_code == 403
