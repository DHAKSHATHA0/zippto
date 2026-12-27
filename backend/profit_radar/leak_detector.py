"""Tenant-aware Profit Leak Radar detection engine."""

from typing import Dict, List
import pandas as pd
from sqlalchemy.orm import Session

from backend.core.exceptions import NotFoundError
from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.repositories import TenantRepository
from backend.services.storage_service import StorageService
from config.settings import PROCESSED_DIR


class ProfitLeakDetector:
    """Scans a tenant's authorized data to detect and rank financial margin leaks."""

    @staticmethod
    def scan(db: Session, ctx: TenantContext, storage: StorageService = None) -> Dict:
        ctx.assert_permission(Permission.VIEW_ANALYTICS)
        biz = TenantRepository.get_business_scoped(db, ctx.business_id)
        if biz is None:
            raise NotFoundError("Business not found.")
        cfg = TenantRepository.get_business_config(db, ctx.business_id)
        profile = cfg.capability_profile if cfg else {"gross_margin_rate": 0.25}

        if biz.is_demo:
            return ProfitLeakDetector._scan_demo_zippto(biz)
        return ProfitLeakDetector._scan_retail_tenant(db, biz, profile, storage or StorageService())

    @staticmethod
    def _scan_demo_zippto(biz) -> Dict:
        city_df = pd.read_csv(PROCESSED_DIR / "city_economics.csv")
        hourly_df = pd.read_csv(PROCESSED_DIR / "hourly_economics.csv")
        oe = pd.read_csv(PROCESSED_DIR / "order_economics.csv")

        leaks: List[Dict] = []

        # 1. City-level night losses
        night_cities = city_df[city_df["day_night"] == "Night"].sort_values("contribution_margin_inr")
        for _, r in night_cities.iterrows():
            cm = float(r["contribution_margin_inr"])
            if cm < 0:
                sev = "CRITICAL" if r["contribution_margin_per_order_inr"] < -20 else "HIGH"
                leaks.append({
                    "leak_id": f"CITY_NIGHT_{r['city'].upper()}",
                    "category": "City Night Deficit",
                    "dimension": r["city"],
                    "severity": sev,
                    "impact_inr": round(abs(cm), 2),
                    "unit_metric": f"₹{r['contribution_margin_per_order_inr']:.2f}/order across {int(r['orders']):,} orders",
                    "root_cause": f"Fixed store cost ₹{r['store_cost_inr']:,.0f} + ₹58/order rider cost exceeds variable margin.",
                    "recommended_action": "Pause night ops in low-density cities (Gurugram/Hyderabad) or restrict hours to 00:00-02:00.",
                })

        # 2. Late-hour drag (02:00-03:59 IST)
        late_hrs = hourly_df[hourly_df["order_hour"].isin([2, 3])]
        late_cm = float(late_hrs["contribution_margin_inr"].sum())
        if late_cm < 0:
            leaks.append({
                "leak_id": "LATE_HOURS_02_04",
                "category": "Low-Density Operating Hours",
                "dimension": "02:00–03:59 IST",
                "severity": "CRITICAL",
                "impact_inr": round(abs(late_cm), 2),
                "unit_metric": f"{int(late_hrs['orders'].sum()):,} orders (28.2% of night volume, 50% of fixed store cost)",
                "root_cause": "Fixed night store overhead continues while order density drops sharply after 2 AM.",
                "recommended_action": "Cut operating window to 00:00–02:00 IST (NightOps Scenario B/G).",
            })

        # 3. Free-delivery fee waiver erosion
        sl_night = oe[oe["is_since_launch"].astype(bool) & oe["is_night"].astype(bool)]
        free_orders = sl_night[sl_night["experiment_group"] == "free_delivery"]
        if not free_orders.empty:
            waived_fees = len(free_orders) * 25.0
            leaks.append({
                "leak_id": "WAIVED_DELIVERY_FEES",
                "category": "Pricing / Subsidy Leak",
                "dimension": "Free Delivery Arm (Night)",
                "severity": "HIGH",
                "impact_inr": round(waived_fees, 2),
                "unit_metric": f"{len(free_orders):,} night orders with ₹0 fee (vs ₹25 control)",
                "root_cause": "Waiving ₹25 delivery fee removes pure-margin revenue while RCT lift decays to -0.03% by Week 8.",
                "recommended_action": "Discontinue blanket free delivery; test ₹30 fee in Bengaluru & Mumbai.",
            })

        # 4. Night refund margin leakage
        night_refund_impact = float(sl_night["refund_margin_impact"].sum())
        leaks.append({
            "leak_id": "NIGHT_REFUNDS",
            "category": "Quality / Refund Leakage",
            "dimension": "Night Orders (00:00–03:59)",
            "severity": "MEDIUM",
            "impact_inr": round(night_refund_impact, 2),
            "unit_metric": "2.72% night refund rate (vs 1.81% day)",
            "root_cause": "Higher late-night fulfillment/item-availability errors erode 22% goods margin.",
            "recommended_action": "Audit night SKU availability and dark-store picking accuracy.",
        })

        leaks.sort(key=lambda x: x["impact_inr"], reverse=True)
        total_night_loss = round(abs(float(night_cities["contribution_margin_inr"].sum())), 2)
        return {
            "business_id": biz.business_id,
            "business_name": biz.business_name,
            "currency": biz.currency,
            "is_demo": True,
            "total_detected_leak_inr": total_night_loss,
            "leak_count": len(leaks),
            "leaks": leaks,
        }

    @staticmethod
    def _scan_retail_tenant(db: Session, biz, profile: dict, storage: StorageService) -> Dict:
        datasets = TenantRepository.list_datasets(db, biz.business_id)
        sales_ds = [d for d in datasets if d.dataset_type == "sales_transactions"]
        cost_ds = [d for d in datasets if d.dataset_type == "operating_costs"]

        if not sales_ds:
            return {
                "business_id": biz.business_id,
                "business_name": biz.business_name,
                "currency": biz.currency,
                "is_demo": False,
                "total_detected_leak_inr": 0.0,
                "leak_count": 0,
                "leaks": [],
            }

        sales_df = pd.read_csv(storage.resolve_tenant_file(biz.business_id, sales_ds[0].stored_rel_path))
        gm_rate = float(profile.get("gross_margin_rate", 0.25))
        sales_df["gross_amount"] = pd.to_numeric(sales_df["gross_amount"], errors="coerce").fillna(0.0)
        sales_df["net_amount"] = pd.to_numeric(sales_df["net_amount"], errors="coerce").fillna(0.0)
        sales_df["discount_amt"] = (sales_df["gross_amount"] - sales_df["net_amount"]).clip(lower=0.0)
        sales_df["gross_profit"] = sales_df["net_amount"] * gm_rate

        leaks: List[Dict] = []

        # 1. Heavy discount leakage (>15% discount)
        heavy_disc = sales_df[sales_df["discount_amt"] > (0.15 * sales_df["gross_amount"])]
        if not heavy_disc.empty:
            disc_impact = round(float(heavy_disc["discount_amt"].sum() * gm_rate), 2)
            leaks.append({
                "leak_id": "HEAVY_DISCOUNTS",
                "category": "Discount Margin Erosion",
                "dimension": f"{len(heavy_disc)} transactions (>15% discount)",
                "severity": "HIGH",
                "impact_inr": disc_impact,
                "unit_metric": f"{len(heavy_disc)} / {len(sales_df)} orders",
                "root_cause": "Deep promotional discounting reduces net revenue and gross profit.",
                "recommended_action": "Cap promotional discounts or add minimum basket thresholds.",
            })

        # 2. Operating cost drag
        if cost_ds:
            cost_df = pd.read_csv(storage.resolve_tenant_file(biz.business_id, cost_ds[0].stored_rel_path))
            cost_df["amount"] = pd.to_numeric(cost_df["amount"], errors="coerce").fillna(0.0)
            total_gp = float(sales_df["gross_profit"].sum())
            total_cost = float(cost_df["amount"].sum())
            if total_cost > total_gp:
                leaks.append({
                    "leak_id": "OPERATING_COST_OVERRUN",
                    "category": "Operating Cost Overrun",
                    "dimension": "All Stores",
                    "severity": "CRITICAL",
                    "impact_inr": round(total_cost - total_gp, 2),
                    "unit_metric": f"Costs {total_cost:,.2f} vs GP {total_gp:,.2f}",
                    "root_cause": "Operating expenses exceed gross profit generated.",
                    "recommended_action": "Review store-level staffing, wastage, and fixed overhead.",
                })

        leaks.sort(key=lambda x: x["impact_inr"], reverse=True)
        return {
            "business_id": biz.business_id,
            "business_name": biz.business_name,
            "currency": biz.currency,
            "is_demo": False,
            "total_detected_leak_inr": round(sum(l["impact_inr"] for l in leaks), 2),
            "leak_count": len(leaks),
            "leaks": leaks,
        }
