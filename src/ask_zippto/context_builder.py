"""Assemble verified data context for Ask Zippto response generation."""

from typing import Dict
import pandas as pd

from config.settings import PROCESSED_DIR
from src.ask_zippto.database_executor import execute_safe_sql
from src.ask_zippto.forecast_tools import get_forecast_context
from src.ask_zippto.scenario_tools import run_nightops_tool
from src.ask_zippto.sql_generator import generate_sql_for_plan


def build_context(question: str, plan: Dict) -> Dict:
    """Execute the query plan and return verified data context."""
    tool = plan["tool"]
    if tool == "nightops":
        sim_out = run_nightops_tool(plan["action"], plan["params"])
        return {
            "tool": "nightops",
            "data_type": "Simulated (NightOps Simulator)",
            "comparison_df": sim_out["comparison_df"],
            "assumptions": sim_out["assumptions"],
            "sql": "",
        }

    if tool == "forecast":
        fc = get_forecast_context()
        return {
            "tool": "forecast",
            "data_type": "Forecasted (Phase 5 Out-of-Sample Model)",
            "forecast": fc,
            "sql": "",
        }

    if tool == "sql":
        sql = generate_sql_for_plan(question, plan)
        res = execute_safe_sql(sql)
        extra = {}
        if plan["action"] == "experiment":
            stat_df = pd.read_csv(PROCESSED_DIR / "experiment_statistical_results.csv")
            weekly_df = pd.read_csv(PROCESSED_DIR / "experiment_weekly_metrics.csv")
            extra = {"stat_df": stat_df, "weekly_df": weekly_df}
        elif plan["action"] == "customer":
            extra = {
                "repeat_df": execute_safe_sql("SELECT * FROM v_night_repeat_rate")["data"],
                "retention_df": pd.read_csv(PROCESSED_DIR / "customer_retention.csv"),
                "spillover_df": pd.read_csv(PROCESSED_DIR / "spillover_analysis.csv"),
            }
        return {
            "tool": "sql",
            "data_type": "Actual Historicals (DuckDB)" if plan["action"] != "experiment" else "Experimental (Phase 4 ITT)",
            "sql": res["sql"],
            "ok": res["ok"],
            "error": res["error"],
            "data": res["data"],
            "extra": extra,
        }

    return {"tool": "guardrail", "data_type": "Out of Scope", "sql": ""}
