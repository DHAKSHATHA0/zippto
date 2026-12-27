"""Query planner mapping classified intents to SQL, forecast, or NightOps tools."""

from typing import Dict


def build_query_plan(question: str, parsed: Dict) -> Dict:
    """Create a structured execution plan for the classified intent."""
    intent = parsed["intent"]
    ql = question.lower()

    if intent == "simulation":
        if "compare" in ql and ("best" in ql or "optimal" in ql or "current" in ql):
            action = "compare_best_vs_current"
        elif "bengaluru + mumbai" in ql or "combined optimal" in ql:
            action = "compare_best_vs_current"
        elif "compare" in ql and ("20" in ql and "30" in ql):
            action = "compare_fees"
        elif "compare" in ql and ("500" in ql and "600" in ql):
            action = "compare_movs"
        elif "00:00–02:00" in ql or "00:00-02:00" in ql or "shorter" in ql:
            action = "simulate_shorter_hours"
        elif "store" in ql and ("cost" in ql or "reduce" in ql):
            action = "simulate_store_cost_reduction"
        elif parsed["mov_val"] is not None:
            action = "simulate_mov"
        elif parsed["fee_val"] is not None:
            action = "simulate_fee"
        elif "bengaluru + mumbai" in ql or "profitable" in ql:
            action = "compare_best_vs_current"
        elif parsed["city"] is not None:
            action = "simulate_city"
        else:
            action = "compare_best_vs_current"
        return {"tool": "nightops", "action": action, "params": parsed}

    if intent == "forecast":
        return {"tool": "forecast", "action": "full_forecast_summary", "params": parsed}

    if intent in ("profitability", "experiment", "customer", "descriptive_sql"):
        return {"tool": "sql", "action": intent, "params": parsed}

    return {"tool": "guardrail", "action": "unsupported", "params": parsed}
