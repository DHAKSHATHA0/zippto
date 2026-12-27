"""Structured 5-part evidence-backed response generator for Ask Zippto."""

from typing import Dict


def generate_response(question: str, parsed: Dict, ctx: Dict) -> Dict:
    """
    Format the structured 5-part business answer from verified context:
    1. Direct answer
    2. Supporting numbers
    3. Business interpretation
    4. Relevant limitation or assumption
    5. Data source and time period
    """
    tool = ctx["tool"]
    intent = parsed["intent"]

    if tool == "nightops":
        comp = ctx["comparison_df"]
        non_base = comp[comp["scenario"] != "A. Current Operations"]
        best = non_base.sort_values("contribution_margin_inr", ascending=False).iloc[0]
        base = comp[comp["scenario"] == "A. Current Operations"].iloc[0]

        direct = (
            f"Simulated NightOps result: **{best['scenario']}** yields a contribution margin of "
            f"**INR {best['contribution_margin_inr']:,.2f}** (`INR {best['cm_per_order_inr']:,.2f}/order`), "
            f"compared to Current Operations at **INR {base['contribution_margin_inr']:,.2f}** "
            f"(delta: **INR {best['delta_cm_vs_baseline_inr']:+,.2f}**)."
        )
        lines = []
        for _, r in comp.iterrows():
            lines.append(
                f"- **{r['scenario']}**: {r['orders']:,.1f} orders | Net Rev INR {r['net_revenue_inr']:,.2f} | "
                f"Var Cost INR {r['variable_cost_inr']:,.2f} | Fixed Cost INR {r['fixed_cost_inr']:,.2f} | "
                f"CM **INR {r['contribution_margin_inr']:,.2f}** (`INR {r['cm_per_order_inr']:,.2f}/order`, "
                f"vs baseline `INR {r['delta_cm_vs_baseline_inr']:+,.2f}`)"
            )
        assump_str = "; ".join(
            f"{a['lever']} [{a['evidence_type']}]: {a['source']}" for a in ctx["assumptions"]
        )
        return {
            "answer": "\n".join([
                f"**Direct Answer:** {direct}",
                "",
                "**Supporting Numbers (Simulated):**",
                *lines,
                "",
                "**Business Interpretation:** Profitability at night depends on reducing fixed store-night drag (INR 2,300/store-night) and/or increasing fee/basket contribution per order.",
                f"**Assumptions & Limitations:** {assump_str}. These are **simulated** outputs, not actual historical results.",
                "**Data Source & Period:** NightOps Simulator (`src/nightops/scenario_engine.py`) on 56-night post-launch base (`2026-09-28` to `2026-11-22`).",
            ]),
            "table": comp,
        }

    if tool == "forecast":
        fc = ctx["forecast"]
        bm = fc["best_model"]
        cs = fc["city_summary"]
        pf = fc["profitability_forecast"]
        top_city = cs.iloc[0]
        base_pf = pf.iloc[0]

        direct = (
            f"Over the next 4 weeks ({fc['forecast_period']}), Zippto is forecasted to receive "
            f"**{fc['total_predicted_orders']:,.1f} night orders** (expected GMV **INR {fc['total_expected_gmv_inr']:,.2f}**), "
            f"with **{top_city['city']}** leading demand ({top_city['predicted_4w_orders']:,.1f} orders, "
            f"{int(top_city['peak_riders_needed_night'])} peak riders/night)."
        )
        city_lines = [
            f"- **{r['city']}**: {r['predicted_4w_orders']:,.1f} orders | GMV INR {r['expected_4w_gmv_inr']:,.2f} | Peak riders/night: {int(r['peak_riders_needed_night'])}"
            for _, r in cs.iterrows()
        ]
        return {
            "answer": "\n".join([
                f"**Direct Answer:** {direct}",
                "",
                "**Supporting Numbers (Forecasted):**",
                *city_lines,
                f"- **Baseline Expected 4-Week CM**: INR {base_pf['expected_contribution_margin_inr']:,.2f} (`INR {base_pf['expected_cm_per_order_inr']:,.2f}/order`)",
                f"- **Selected Model**: `{bm['model']}` (Out-of-sample MAE={bm['mae']}, RMSE={bm['rmse']}, MAPE={bm['mape_pct']}%)",
                "",
                "**Business Interpretation:** Without pricing or footprint changes, the next 4 weeks are projected to remain loss-making under current unit economics.",
                "**Assumptions & Limitations:** Forecast trained on 56 days of post-launch history; these are **model forecasts**, not guaranteed actuals.",
                f"**Data Source & Period:** Phase 5 Forecasting (`daily_forecast.csv`, `city_forecast.csv`, `profitability_forecast.csv`), horizon `{fc['forecast_period']}`.",
            ]),
            "table": cs,
        }

    # SQL tool
    df = ctx.get("data")
    if not ctx.get("ok", False) or df is None or df.empty:
        return {
            "answer": f"Unable to retrieve verified data for that query ({ctx.get('error', 'no rows returned')}).",
            "table": df,
        }

    if intent == "profitability":
        if "day_night" in df.columns and "city" not in df.columns:
            night_r = df[df["day_night"] == "Night"].iloc[0]
            day_r = df[df["day_night"] == "Day"].iloc[0]
            direct = (
                f"Night delivery is currently **loss-making** (`INR {night_r['contribution_margin_inr']:,.2f}` total CM, "
                f"**`INR {night_r['contribution_margin_per_order_inr']:,.2f}/order`**), whereas Day delivery is profitable "
                f"(`INR {day_r['contribution_margin_inr']:,.2f}`, `INR {day_r['contribution_margin_per_order_inr']:,.2f}/order`)."
            )
            nums = [
                f"- **Night**: {int(night_r['orders']):,} orders | Net Rev INR {night_r['net_revenue_contribution_inr']:,.2f} | Rider INR {night_r['rider_cost_inr']:,.2f} | Store Cost INR {night_r['store_cost_inr']:,.2f} | CM **INR {night_r['contribution_margin_inr']:,.2f}**",
                f"- **Day**: {int(day_r['orders']):,} orders | Net Rev INR {day_r['net_revenue_contribution_inr']:,.2f} | CM **INR {day_r['contribution_margin_inr']:,.2f}**",
            ]
            interp = "The largest cost pressure on night orders is the fixed store operating cost (INR 2,300/store-night = INR 2,060,800) combined with INR 58 rider cost and lower AOV."
        elif "order_hour" in df.columns:
            best_h = df.iloc[0]
            nums = [
                f"- Hour **{int(r['order_hour']):02d}:00** ({r['day_night']}): {int(r['orders']):,} orders | CM INR {r['contribution_margin_inr']:,.2f} (`INR {r['contribution_margin_per_order_inr']:,.2f}/order`)"
                for _, r in df.head(6).iterrows()
            ]
            direct = f"The highest contribution margin hour is **{int(best_h['order_hour']):02d}:00** (`INR {best_h['contribution_margin_per_order_inr']:,.2f}/order`, `{best_h['day_night']}`)."
            interp = "Daytime hours (06:00-21:00) generate strong positive margins due to INR 34 rider cost and zero night store overhead; among night hours, 00:00-01:59 has the highest volume."
        else:
            night_only_df = df[df["day_night"] == "Night"] if "day_night" in df.columns else df
            worst = night_only_df.sort_values("contribution_margin_per_order_inr", ascending=True).iloc[0]
            direct = (
                f"**{worst['city']}** has a night contribution margin per order of "
                f"**`INR {worst['contribution_margin_per_order_inr']:,.2f}/order`** (`INR {worst['contribution_margin_inr']:,.2f}` total)."
            )
            nums = [
                f"- **{r['city']}** ({r.get('day_night', 'Night')}): {int(r['orders']):,} orders | Store Cost INR {r['store_cost_inr']:,.2f} | CM **INR {r['contribution_margin_inr']:,.2f}** (`INR {r['contribution_margin_per_order_inr']:,.2f}/order`)"
                for _, r in df.iterrows()
            ]
            interp = "Low night order density per store spreads the fixed INR 2,300/store-night cost over fewer orders, driving severe per-order losses."
        return {
            "answer": "\n".join([
                f"**Direct Answer:** {direct}",
                "",
                "**Supporting Numbers (Actual Historicals):**",
                *nums,
                "",
                f"**Business Interpretation:** {interp}",
                "**Limitations:** Based on 56-night actual post-launch operations (`2026-09-28` to `2026-11-22`), not forward forecasts.",
                "**Data Source & Period:** DuckDB (`v_night_day_comparison` / `v_city_profitability` / `v_hourly_profitability`), 2026-09-28 to 2026-11-22 IST.",
            ]),
            "table": df,
        }

    if intent == "experiment":
        stat_df = ctx["extra"]["stat_df"]
        p_row = stat_df[stat_df["metric"].str.contains("Primary")].iloc[0]
        cm_row = stat_df[stat_df["metric"].str.contains("Night Variable CM per Assigned User")].iloc[0]
        direct = (
            f"Free delivery increased night orders per assigned user by **+{p_row['rel_lift_pct']:.2f}%** "
            f"(`{p_row['treatment_mean']:.4f}` vs `{p_row['control_mean']:.4f}`, 95% CI `[{p_row['lift_ci_low_pct']:.2f}%, {p_row['lift_ci_high_pct']:.2f}%]`, `p={p_row['p_value']:.2e}`), "
            f"**but** reduced variable contribution margin per assigned user by **{cm_row['rel_lift_pct']:.2f}%** (`INR {cm_row['abs_diff']:.2f}/user`)."
        )
        return {
            "answer": "\n".join([
                f"**Direct Answer:** {direct}",
                "",
                "**Supporting Numbers (Experimental ITT, N=42,000):**",
                f"- **Night Orders / Assigned User**: Treatment `{p_row['treatment_mean']:.4f}` vs Control `{p_row['control_mean']:.4f}` (+{p_row['rel_lift_pct']:.2f}%, `p={p_row['p_value']:.2e}`)",
                f"- **Night Variable CM / Assigned User**: Treatment `INR {cm_row['treatment_mean']:.2f}` vs Control `INR {cm_row['control_mean']:.2f}` (`INR {cm_row['abs_diff']:.2f}`, `p={cm_row['p_value']:.2e}`)",
                "",
                "**Business Interpretation:** Statistically significant demand lift does not equal financial value; moreover, weekly novelty decayed from +36.6% in Week 1 to -0.03% in Week 8.",
                "**Limitations:** Session-level checkout conversion is unavailable; analysis uses assigned users (42,000) as ITT denominator.",
                "**Data Source & Period:** DuckDB `v_experiment_summary` & `experiment_statistical_results.csv` (`2026-09-28` to `2026-11-22`).",
            ]),
            "table": df,
        }

    if intent == "customer":
        rep = ctx["extra"]["repeat_df"].iloc[0]
        if "segment" in df.columns:
            top = df.sort_values("avg_total_orders", ascending=False).iloc[0]
            direct = (
                f"**{top['segment']}** customers have the highest order frequency (`{top['avg_total_orders']:.2f}` orders/customer) "
                f"and spend (`INR {top['avg_net_gmv_inr']:,.2f}` avg net GMV), while the overall night repeat rate is **{rep['night_repeat_rate_pct']:.2f}%**."
            )
            nums = [
                f"- **{r['segment']}**: {int(r['customers']):,} customers | {r['avg_total_orders']:.2f} avg orders | Avg Net GMV INR {r['avg_net_gmv_inr']:,.2f}"
                for _, r in df.iterrows()
            ]
        else:
            direct = f"The night repeat rate is **{rep['night_repeat_rate_pct']:.2f}%** (`{int(rep['repeat_night_customers_2plus']):,}` of `{int(rep['night_customers_1plus']):,}` night buyers placed 2+ night orders)."
            nums = [f"- Night Repeat Rate: **{rep['night_repeat_rate_pct']:.2f}%**"]
        return {
            "answer": "\n".join([
                f"**Direct Answer:** {direct}",
                "",
                "**Supporting Numbers (Actual Historicals):**",
                *nums,
                "",
                "**Business Interpretation:** Hybrid customers retain strongly (~58% weekly) and drive substantial omnichannel GMV, though the RCT confirms free night delivery does not causally increase daytime ordering (p=0.275).",
                "**Limitations:** 8-week post-launch observation window; historical spending is not forward LTV.",
                "**Data Source & Period:** DuckDB `v_customer_segments` & `v_night_repeat_rate` (`2026-09-28` to `2026-11-22`).",
            ]),
            "table": df,
        }

    # General descriptive SQL
    summary_lines = [f"- {dict(r)}" for _, r in df.head(5).iterrows()]
    return {
        "answer": "\n".join([
            "**Direct Answer:** Retrieved verified metrics directly from the DuckDB analytical warehouse.",
            "",
            "**Supporting Numbers (Actual Historicals):**",
            *summary_lines,
            "",
            "**Business Interpretation:** Metrics reflect cleaned delivered non-test orders with IST timestamps.",
            "**Limitations:** Post-launch metrics cover 56 days (`2026-09-28` to `2026-11-22`).",
            "**Data Source & Period:** DuckDB `zippto_analytics.duckdb`.",
        ]),
        "table": df,
    }
