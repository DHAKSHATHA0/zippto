"""Generate Phase 10 Executive CFO Report PDF and Technical Project Report PDF."""

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, REPORTS_DIR

NAVY = colors.HexColor("#0B132B")
SLATE = colors.HexColor("#1C2541")
CYAN = colors.HexColor("#1D4ED8")
TEAL = colors.HexColor("#0F766E")
LIGHT_BG = colors.HexColor("#F1F5F9")


def _make_charts(chart_dir: Path) -> dict:
    """Create crisp Matplotlib charts from audited processed CSVs."""
    chart_dir.mkdir(parents=True, exist_ok=True)
    paths = {}

    # 1. City Night CM per Order
    city_df = pd.read_csv(PROCESSED_DIR / "city_economics.csv")
    cn = city_df[city_df["day_night"] == "Night"].sort_values("contribution_margin_per_order_inr")
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    bar_colors = ["#DC2626" if v < -20 else "#F59E0B" for v in cn["contribution_margin_per_order_inr"]]
    ax.barh(cn["city"], cn["contribution_margin_per_order_inr"], color=bar_colors)
    ax.axvline(0, color="#334155", linewidth=0.9)
    ax.set_title("Night Contribution Margin per Order by City (INR)", fontsize=11, fontweight="bold")
    ax.set_xlabel("INR per Order")
    for i, v in enumerate(cn["contribution_margin_per_order_inr"]):
        ax.text(v - 1.5 if v < 0 else v + 1, i, f"{v:.2f}", va="center", ha="right" if v < 0 else "left", fontsize=9, color="white" if v < -15 else "black")
    plt.tight_layout()
    p1 = chart_dir / "city_night_cm.png"
    fig.savefig(p1, dpi=180)
    plt.close(fig)
    paths["city_night_cm"] = str(p1)

    # 2. Weekly Novelty Decay
    wk_df = pd.read_csv(PROCESSED_DIR / "experiment_weekly_metrics.csv")
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    ax.plot(wk_df["experiment_week"], wk_df["order_lift_pct"], marker="o", color="#1D4ED8", linewidth=2.2)
    ax.axhline(0, color="#64748B", linestyle="--", linewidth=1)
    ax.set_title("A/B Experiment Weekly Novelty Decay: Night Order Lift (%)", fontsize=11, fontweight="bold")
    ax.set_xlabel("Experiment Week (Weeks 1–8 Post-Launch)")
    ax.set_ylabel("Relative Lift (%)")
    for _, r in wk_df.iterrows():
        ax.annotate(f"{r['order_lift_pct']:.1f}%", (r["experiment_week"], r["order_lift_pct"]), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=8)
    plt.tight_layout()
    p2 = chart_dir / "novelty_decay.png"
    fig.savefig(p2, dpi=180)
    plt.close(fig)
    paths["novelty_decay"] = str(p2)

    # 3. NightOps Scenario Comparison
    comp = pd.read_csv(PROCESSED_DIR / "scenario_comparison.csv").sort_values("contribution_margin_inr")
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    c_bars = ["#0F766E" if p else "#DC2626" for p in comp["is_profitable"]]
    ax.barh(comp["scenario"], comp["contribution_margin_inr"] / 1e5, color=c_bars)
    ax.axvline(0, color="#334155", linewidth=0.9)
    ax.set_title("NightOps Scenarios: 56-Night Contribution Margin (INR Lakhs)", fontsize=11, fontweight="bold")
    ax.set_xlabel("Contribution Margin (INR Lakhs)")
    ax.tick_params(axis="y", labelsize=8)
    plt.tight_layout()
    p3 = chart_dir / "nightops_scenarios.png"
    fig.savefig(p3, dpi=180)
    plt.close(fig)
    paths["nightops_scenarios"] = str(p3)

    # 4. Architecture Diagram (for Technical Report)
    fig, ax = plt.subplots(figsize=(6.8, 3.2))
    ax.axis("off")
    boxes = [
        (0.02, 0.55, 0.16, 0.30, "Phase 1–2\nRaw CSVs -> ETL\n(Dedup, IST, Refunds)"),
        (0.22, 0.55, 0.16, 0.30, "Phase 3\nDuckDB Warehouse\n(10 Views, 12 Qs)"),
        (0.42, 0.55, 0.16, 0.30, "Phase 4–5\nUnit Econ, RCT\nCustomer & Forecast"),
        (0.62, 0.55, 0.16, 0.30, "Phase 6–7\nNightOps Simulator\n& Ask Zippto AI"),
        (0.82, 0.55, 0.16, 0.30, "Phase 8\nStreamlit 9-Page\nExecutive Dashboard"),
        (0.22, 0.10, 0.56, 0.25, "Phase 9 Quality & Validation Gate: 36 Pytest Tests + 15/15 Reconciliation Checks"),
    ]
    for x, y, w, h, txt in boxes:
        rect = plt.Rectangle((x, y), w, h, facecolor="#E2E8F0" if y > 0.4 else "#DBEAFE", edgecolor="#1E293B", linewidth=1.3)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=8, fontweight="bold", color="#0F172A")
    for x in [0.18, 0.38, 0.58, 0.78]:
        ax.annotate("", xy=(x + 0.04, 0.70), xytext=(x, 0.70), arrowprops=dict(arrowstyle="->", color="#1D4ED8", lw=1.8))
    ax.set_title("Zippto NightOps Intelligence — End-to-End Architecture", fontsize=11, fontweight="bold")
    p4 = chart_dir / "architecture_diagram.png"
    fig.savefig(p4, dpi=180, bbox_inches="tight")
    plt.close(fig)
    paths["architecture"] = str(p4)

    return paths


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("ZTitle", parent=base["Title"], fontSize=20, textColor=NAVY, spaceAfter=8),
        "h1": ParagraphStyle("ZH1", parent=base["Heading1"], fontSize=13, textColor=CYAN, spaceBefore=12, spaceAfter=6),
        "body": ParagraphStyle("ZBody", parent=base["Normal"], fontSize=9.5, leading=13.5, spaceAfter=6),
        "bullet": ParagraphStyle("ZBullet", parent=base["Normal"], fontSize=9.5, leading=13.5, leftIndent=14, spaceAfter=4),
    }


