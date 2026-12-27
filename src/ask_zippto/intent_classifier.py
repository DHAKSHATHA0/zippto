"""Intent and entity classification for Ask Zippto."""

import re
from typing import Dict, Optional


def classify_intent(question: str, last_intent: Optional[str] = None, last_city: Optional[str] = None) -> Dict:
    """
    Classify user question into one of:
    'simulation', 'forecast', 'experiment', 'customer', 'profitability', 'descriptive_sql', 'unsupported'.
    Also extracts entities (city, fee, mov, hours, segment, store_cost) and resolves follow-up pronouns.
    """
    ql = question.lower().strip()

    # Extract city
    city = None
    for c in ["bengaluru", "bangalore", "mumbai", "gurugram", "gurgaon", "hyderabad"]:
        if c in ql:
            city = {"bangalore": "Bengaluru", "gurgaon": "Gurugram"}.get(c, c.capitalize())
            break
    if city is None and last_city and any(p in ql for p in [" it ", "that city", "there", "this city", "why is it"]):
        city = last_city

    # Extract numbers for simulation levers
    fee_match = re.search(r"(?:₹|rs\.?|inr)?\s*(\d{2})\s*(?:delivery fee|fee)", ql)
    if not fee_match:
        fee_match = re.search(r"charge\s*(?:₹|rs\.?|inr)?\s*(\d{2})", ql)
    fee_val = float(fee_match.group(1)) if fee_match else None

    mov_match = re.search(r"mov\s*(?:of|at|₹|rs\.?|inr)?\s*(\d{3})", ql)
    if not mov_match:
        mov_match = re.search(r"minimum order value\s*(?:of|at|₹|rs\.?|inr)?\s*(\d{3})", ql)
    mov_val = float(mov_match.group(1)) if mov_match else None

    is_followup = any(p in ql for p in ["what about", "compare it", "and what if", "why is it", "how about"])

    # 1. Simulation / NightOps
    sim_triggers = [
        "simulate", "what happens if", "what if", "nightops", "scenario",
        "00:00-02:00", "00:00–02:00", "00-02", "shorter hours", "reduce store",
        "store operating cost", "mov ", "minimum order value", "charge ₹", "charge rs",
        "combined optimal", "bengaluru + mumbai", "bengaluru-only", "bengaluru only",
    ]
    if any(t in ql for t in sim_triggers) or fee_val is not None or mov_val is not None:
        intent = "simulation"
    # 2. Forecast
    elif any(t in ql for t in ["forecast", "next four weeks", "next 4 weeks", "predicted", "riders needed", "rider capacity", "model accuracy", "rmse", "mape"]):
        intent = "forecast"
    # 3. Experiment
    elif any(t in ql for t in ["experiment", "a/b", "ab test", "free delivery", "treatment", "control", "lift", "novelty", "p-value", "significant"]):
        intent = "experiment"
    # 4. Customer Intelligence
    elif any(t in ql for t in ["customer", "segment", "hybrid", "night-only", "day-only", "repeat rate", "retention", "cohort", "spillover"]):
        intent = "customer"
    # 5. Profitability / Unit Economics
    elif any(t in ql for t in ["profitable", "profitability", "losing", "loss", "margin", "underperforming", "break-even", "breakeven", "cost", "hour"]):
        intent = "profitability"
    # 6. General Descriptive SQL
    elif any(t in ql for t in ["order", "gmv", "aov", "on-time", "on time", "refund", "duplicate", "utc", "day vs night", "night vs day"]):
        intent = "descriptive_sql"
    elif is_followup and last_intent:
        intent = last_intent
    else:
        intent = "unsupported"

    return {
        "intent": intent,
        "city": city,
        "fee_val": fee_val,
        "mov_val": mov_val,
        "is_followup": is_followup,
    }
