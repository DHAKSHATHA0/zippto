"""Idempotent Action Recommendation Engine consuming existing intelligence outputs."""

from decimal import Decimal
from typing import Dict, List
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.permissions import Permission
from backend.core.tenant_context import TenantContext
from backend.database.models import ActionAuditEvent, ActionRecommendation
from backend.database.repositories import TenantRepository
from backend.profit_radar.leak_detector import ProfitLeakDetector
from backend.services.storage_service import StorageService
from src.action_agent.prioritizer import compute_priority_score
from src.profit_intelligence.aggregation_engine import aggregate_by_product
from src.profit_intelligence.data_adapter import load_tenant_financial_frames
from src.stockout_intelligence.inventory_intelligence import evaluate_inventory_intelligence

UNRESOLVED_STATUSES = {"PENDING_REVIEW", "APPROVED", "IN_PROGRESS"}


class RecommendationEngine:
    @staticmethod
    def generate_for_business(db: Session, ctx: TenantContext) -> List[ActionRecommendation]:
        """
        Observe existing Profit Leak Radar, Profitability, and Inventory Intelligence
        in a single pass and generate idempotent, evidence-backed recommendations.
        """
        ctx.assert_permission(Permission.GENERATE_RECOMMENDATIONS)

        existing_keys = set(
            db.scalars(
                select(ActionRecommendation.dedup_key).where(
                    ActionRecommendation.business_id == ctx.business_id,
                    ActionRecommendation.status.in_(UNRESOLVED_STATUSES),
                )
            ).all()
        )

        candidates: List[Dict] = []

        # 1. Profit Leak Radar findings
        radar = ProfitLeakDetector.scan(db, ctx)
        for leak in radar.get("leaks", []):
            lid = leak["leak_id"]
            if "DISCOUNT" in lid:
                a_type = "REDUCE_EXCESSIVE_DISCOUNTING"
            elif "FEE" in lid:
                a_type = "ADJUST_PRODUCT_PRICING"
            elif "COST" in lid:
                a_type = "INVESTIGATE_OPERATING_COSTS"
            else:
                a_type = "ADJUST_STORE_OPERATING_STRATEGY"

            impact_val = float(leak.get("impact_inr", 0.0))
            candidates.append({
                "dedup_key": f"RADAR:{lid}",
                "source_intelligence": "PROFIT_LEAK_RADAR",
                "action_type": a_type,
                "store_id": None,
                "product_id": None,
                "category": None,
                "title": f"Address {leak['category']}: {leak['dimension']}",
                "problem_description": leak["root_cause"],
                "recommended_action": leak["recommended_action"],
                "reason_evidence": f"{leak['unit_metric']} (Detected impact: {radar['currency']} {impact_val:,.2f})",
                "baseline_metrics": {"detected_leak_amount": impact_val, "currency": radar["currency"]},
                "expected_financial_impact": {
                    "estimate_type": "Modelled Estimate",
                    "expected_revenue_impact": 0.0,
                    "expected_cost_impact": round(-impact_val * 0.5, 2),
                    "expected_cm_impact": round(impact_val * 0.5, 2),
                    "expected_operating_profit_impact": round(impact_val * 0.5, 2),
                    "implementation_cost": 0.0,
                    "net_financial_impact": round(impact_val * 0.5, 2),
                },
                "expected_operational_impact": {"dimension": leak["dimension"], "severity": leak["severity"]},
                "assumptions_methodology": "Assumes 50% leak recovery via recommended operational/pricing action; verify via simulation.",
                "confidence": 0.80,
                "data_quality": "HIGH",
                "risk_level": leak["severity"],
                "urgency": 0.85 if leak["severity"] == "CRITICAL" else 0.65,
            })

        # 2. Product Profitability & Inventory Intelligence (single batch load for non-demo or inventory-equipped tenants)
        if not ctx.is_demo:
            tx, _, profile, currency, _ = load_tenant_financial_frames(db, ctx)
            if not tx.empty:
                for p in aggregate_by_product(tx, profile):
                    if "NEGATIVE_GROSS_PROFIT" in p.flags or "HIGH_DISCOUNT" in p.flags:
                        loss_est = abs(float(p.gross_profit or Decimal("0.00"))) + float(p.discounts) * 0.2
                        a_type = "REDUCE_EXCESSIVE_DISCOUNTING" if "HIGH_DISCOUNT" in p.flags else "REVIEW_UNPROFITABLE_PRODUCT"
                        candidates.append({
                            "dedup_key": f"PROD:{a_type}:{p.product_id}",
                            "source_intelligence": "PROFITABILITY_ENGINE",
                            "action_type": a_type,
                            "store_id": None,
                            "product_id": p.product_id,
                            "category": p.category,
                            "title": f"{a_type.replace('_', ' ').title()}: {p.product_name}",
                            "problem_description": f"Product flagged with {p.flags}; Net Sales={p.net_sales}, GP={p.gross_profit}.",
                            "recommended_action": "Review unit pricing, supplier cost, and cap promotional discounts.",
                            "reason_evidence": f"Flags={p.flags}, Discounts={p.discounts}, Gross Margin%={p.gross_margin_pct}",
                            "baseline_metrics": {"net_sales": float(p.net_sales), "gross_profit": float(p.gross_profit or 0)},
                            "expected_financial_impact": {
                                "estimate_type": "Modelled Estimate",
                                "expected_revenue_impact": round(loss_est * 0.5, 2),
                                "expected_cost_impact": 0.0,
                                "expected_cm_impact": round(loss_est * 0.5, 2),
                                "expected_operating_profit_impact": round(loss_est * 0.5, 2),
                                "implementation_cost": 0.0,
                                "net_financial_impact": round(loss_est * 0.5, 2),
                            },
                            "expected_operational_impact": {"product_id": p.product_id, "flags": p.flags},
                            "assumptions_methodology": "Assumes 50% margin recovery from discount cap or price adjustment.",
                            "confidence": 0.75,
                            "data_quality": "HIGH" if p.gross_profit is not None else "LOW",
                            "risk_level": "HIGH",
                            "urgency": 0.75,
                        })

                inv_ds = [d for d in TenantRepository.list_datasets(db, ctx.business_id) if d.dataset_type == "inventory"]
                inv_df = pd.read_csv(StorageService().resolve_tenant_file(ctx.business_id, inv_ds[0].stored_rel_path)) if inv_ds else pd.DataFrame()
                if not inv_df.empty:
                    gm = float(profile.get("default_gross_margin_rate", profile.get("gross_margin_rate", 0.25)))
                    inv_res = evaluate_inventory_intelligence(tx, inv_df, ctx.business_id, currency=currency, gross_margin_rate=gm)
                    for item in inv_res["items"]:
                        if item.risk_level in ("CRITICAL", "HIGH") and (item.suggested_reorder_qty or 0) > 0:
                            exp_gp = float(item.estimated_lost_gross_profit or 0.0)
                            candidates.append({
                                "dedup_key": f"STOCKOUT:{item.store_id}:{item.product_id}",
                                "source_intelligence": "STOCKOUT_INTELLIGENCE",
                                "action_type": "REPLENISH_HIGH_RISK_INVENTORY",
                                "store_id": item.store_id,
                                "product_id": item.product_id,
                                "category": item.category,
                                "title": f"Replenish {item.product_id} at {item.store_id} ({item.risk_level})",
                                "problem_description": item.explanation,
                                "recommended_action": f"Advisory: review replenishment of {item.suggested_reorder_qty:.0f} units (manual PO required).",
                                "reason_evidence": f"Available={item.available_quantity}, DOI={item.days_of_inventory}d, LeadTime={item.supplier_lead_time_days}d",
                                "baseline_metrics": {"available_quantity": item.available_quantity, "days_of_inventory": item.days_of_inventory},
                                "expected_financial_impact": {
                                    "estimate_type": "Estimated Exposure Protection (Not Guaranteed Profit)",
                                    "expected_revenue_impact": float(item.estimated_lost_sales or 0.0),
                                    "expected_cost_impact": 0.0,
                                    "expected_cm_impact": exp_gp,
                                    "expected_operating_profit_impact": exp_gp,
                                    "implementation_cost": 0.0,
                                    "net_financial_impact": exp_gp,
                                },
                                "expected_operational_impact": {"suggested_reorder_qty": item.suggested_reorder_qty, "risk_level": item.risk_level},
                                "assumptions_methodology": "Uses 70% stockout demand capture assumption; does not auto-place POs.",
                                "confidence": 0.72 if item.lead_time_known else 0.45,
                                "data_quality": "HIGH" if not item.data_quality_warnings else "MEDIUM",
                                "risk_level": item.risk_level,
                                "urgency": 0.95 if item.risk_level == "CRITICAL" else 0.75,
                            })
                        elif item.is_excess and item.excess_units > 0:
                            wc = float(item.potential_working_capital_release or 0.0)
                            carry_save = float(item.excess_carrying_cost or 0.0)
                            candidates.append({
                                "dedup_key": f"EXCESS:{item.store_id}:{item.product_id}",
                                "source_intelligence": "INVENTORY_INTELLIGENCE",
                                "action_type": "REDUCE_EXCESS_INVENTORY",
                                "store_id": item.store_id,
                                "product_id": item.product_id,
                                "category": item.category,
                                "title": f"Reduce Excess Stock: {item.product_id} at {item.store_id}",
                                "problem_description": f"{item.excess_units:.0f} excess units above planning horizon.",
                                "recommended_action": "Pause reorders and run targeted markdown/transfer review.",
                                "reason_evidence": f"Working capital tied up (not profit): {currency} {wc:,.2f}; Annual carrying cost: {currency} {carry_save:,.2f}",
                                "baseline_metrics": {"excess_units": item.excess_units, "working_capital_release_estimate": wc},
                                "expected_financial_impact": {
                                    "estimate_type": "Carrying Cost Savings Estimate (Working Capital Release Not Counted as Profit)",
                                    "expected_revenue_impact": 0.0,
                                    "expected_cost_impact": round(-carry_save, 2),
                                    "expected_cm_impact": 0.0,
                                    "expected_operating_profit_impact": round(carry_save, 2),
                                    "implementation_cost": 0.0,
                                    "net_financial_impact": round(carry_save, 2),
                                },
                                "expected_operational_impact": {"excess_units": item.excess_units, "working_capital_release": wc},
                                "assumptions_methodology": "Assumes 20% annual carrying cost saved on excess units; working capital release kept separate from profit.",
                                "confidence": 0.70,
                                "data_quality": "MEDIUM",
                                "risk_level": "MEDIUM",
                                "urgency": 0.45,
                            })

        created: List[ActionRecommendation] = []
        for c in candidates:
            if c["dedup_key"] in existing_keys:
                continue
            prio = compute_priority_score(
                financial_impact_abs=c["expected_financial_impact"]["net_financial_impact"],
                urgency=c["urgency"],
                confidence=c["confidence"],
                risk_level=c["risk_level"],
            )
            rec = ActionRecommendation(
                business_id=ctx.business_id,
                dedup_key=c["dedup_key"],
                source_intelligence=c["source_intelligence"],
                action_type=c["action_type"],
                store_id=c["store_id"],
                product_id=c["product_id"],
                category=c["category"],
                title=c["title"][:255],
                problem_description=c["problem_description"],
                recommended_action=c["recommended_action"],
                reason_evidence=c["reason_evidence"],
                baseline_metrics=c["baseline_metrics"],
                expected_financial_impact=c["expected_financial_impact"],
                expected_operational_impact=c["expected_operational_impact"],
                assumptions_methodology=c["assumptions_methodology"],
                confidence_score=Decimal(str(c["confidence"])),
                data_quality_indicator=c["data_quality"],
                risk_level=c["risk_level"],
                priority_score=Decimal(str(prio["priority_score"])),
                priority_factors=prio["priority_factors"],
                status="PENDING_REVIEW",
            )
            db.add(rec)
            db.flush()
            db.add(ActionAuditEvent(
                business_id=ctx.business_id,
                recommendation_id=rec.recommendation_id,
                actor_user_id=ctx.user_id,
                action="RECOMMENDATION_CREATED",
                from_status=None,
                to_status="PENDING_REVIEW",
                metadata_json={"source": c["source_intelligence"], "priority_score": prio["priority_score"]},
            ))
            existing_keys.add(c["dedup_key"])
            created.append(rec)

        db.commit()
        return created
