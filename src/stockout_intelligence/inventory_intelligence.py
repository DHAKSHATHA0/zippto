"""Unified, batch-optimized Retail Inventory Intelligence engine (Phase 13.1 + 13.2 + Batch A)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional
import numpy as np
import pandas as pd

from src.demand_intelligence.aggregation import aggregate_demand
from src.demand_intelligence.forecaster import generate_tenant_demand_forecast
from src.profit_intelligence.revenue_engine import CENT
from src.stockout_intelligence.schemas import InventoryIntelligenceItem, InventoryIntelligenceSummary

STALE_SNAPSHOT_DAYS = 7
STOCKOUT_CAPTURE_RATE = 0.70


def _dec(val: float) -> Decimal:
    return Decimal(str(val)).quantize(CENT, rounding=ROUND_HALF_UP)


def _aging_bucket(age_days: Optional[int]) -> str:
    if age_days is None:
        return "UNKNOWN"
    if age_days <= 30:
        return "0-30d"
    if age_days <= 60:
        return "31-60d"
    if age_days <= 90:
        return "61-90d"
    return "90+d"


def evaluate_inventory_intelligence(
    tx_df: pd.DataFrame,
    inv_df: pd.DataFrame,
    business_id: str,
    currency: str = "INR",
    gross_margin_rate: float = 0.25,
    planning_horizon_days: int = 30,
    review_period_days: int = 7,
    annual_carrying_cost_rate: Decimal = Decimal("0.20"),
    slow_moving_velocity_threshold: float = 0.25,
    dead_stock_min_observation_days: int = 30,
    dead_stock_days_since_last_sale: int = 30,
    default_lead_time_days: Optional[float] = None,
    default_safety_stock_days: float = 2.0,
    reference_time: Optional[datetime] = None,
    store_id: Optional[str] = None,
    product_id: Optional[str] = None,
    category: Optional[str] = None,
    risk_level: Optional[str] = None,
    velocity_status: Optional[str] = None,
) -> Dict:
    """
    Batch-optimized unified inventory intelligence across all (store_id, product_id) pairs:
    - Stockout Risk & Coverage
    - Excess Inventory
    - Slow-Moving & Dead Stock (protects new products)
    - Inventory Aging (uses receipt/lot date if available, else labels snapshot estimate)
    - Turnover, DIO & Financial Impact (Decimal)
    - Advisory Reorder Quantity (Reorder Position = Available + Incoming - Reserved)
    """
    ref_dt = reference_time or datetime.now(timezone.utc)
    if ref_dt.tzinfo is None:
        ref_dt = ref_dt.replace(tzinfo=timezone.utc)

    # Pre-group sales, inventory, and batch daily demand once (eliminates O(N*M) scans)
    tx_groups: Dict[tuple, pd.DataFrame] = {}
    daily_groups: Dict[tuple, pd.DataFrame] = {}
    pairs = set()
    if tx_df is not None and not tx_df.empty and {"store_id", "product_id"}.issubset(tx_df.columns):
        tx_work = tx_df.copy()
        tx_work["_sid"] = tx_work["store_id"].astype(str)
        tx_work["_pid"] = tx_work["product_id"].astype(str)
        for (s, p), grp in tx_work.groupby(["_sid", "_pid"]):
            tx_groups[(s, p)] = grp
            pairs.add((s, p))
        batch_daily = aggregate_demand(tx_df, inv_df, group_cols=["store_id", "product_id"], freq="D")
        if not batch_daily.empty:
            batch_daily["_sid"] = batch_daily["store_id"].astype(str)
            batch_daily["_pid"] = batch_daily["product_id"].astype(str)
            for (s, p), dgrp in batch_daily.groupby(["_sid", "_pid"]):
                daily_groups[(s, p)] = dgrp

    latest_inv: Dict[tuple, dict] = {}
    if inv_df is not None and not inv_df.empty and {"store_id", "product_id"}.issubset(inv_df.columns):
        inv_work = inv_df.copy()
        inv_work["_sid"] = inv_work["store_id"].astype(str)
        inv_work["_pid"] = inv_work["product_id"].astype(str)
        if "snapshot_timestamp" in inv_work.columns:
            inv_work["_ts"] = pd.to_datetime(inv_work["snapshot_timestamp"], utc=True, errors="coerce")
            inv_work = inv_work.sort_values("_ts")
        else:
            inv_work["_ts"] = pd.NaT
        for (s, p), grp in inv_work.groupby(["_sid", "_pid"]):
            latest_inv[(s, p)] = grp.iloc[-1].to_dict()
            pairs.add((s, p))

    items: List[InventoryIntelligenceItem] = []
    total_annualized_cogs = Decimal("0.00")

    for s_id, p_id in sorted(pairs):
        if store_id and s_id != store_id:
            continue
        if product_id and p_id != product_id:
            continue

        sub_tx = tx_groups.get((s_id, p_id), pd.DataFrame())
        cat_val = str(sub_tx["category"].iloc[0]) if (not sub_tx.empty and "category" in sub_tx.columns) else ""
        if category and cat_val != category:
            continue
        p_name = str(sub_tx["product_name"].iloc[0]) if (not sub_tx.empty and "product_name" in sub_tx.columns) else p_id

        warnings: List[str] = []
        inv_row = latest_inv.get((s_id, p_id))

        avail_qty: Optional[float] = None
        reserved_qty: Optional[float] = None
        curr_qty: Optional[float] = None
        incoming_qty = 0.0
        snap_ts_str: Optional[str] = None
        is_stale = False
        lead_time: Optional[float] = default_lead_time_days
        safety_stock = 0.0
        moq = 1.0
        order_mult = 1.0
        inv_unit_cost: Optional[Decimal] = None
        age_days: Optional[int] = None
        aging_src = "unavailable"

        if inv_row is None or pd.isna(inv_row.get("available_quantity")):
            warnings.append("Missing inventory snapshot; cannot assume zero stock.")
        else:
            avail_qty = float(inv_row["available_quantity"])
            reserved_qty = float(inv_row["reserved_quantity"]) if pd.notna(inv_row.get("reserved_quantity")) else 0.0
            incoming_qty = float(inv_row["confirmed_incoming_stock"]) if pd.notna(inv_row.get("confirmed_incoming_stock")) else 0.0
            curr_qty = avail_qty + reserved_qty
            if avail_qty < 0:
                warnings.append(f"Negative available inventory ({avail_qty}); data anomaly detected.")
            snap_ts = inv_row.get("_ts")
            if pd.notna(snap_ts):
                snap_ts_str = snap_ts.isoformat()
                if (ref_dt - snap_ts.to_pydatetime()).days > STALE_SNAPSHOT_DAYS:
                    is_stale = True
                    warnings.append(f"Inventory snapshot is stale (>{STALE_SNAPSHOT_DAYS} days old).")
            if pd.notna(inv_row.get("supplier_lead_time_days")):
                lead_time = float(inv_row["supplier_lead_time_days"])
            if pd.notna(inv_row.get("safety_stock")):
                safety_stock = float(inv_row["safety_stock"])
            if pd.notna(inv_row.get("moq")):
                moq = max(1.0, float(inv_row["moq"]))
            if pd.notna(inv_row.get("order_multiple")):
                order_mult = max(1.0, float(inv_row["order_multiple"]))
            if pd.notna(inv_row.get("unit_cost")):
                inv_unit_cost = _dec(float(inv_row["unit_cost"]))

            # Aging: receipt/lot date if present, else explicit snapshot estimate
            lot_col = "receipt_date" if pd.notna(inv_row.get("receipt_date")) else ("lot_date" if pd.notna(inv_row.get("lot_date")) else None)
            if lot_col:
                lot_dt = pd.to_datetime(inv_row[lot_col], utc=True, errors="coerce")
                if pd.notna(lot_dt):
                    age_days = max(0, int((ref_dt - lot_dt.to_pydatetime()).days))
                    aging_src = "receipt_lot_date"
            elif pd.notna(snap_ts):
                age_days = max(0, int((ref_dt - snap_ts.to_pydatetime()).days))
                aging_src = "snapshot_estimate_no_lot_data"

        lead_time_known = lead_time is not None and lead_time > 0
        if not lead_time_known:
            warnings.append("Supplier lead time is unknown; replenishment threshold cannot be verified.")

        # Unit cost from transactions if not on inventory
        if inv_unit_cost is None and not sub_tx.empty and "unit_cost" in sub_tx.columns:
            uc_series = pd.to_numeric(sub_tx["unit_cost"], errors="coerce").dropna()
            if not uc_series.empty:
                inv_unit_cost = _dec(float(uc_series.iloc[-1]))

        # Demand & velocity
        avg_daily_demand: Optional[float] = None
        fc_daily_demand: Optional[float] = None
        demand_source = "insufficient"
        uncertainty_high_factor = 1.0
        obs_days = 0
        days_since_sale: Optional[int] = None
        period_cogs = Decimal("0.00")

        if not sub_tx.empty:
            daily_agg = daily_groups.get((s_id, p_id), pd.DataFrame())
            if not daily_agg.empty:
                min_d = pd.to_datetime(daily_agg["date"].min())
                max_d = pd.to_datetime(daily_agg["date"].max())
                obs_days = int((max_d - min_d).days) + 1
                in_stock = daily_agg[~daily_agg["is_stockout_day"].astype(bool)]
                valid_days = obs_days if len(in_stock) == len(daily_agg) else max(1, obs_days - int(daily_agg["is_stockout_day"].sum()))
                total_net = float(in_stock["net_units_sold"].sum()) if not in_stock.empty else float(daily_agg["net_units_sold"].sum())
                avg_daily_demand = round(total_net / max(1, valid_days), 4)

                pos_sales = daily_agg[daily_agg["net_units_sold"] > 0]
                if not pos_sales.empty:
                    last_sale_dt = pd.to_datetime(pos_sales["date"].max(), utc=True).to_pydatetime()
                    days_since_sale = max(0, int((ref_dt - last_sale_dt).days))

            if inv_unit_cost is not None:
                qty_sum = float(pd.to_numeric(sub_tx.get("quantity", 0), errors="coerce").fillna(0).sum())
                period_cogs = (Decimal(str(qty_sum)) * inv_unit_cost).quantize(CENT, rounding=ROUND_HALF_UP)

            if avail_qty is not None and lead_time_known and obs_days >= 14:
                fc_res = generate_tenant_demand_forecast(sub_tx, inv_df, horizon_days=14)
                if fc_res["status"] == "OK" and fc_res["forecast"]:
                    fc_vals = [r["predicted_units"] for r in fc_res["forecast"]]
                    upper_vals = [r["upper_bound"] for r in fc_res["forecast"]]
                    fc_daily_demand = round(float(np.mean(fc_vals)), 4)
                    demand_source = "forecast"
                    if fc_daily_demand > 0:
                        uncertainty_high_factor = max(1.0, float(np.mean(upper_vals)) / fc_daily_demand)
                elif avg_daily_demand is not None:
                    fc_daily_demand = avg_daily_demand
                    demand_source = "zero_demand" if avg_daily_demand == 0 else "historical_fallback"
            elif avg_daily_demand is not None:
                fc_daily_demand = avg_daily_demand
                demand_source = "zero_demand" if avg_daily_demand == 0 else "historical_fallback"

        # Stockout Risk + Excess + Reorder Position
        days_inv: Optional[float] = None
        stockout_date_str: Optional[str] = None
        lt_demand: Optional[float] = None
        reorder_thresh: Optional[float] = None
        r_level = "INSUFFICIENT_DATA"
        explanation = ""
        is_excess = False
        excess_units = 0.0
        reorder_pos: Optional[float] = None
        target_stk: Optional[float] = None
        suggested_roq: Optional[float] = None

        if avail_qty is not None:
            reorder_pos = round(avail_qty + incoming_qty - (reserved_qty or 0.0), 2)

        if avail_qty is not None and avail_qty <= 0:
            r_level = "CRITICAL"
            days_inv = 0.0
            stockout_date_str = ref_dt.strftime("%Y-%m-%d")
            explanation = "Available inventory is zero or negative (already stocked out)."
        elif avail_qty is None or fc_daily_demand is None:
            r_level = "INSUFFICIENT_DATA"
            explanation = "Missing inventory or demand history prevents reliable risk classification."
        elif fc_daily_demand == 0:
            r_level = "LOW"
            days_inv = None
            explanation = "Zero observed/forecasted demand with positive stock on hand."
            if obs_days >= dead_stock_min_observation_days:
                is_excess = True
                excess_units = round(avail_qty, 2)
        else:
            days_inv = round(avail_qty / fc_daily_demand, 2)
            stockout_date_str = (ref_dt + timedelta(days=int(np.floor(days_inv)))).strftime("%Y-%m-%d")
            if not lead_time_known:
                r_level = "INSUFFICIENT_DATA"
                explanation = f"Estimated {days_inv:.1f} days of stock, but supplier lead time is unknown."
            else:
                lt_demand = round(fc_daily_demand * lead_time, 2)
                if safety_stock == 0.0:
                    safety_stock = round(fc_daily_demand * default_safety_stock_days, 2)
                reorder_thresh = round(lt_demand + safety_stock, 2)
                effective_days = avail_qty / (fc_daily_demand * min(1.3, uncertainty_high_factor))
                if days_inv < lead_time:
                    r_level = "CRITICAL"
                    explanation = f"Expected stockout in {days_inv:.1f}d before {lead_time:.1f}d lead time."
                elif avail_qty <= reorder_thresh or effective_days < lead_time:
                    r_level = "HIGH"
                    explanation = f"Available stock ({avail_qty:.1f}) is at or below reorder threshold ({reorder_thresh:.1f})."
                elif avail_qty <= reorder_thresh * 1.5 or is_stale:
                    r_level = "MEDIUM"
                    explanation = f"Coverage ({days_inv:.1f}d) is limited or snapshot is stale."
                else:
                    r_level = "LOW"
                    explanation = f"Inventory coverage ({days_inv:.1f}d) is adequate above threshold ({reorder_thresh:.1f})."

                # Excess check (requires exceeding horizon + lead time + safety stock)
                horizon_req = fc_daily_demand * (planning_horizon_days + lead_time) + safety_stock
                if avail_qty > horizon_req and days_inv > (planning_horizon_days + lead_time):
                    is_excess = True
                    excess_units = round(avail_qty - horizon_req, 2)

                # Advisory Reorder Quantity
                target_stk = round(fc_daily_demand * (lead_time + review_period_days) + safety_stock, 2)
                raw_roq = max(0.0, target_stk - (reorder_pos or 0.0))
                if raw_roq > 0:
                    rounded = np.ceil(raw_roq / order_mult) * order_mult
                    suggested_roq = float(max(moq, rounded))
                else:
                    suggested_roq = 0.0

        # Velocity status (Slow-moving / Dead Stock — protects new products)
        if avail_qty is None:
            vel_status = "INSUFFICIENT_DATA"
        elif obs_days < dead_stock_min_observation_days and (avg_daily_demand or 0.0) == 0.0:
            vel_status = "NEW_PRODUCT"
        elif (
            avail_qty > 0
            and obs_days >= dead_stock_min_observation_days
            and (fc_daily_demand or 0.0) == 0.0
            and (days_since_sale is None or days_since_sale >= dead_stock_days_since_last_sale)
        ):
            vel_status = "DEAD_STOCK"
        elif avail_qty > 0 and (avg_daily_demand or 0.0) <= slow_moving_velocity_threshold:
            vel_status = "SLOW_MOVING"
        else:
            vel_status = "ACTIVE"

        # Decimal Financial Valuation, Carrying Cost, Turnover & DIO
        rec_val, exc_val, ann_carry, exc_carry, wc_rel = None, None, None, None, None
        turnover, dio = None, None
        if inv_unit_cost is not None and avail_qty is not None and avail_qty >= 0:
            rec_val = (Decimal(str(avail_qty)) * inv_unit_cost).quantize(CENT, rounding=ROUND_HALF_UP)
            exc_val = (Decimal(str(excess_units)) * inv_unit_cost).quantize(CENT, rounding=ROUND_HALF_UP)
            ann_carry = (rec_val * annual_carrying_cost_rate).quantize(CENT, rounding=ROUND_HALF_UP)
            exc_carry = (exc_val * annual_carrying_cost_rate).quantize(CENT, rounding=ROUND_HALF_UP)
            wc_rel = exc_val
            if obs_days > 0 and rec_val > Decimal("0.00"):
                ann_cogs = period_cogs * (Decimal("365") / Decimal(str(obs_days)))
                total_annualized_cogs += ann_cogs
                if ann_cogs > Decimal("0.00"):
                    turnover = round(float(ann_cogs / rec_val), 2)
                    dio = round(365.0 / turnover, 1)

        # Stockout Financial Exposure
        est_lost_units, est_lost_sales, est_lost_gp, est_lost_cm = None, None, None, None
        if r_level in ("CRITICAL", "HIGH") and fc_daily_demand and fc_daily_demand > 0 and lead_time_known and not sub_tx.empty:
            gap_days = max(0.0, lead_time - (days_inv or 0.0))
            if gap_days > 0:
                est_lost_units = round(gap_days * fc_daily_demand * STOCKOUT_CAPTURE_RATE, 2)
                avg_price = float(
                    pd.to_numeric(sub_tx.get("net_amount", sub_tx.get("gross_amount", 0)), errors="coerce").sum()
                    / max(1.0, float(pd.to_numeric(sub_tx.get("quantity", 1), errors="coerce").sum()))
                )
                est_lost_sales = round(est_lost_units * avg_price, 2)
                est_lost_gp = round(est_lost_sales * gross_margin_rate, 2)
                est_lost_cm = est_lost_gp

        if risk_level and r_level != risk_level:
            continue
        if velocity_status and vel_status != velocity_status:
            continue

        items.append(InventoryIntelligenceItem(
            store_id=s_id,
            product_id=p_id,
            product_name=p_name,
            category=cat_val,
            current_inventory=curr_qty,
            available_quantity=avail_qty,
            reserved_quantity=reserved_qty,
            confirmed_incoming_stock=incoming_qty,
            last_snapshot_timestamp=snap_ts_str,
            is_stale_snapshot=is_stale,
            average_daily_demand=avg_daily_demand,
            forecast_daily_demand=fc_daily_demand,
            demand_source=demand_source,
            supplier_lead_time_days=lead_time,
            lead_time_known=lead_time_known,
            safety_stock_units=round(safety_stock, 2),
            days_of_inventory=days_inv,
            expected_stockout_date=stockout_date_str,
            lead_time_demand=lt_demand,
            reorder_threshold=reorder_thresh,
            risk_level=r_level,
            explanation=explanation,
            data_quality_warnings=warnings,
            estimated_lost_units=est_lost_units,
            estimated_lost_sales=est_lost_sales,
            estimated_lost_gross_profit=est_lost_gp,
            estimated_lost_contribution_margin=est_lost_cm,
            is_excess=is_excess,
            excess_units=excess_units,
            velocity_status=vel_status,
            days_since_last_sale=days_since_sale,
            observation_days=obs_days,
            inventory_age_days=age_days,
            aging_bucket=_aging_bucket(age_days),
            aging_source=aging_src,
            unit_cost=inv_unit_cost,
            recorded_inventory_value=rec_val,
            excess_inventory_value=exc_val,
            annual_carrying_cost=ann_carry,
            excess_carrying_cost=exc_carry,
            potential_working_capital_release=wc_rel,
            inventory_turnover=turnover,
            days_inventory_outstanding=dio,
            reorder_position=reorder_pos,
            target_stock=target_stk,
            suggested_reorder_qty=suggested_roq,
            moq=moq,
            order_multiple=order_mult,
        ))

    severity_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "INSUFFICIENT_DATA": 3, "LOW": 4}
    items.sort(key=lambda x: (severity_rank.get(x.risk_level, 5), x.days_of_inventory if x.days_of_inventory is not None else 9999))

    counts = {lvl: sum(1 for i in items if i.risk_level == lvl) for lvl in severity_rank}
    tot_rec = sum((i.recorded_inventory_value or Decimal("0.00")) for i in items)
    tot_exc = sum((i.excess_inventory_value or Decimal("0.00")) for i in items)
    tot_carry = sum((i.annual_carrying_cost or Decimal("0.00")) for i in items)
    tot_wc = sum((i.potential_working_capital_release or Decimal("0.00")) for i in items)

    port_turnover = round(float(total_annualized_cogs / tot_rec), 2) if tot_rec > Decimal("0.00") and total_annualized_cogs > Decimal("0.00") else None
    port_dio = round(365.0 / port_turnover, 1) if port_turnover else None

    summary = InventoryIntelligenceSummary(
        business_id=business_id,
        currency=currency,
        total_sku_store_pairs=len(items),
        counts_by_risk_level=counts,
        excess_sku_count=sum(1 for i in items if i.is_excess),
        slow_moving_count=sum(1 for i in items if i.velocity_status == "SLOW_MOVING"),
        dead_stock_count=sum(1 for i in items if i.velocity_status == "DEAD_STOCK"),
        total_recorded_inventory_value=tot_rec.quantize(CENT),
        total_excess_inventory_value=tot_exc.quantize(CENT),
        total_annual_carrying_cost=tot_carry.quantize(CENT),
        total_potential_working_capital_release=tot_wc.quantize(CENT),
        portfolio_turnover=port_turnover,
        portfolio_dio=port_dio,
        total_estimated_lost_sales=round(sum(i.estimated_lost_sales or 0.0 for i in items), 2),
    )
    return {"summary": summary, "items": items}
