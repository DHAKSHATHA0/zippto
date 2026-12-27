"""Compare simulated scenarios against the Current Operations baseline."""

from typing import Dict, List
import pandas as pd


def build_comparison_table(summaries: List[Dict], baseline_name: str = "A. Current Operations") -> pd.DataFrame:
    """Build comparison table with absolute and percentage deltas vs baseline."""
    df = pd.DataFrame(summaries)
    base_row = df[df["scenario"] == baseline_name].iloc[0]
    base_cm = float(base_row["contribution_margin_inr"])
    base_orders = float(base_row["orders"])

    df["delta_cm_vs_baseline_inr"] = (df["contribution_margin_inr"] - base_cm).round(2)
    df["cm_improvement_pct"] = (
        100.0 * (df["contribution_margin_inr"] - base_cm) / abs(base_cm)
    ).round(2)
    df["order_retention_vs_baseline_pct"] = (100.0 * df["orders"] / base_orders).round(2)
    return df