def _styled_table(data, col_widths=None):
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SLATE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def build_cfo_report(charts: dict) -> None:
    """Create reports/Zippto_CFO_Executive_Report.pdf."""
    out_path = REPORTS_DIR / "Zippto_CFO_Executive_Report.pdf"
    doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=0.65 * inch, rightMargin=0.65 * inch, topMargin=0.65 * inch, bottomMargin=0.65 * inch)
    st = _styles()
    story = [
        Paragraph("ZIPPTO NIGHT OWL — CFO EXECUTIVE REPORT", st["title"]),
        Paragraph("Unit Economics, A/B Experimentation, Customer Retention & NightOps Decision Strategy | December 26, 2026", st["body"]),
        Spacer(1, 8),

        Paragraph("1. Executive Summary", st["h1"]),
        Paragraph(
            "Eight weeks ago (September 28, 2026), Zippto launched midnight-to-4 AM grocery delivery across Bengaluru, Mumbai, Gurugram, and Hyderabad, "
            "accompanied by a 42,000-customer randomized experiment testing free night delivery against standard ₹25 pricing. "
            "Audited financial results show that night delivery is currently <b>loss-making at -₹714,893.05 (-₹24.36/order)</b> across 29,343 night orders. "
            "We recommend <b>discontinuing blanket free delivery and 02:00–04:00 / low-density city night operations</b>, and piloting a focused "
            "<b>Bengaluru + Mumbai (00:00–02:00 IST, ₹30 delivery fee)</b> model projected by NightOps to yield <b>+₹290,388.56 (+₹23.15/order)</b>.",
            st["body"],
        ),

        Paragraph("2. Business Performance (Audited Historical Actuals)", st["h1"]),
        _styled_table([
            ["Metric", "Night (00:00–04:00)", "Day (04:00–24:00)", "Total / Combined"],
            ["Delivered Orders (16 Weeks)", "—", "—", "316,981"],
            ["Post-Launch Delivered Orders (Weeks 9–16)", "29,343 (16.89%)", "144,383 (83.11%)", "173,726"],
            ["Average Order Value (GMV)", "₹475.08", "₹575.30", "₹558.37"],
            ["On-Time Delivery % / Refund Rate %", "80.31% / 2.72%", "66.58% / 1.81%", "68.90% / 1.96%"],
            ["Net Revenue Contribution", "₹3,253,201.95", "₹19,736,432.55", "₹22,989,634.50"],
            ["Variable Costs (Rider + ₹7 Packaging)", "₹1,907,295.00", "₹6,036,951.00", "₹7,944,246.00"],
            ["Fixed Night Store Cost (896 store-nights)", "₹2,060,800.00", "₹0.00", "₹2,060,800.00"],
            ["Contribution Margin (CM)", "-₹714,893.05", "+₹13,699,481.55", "+₹12,984,588.50"],
            ["Contribution Margin per Order", "-₹24.36", "+₹94.88", "+₹74.74"],
        ], col_widths=[2.4 * inch, 1.45 * inch, 1.45 * inch, 1.45 * inch]),
        Spacer(1, 8),

        Paragraph("3. City Profitability", st["h1"]),
        Paragraph(
            "All four cities generate positive variable margin per night order (₹44.85–₹47.12), but fixed store overhead (₹2,300/store-night = ₹515,200/city) "
            "creates severe losses in low-density markets: <b>Hyderabad (-₹54.67/order)</b> and <b>Gurugram (-₹53.49/order)</b> lose over 4x more per order than "
            "<b>Mumbai (-₹12.34/order)</b> and <b>Bengaluru (-₹4.69/order)</b>.",
            st["body"],
        ),
        Image(charts["city_night_cm"], width=5.8 * inch, height=2.8 * inch),
        PageBreak(),

        Paragraph("4. Free-Delivery A/B Experiment Findings (N = 42,000, ITT)", st["h1"]),
        Paragraph(
            "Randomization passed all balance checks (SRM p=0.3389, pre-experiment orders p=0.8257). Free delivery increased night orders per assigned user "
            "by <b>+14.86%</b> (0.7467 vs 0.6501; 95% CI [+10.10%, +19.93%]; p=1.66e-10). However, <b>weekly lift decayed from +36.57% in Week 1 to -0.03% in Week 8</b> "
            "(p=0.994), daytime spillover was statistically insignificant (+0.95%, p=0.275), and <b>variable CM per assigned user fell -33.13% (-₹12.73/user)</b>.",
            st["body"],
        ),
        Image(charts["novelty_decay"], width=5.8 * inch, height=2.8 * inch),

        Paragraph("5. Customer Intelligence & Retention", st["h1"]),
        Paragraph(
            "Post-launch active customers split into <b>Day-Only (28,612; 76.1%)</b>, <b>Hybrid (7,740; 20.6%)</b>, and <b>Night-Only (1,228; 3.3%)</b>. "
            "While the night repeat rate is 85.72% (7,687 repeat vs 1,281 occasional) and Hybrid users retain at ~58% weekly, historical 8-week realized spending "
            "is not true forward LTV, and the RCT proves night subsidies do not cause incremental daytime orders.",
            st["body"],
        ),

        Paragraph("6. Four-Week Demand Forecasting (Historical Forecast Output)", st["h1"]),
        Paragraph(
            "Chronological evaluation (42-day train / 14-day test) selected <b>Moving Average (14d DoW)</b> (MAE=14.00, RMSE=18.55, MAPE=2.82%, Bias=+5.00). "
            "Its 28-day forecast for <b>2026-11-23 to 2026-12-20</b> (ended relative to 2026-12-26, labeled as a <b>historical forecast</b>) projected "
            "14,210 night orders (peak 38 riders/night in Bengaluru, 34 in Mumbai, 20 in Gurugram, 20 in Hyderabad) and -₹378,614.64 baseline CM.",
            st["body"],
        ),
        PageBreak(),

        Paragraph("7. NightOps Decision Scenarios", st["h1"]),
        Paragraph(
            "<b>Scenario G (Bengaluru + Mumbai, 00:00–02:00 IST, ₹30 delivery fee)</b> is the only profitable scenario tested: "
            "<b>12,544.5 simulated orders</b>, <b>+₹290,388.56 contribution margin (+₹23.15/order)</b>, improving CM by +₹1,005,281.61 vs baseline. "
            "<i>Important Disclosure:</i> Scenario G relies on a documented -4% per ₹10 fee elasticity assumption above ₹25 and is a simulated estimate, not a causal RCT result.",
            st["body"],
        ),
        Image(charts["nightops_scenarios"], width=6.1 * inch, height=3.8 * inch),

        Paragraph("8. Phased Implementation Recommendation & KPIs", st["h1"]),
        Paragraph("• <b>Phase 1 (Immediate):</b> End blanket free delivery; exit 02:00–04:00 window and pause Gurugram/Hyderabad night stores.", st["bullet"]),
        Paragraph("• <b>Phase 2 (4-Week Pilot):</b> Run Bengaluru & Mumbai 00:00–02:00 IST with a ₹30 delivery fee (fallback to ₹25 if volume drops >10%).", st["bullet"]),
        Paragraph("• <b>KPIs to Monitor:</b> Store-night CM (target >₹0), orders/store-night (break-even ~32–36 at ₹30 fee), rider utilization, and Hybrid customer retention.", st["bullet"]),
    ]
    doc.build(story)


