"""Configuration, dark-navy enterprise theme, and forecast freshness utilities."""

from datetime import date
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, RAW_FILES

APP_TITLE = "Zippto 2.0 — Retail Profit Intelligence"
APP_SUBTITLE = "Enterprise Unit Economics, Demand Intelligence & Decision Optimization Platform"

COLORS = {
    "bg_navy": "#0B132B",
    "sidebar_navy": "#101935",
    "card_navy": "#16213E",
    "card_elevated": "#1C284A",
    "border_slate": "#263558",
    "accent_cyan": "#3A86FF",
    "accent_teal": "#2EC4B6",
    "accent_amber": "#FFB703",
    "accent_red": "#E63946",
    "text_primary": "#F8F9FA",
    "text_muted": "#9FB0CC",
}

CUSTOM_CSS = """
<style>
    /* Global layout & typography */
    .stApp {
        background-color: #0B132B;
        color: #F8F9FA;
    }
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.2rem;
        max-width: 1380px;
    }
    h1, h2, h3 {
        letter-spacing: -0.015em;
        color: #F8F9FA;
    }
    /* Sidebar polish */
    div[data-testid="stSidebarNav"] {
        display: none;
    }
    section[data-testid="stSidebar"] {
        background-color: #101935;
        border-right: 1px solid #223052;
    }
    section[data-testid="stSidebar"] .block-container {
        padding-top: 1rem;
    }
    .nav-group-label {
        font-size: 0.68rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #7D91B3;
        margin: 0.65rem 0 0.25rem 0.2rem;
    }
    .workspace-pill {
        background-color: #16213E;
        border: 1px solid #263558;
        border-radius: 8px;
        padding: 8px 10px;
        margin-bottom: 0.6rem;
        font-size: 0.78rem;
        line-height: 1.35;
    }
    /* Enterprise KPI & comparison cards */
    div[data-testid="stMetric"] {
        background-color: #16213E;
        border: 1px solid #263558;
        border-radius: 10px;
        padding: 12px 15px;
    }
    .kpi-card {
        background-color: #16213E;
        border: 1px solid #263558;
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 10px;
    }
    .kpi-label {
        font-size: 0.74rem;
        font-weight: 600;
        color: #9FB0CC;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 4px;
    }
    .kpi-value {
        font-size: 1.42rem;
        font-weight: 700;
        color: #F8F9FA;
        line-height: 1.2;
    }
    .kpi-sub {
        font-size: 0.76rem;
        color: #2EC4B6;
        margin-top: 4px;
    }
    .kpi-sub-neg {
        font-size: 0.76rem;
        color: #E63946;
        margin-top: 4px;
    }
    /* Status badges & panels */
    .status-badge {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 600;
        letter-spacing: 0.03em;
        margin-left: 6px;
        vertical-align: middle;
    }
    .badge-teal { background-color: rgba(46, 196, 182, 0.16); color: #2EC4B6; border: 1px solid rgba(46, 196, 182, 0.45); }
    .badge-red { background-color: rgba(230, 57, 70, 0.16); color: #FF6B78; border: 1px solid rgba(230, 57, 70, 0.45); }
    .badge-amber { background-color: rgba(255, 183, 3, 0.15); color: #FFD166; border: 1px solid rgba(255, 183, 3, 0.45); }
    .badge-blue { background-color: rgba(58, 134, 255, 0.16); color: #70A9FF; border: 1px solid rgba(58, 134, 255, 0.45); }
    .insight-box {
        background-color: #141E3C;
        border: 1px solid #243358;
        border-left: 4px solid #3A86FF;
        padding: 12px 16px;
        border-radius: 8px;
        margin: 8px 0 12px 0;
        font-size: 0.90rem;
    }
    .insight-positive { border-left-color: #2EC4B6; }
    .insight-warning { border-left-color: #FFB703; }
    .insight-negative { border-left-color: #E63946; }
    .empty-state {
        background-color: #141E3C;
        border: 1px dashed #2E406B;
        border-radius: 10px;
        padding: 20px 22px;
        margin: 12px 0;
        text-align: left;
    }
</style>
"""


def check_forecast_freshness(max_forecast_date_str: str, reference_date: date = None) -> dict:
    """
    Check whether a forecast window has already ended relative to `reference_date` (defaults to today).
    """
    ref = reference_date or date.today()
    max_dt = date.fromisoformat(str(max_forecast_date_str)[:10])
    is_historical = max_dt < ref
    days_stale = (ref - max_dt).days if is_historical else 0
    return {
        "reference_date": ref.isoformat(),
        "forecast_end_date": max_dt.isoformat(),
        "is_historical": is_historical,
        "days_since_end": days_stale,
        "status_label": "HISTORICAL FORECAST (Window Ended)" if is_historical else "CURRENT FORECAST",
    }
