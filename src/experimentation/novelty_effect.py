"""Weekly experiment trend and novelty-effect analysis."""

from typing import List, Dict
import numpy as np
import pandas as pd
from scipy import stats


def analyze_weekly_novelty(
    experiment_df: pd.DataFrame,
    sl_night_econ_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute weekly (Weeks 9-16) treatment vs control metrics per assigned user,
    lift %, Welch p-value, and variable contribution margin per assigned user.
    """
    t_users = experiment_df.loc[experiment_df["experiment_group"] == "free_delivery", "customer_id"]
    c_users = experiment_df.loc[experiment_df["experiment_group"] == "control", "customer_id"]
    n_t = len(t_users)
    n_c = len(c_users)

    rows: List[Dict] = []
    for wk in sorted(sl_night_econ_df["week_number"].unique()):
        wk_df = sl_night_econ_df[sl_night_econ_df["week_number"] == wk]
        agg = wk_df.groupby("customer_id", as_index=False).agg(
            orders=("order_id", "count"),
            var_cm=("variable_contribution_margin", "sum"),
            total_cm=("contribution_margin", "sum"),
            gmv=("gmv", "sum"),
        )
        u_wk = experiment_df[["customer_id", "experiment_group"]].merge(agg, on="customer_id", how="left").fillna(0.0)

        t_wk = u_wk[u_wk["experiment_group"] == "free_delivery"]
        c_wk = u_wk[u_wk["experiment_group"] == "control"]

        t_ord = float(t_wk["orders"].mean())
        c_ord = float(c_wk["orders"].mean())
        lift_pct = ((t_ord - c_ord) / c_ord * 100.0) if c_ord > 0 else 0.0
        _, p_ord = stats.ttest_ind(t_wk["orders"], c_wk["orders"], equal_var=False)

        t_cm = float(t_wk["var_cm"].mean())
        c_cm = float(c_wk["var_cm"].mean())

        t_pen = float((t_wk["orders"] > 0).mean() * 100.0)
        c_pen = float((c_wk["orders"] > 0).mean() * 100.0)

        rows.append({
            "week_number": int(wk),
            "experiment_week": int(wk - 8),
            "t_assigned": n_t,
            "c_assigned": n_c,
            "t_night_orders": int(t_wk["orders"].sum()),
            "c_night_orders": int(c_wk["orders"].sum()),
            "t_orders_per_user": round(t_ord, 5),
            "c_orders_per_user": round(c_ord, 5),
            "order_lift_pct": round(lift_pct, 2),
            "p_value": float(p_ord),
            "t_penetration_pct": round(t_pen, 2),
            "c_penetration_pct": round(c_pen, 2),
            "t_var_cm_per_user_inr": round(t_cm, 2),
            "c_var_cm_per_user_inr": round(c_cm, 2),
            "var_cm_diff_per_user_inr": round(t_cm - c_cm, 2),
        })

    return pd.DataFrame(rows)