def build_technical_report(charts: dict) -> None:
    """Create reports/Zippto_Technical_Project_Report.pdf."""
    out_path = REPORTS_DIR / "Zippto_Technical_Project_Report.pdf"
    doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=0.65 * inch, rightMargin=0.65 * inch, topMargin=0.65 * inch, bottomMargin=0.65 * inch)
    st = _styles()
    story = [
        Paragraph("ZIPPTO NIGHT OPS INTELLIGENCE — TECHNICAL PROJECT REPORT", st["title"]),
        Paragraph("Data Engineering, DuckDB Analytics, Econometrics, Forecasting, NightOps & Ask Zippto | December 26, 2026", st["body"]),
        Spacer(1, 8),

        Paragraph("1. End-to-End System Architecture", st["h1"]),
        Image(charts["architecture"], width=6.4 * inch, height=2.9 * inch),
        Spacer(1, 6),

        Paragraph("2. Data Engineering & Cleaning Pipeline (Phase 1–2)", st["h1"]),
        Paragraph(
            "Raw data (340,249 rows in orders.csv, 42,000 customers, 240 riders, 28 stores) exhibited 3,702 duplicate order_ids (0 attribute mismatches), "
            "102,224 UTC-stamped legacy_pos rows vs 238,025 naive IST app rows, 13 city spelling variants, 917 raw test rows (900 unique), and 10,005 unique REFUNDED rows (-R suffix). "
            "The reproducible ETL (`src/ingestion/run_etl.py`) produces `cleaned_orders` (325,642) and `analytical_orders` (316,981 delivered) in `zippto_analytics.duckdb`, "
            "with 100% Pandas-to-DuckDB reconciliation.",
            st["body"],
        ),

        Paragraph("3. SQL Analytics & Unit Economics Engine (Phase 3–4)", st["h1"]),
        Paragraph(
            "Ten reusable DuckDB views power all 12 business questions and unit economics: `Net Revenue = 22% * (GMV - Discount - Refunded_GMV) + Delivery_Fee`; "
            "`Contribution Margin = Net Revenue - Hourly_Rider_Cost - ₹7_Packaging - ₹2,300/Store-Night` across all 896 post-launch store-nights (56 nights x 16 stores). "
            "Experimentation uses user-level ITT (N=42,000) with Welch's t-test, Mann-Whitney U, and 2,000-resample user-level bootstrap 95% CIs.",
            st["body"],
        ),

        Paragraph("4. Customer Intelligence & Forecasting (Phase 5)", st["h1"]),
        Paragraph(
            "Customers are partitioned into mutually exclusive segments (Day-Only, Hybrid, Night-Only) and separate night frequency tiers (Repeat vs Occasional). "
            "Four forecasting models (14d DoW Moving Average, Holt-Winters, Ridge Fourier GAM, Recursive XGBoost) were evaluated on a strict 42d/14d chronological split without leakage.",
            st["body"],
        ),

        Paragraph("5. NightOps Simulator, Ask Zippto AI & Streamlit Dashboard (Phase 6–8)", st["h1"]),
        Paragraph(
            "NightOps (`src/nightops/`) reuses Phase 4 accounting with evidence-tiered demand response (RCT lift, empirical hourly shares, and conservative/base/optimistic assumptions). "
            "Ask Zippto (`src/ask_zippto/`) enforces read-only SELECT/WITH SQL validation against 19 approved tables/views, integrates NightOps and Phase 5 forecasts, and supports offline deterministic fallback. "
            "The 9-page dark-navy Streamlit app (`app/app.py`) shares `st.session_state` filters and `@st.cache_data` loaders.",
            st["body"],
        ),

        Paragraph("6. Validation & Audit Summary (Phase 9)", st["h1"]),
        _styled_table([
            ["Verification Layer", "Scope", "Result"],
            ["Pytest Automated Suite", "36 tests across Phases 2–8 (cleaning, SQL, unit econ, NightOps, AI, UI)", "36 / 36 PASSED (80.01s)"],
            ["Data & Financial Reconciliation", "15 metrics across raw CSVs, DuckDB, order_economics, Scenario G", "15 / 15 PASSED (0.00 diff)"],
            ["Streamlit Syntax Check", "`python -m compileall -q app/` across all 9 pages + core", "PASSED (exit 0)"],
        ], col_widths=[2.0 * inch, 3.1 * inch, 1.65 * inch]),
    ]
    doc.build(story)


def main():
    chart_dir = REPORTS_DIR / "charts"
    charts = _make_charts(chart_dir)
    build_cfo_report(charts)
    build_technical_report(charts)
    print("Generated Zippto_CFO_Executive_Report.pdf and Zippto_Technical_Project_Report.pdf successfully!")


if __name__ == "__main__":
    main()
