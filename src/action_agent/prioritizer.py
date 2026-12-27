"""Transparent, configurable priority scoring for Action Recommendations."""

from typing import Dict


def compute_priority_score(
    financial_impact_abs: float,
    impact_scale_reference: float = 50000.0,
    urgency: float = 0.7,
    feasibility: float = 0.8,
    confidence: float = 0.75,
    risk_level: str = "MEDIUM",
) -> Dict:
    """
    Compute a transparent 0-100 priority score from 5 weighted factors:
    - Financial impact (35%)
    - Urgency (25%)
    - Operational feasibility (15%)
    - Confidence / data quality (15%)
    - Risk adjustment (10%)
    """
    scale = max(1.0, float(impact_scale_reference))
    fin_norm = min(1.0, max(0.0, abs(float(financial_impact_abs)) / scale))
    risk_score_map = {"LOW": 1.0, "MEDIUM": 0.7, "HIGH": 0.4, "CRITICAL": 0.9}
    risk_factor = risk_score_map.get(risk_level.upper(), 0.6)

    score = (
        35.0 * fin_norm
        + 25.0 * min(1.0, max(0.0, urgency))
        + 15.0 * min(1.0, max(0.0, feasibility))
        + 15.0 * min(1.0, max(0.0, confidence))
        + 10.0 * risk_factor
    )
    return {
        "priority_score": round(score, 2),
        "priority_factors": {
            "financial_impact_norm": round(fin_norm, 3),
            "urgency": round(urgency, 3),
            "feasibility": round(feasibility, 3),
            "confidence": round(confidence, 3),
            "risk_factor": round(risk_factor, 3),
        },
    }
