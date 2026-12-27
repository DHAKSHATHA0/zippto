"""Reusable enterprise SaaS UI components, grouped navigation, and Plotly theming."""

from typing import Optional
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.config import COLORS, CUSTOM_CSS

NAV_GROUPS = [
    (
        "Workspace & Setup",
        [
            ("app.py", "Home", "🏠"),
            ("pages/00_Login_and_Workspace.py", "Workspaces & Login", "🔐"),
            ("pages/10_Business_Settings_and_Team.py", "Settings, Stores & Team", "🏢"),
            ("pages/11_Data_Onboarding_and_Imports.py", "Data Onboarding", "📥"),
            ("pages/16_Data_Quality_and_Pilot_Ops.py", "Quality & Pilot Ops", "🛡️"),
        ],
    ),
    (
        "Retail Intelligence",
        [
            ("pages/12_Profit_Leak_Radar.py", "Profit Leak Radar", "🚨"),
            ("pages/13_Demand_Intelligence.py", "Demand Intelligence", "📈"),
            ("pages/14_Stockout_Risk_Intelligence.py", "Stockout Risk", "📦"),
            ("pages/15_AI_Action_Center.py", "AI Action Center", "⚡"),
        ],
    ),
    (
        "Decision & AI Tools",
        [
            ("pages/07_NightOps_Simulator.py", "NightOps Simulator", "🎛️"),
            ("pages/08_Ask_Zippto.py", "Ask Zippto AI", "💬"),
        ],
    ),
    (
        "Zippto Night Owl (Demo)",
        [
            ("pages/01_Executive_Overview.py", "Executive Overview", "📊"),
            ("pages/02_Night_Operations.py", "Night Operations", "🌙"),
            ("pages/03_City_Performance.py", "City Performance", "🏙️"),
            ("pages/04_Customer_Intelligence.py", "Customer Intelligence", "👥"),
            ("pages/05_Experiment_Analysis.py", "A/B Experiment", "🧪"),
            ("pages/06_Forecasting.py", "4-Week Forecasting", "🔮"),
            ("pages/09_Data_Quality.py", "Demo Data Audit", "✅"),
        ],
    ),
]


def render_sidebar_navigation(active_page: str = "") -> None:
    """Render compact grouped navigation and workspace status in the sidebar."""
    user = st.session_state.get("saas_user")
    bid = st.session_state.get("saas_business_id")
    if user:
        ws_text = f"Workspace ID: <code>{str(bid)[:8]}…</code>" if bid else "No workspace selected"
        st.sidebar.markdown(
            f'<div class="workspace-pill"><b>{user.get("full_name", "User")}</b><br/>'
            f'<span style="color:#2EC4B6;">Signed In</span> · {ws_text}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.sidebar.markdown(
            '<div class="workspace-pill"><b>Zippto Demo Mode</b><br/>'
            '<span style="color:#9FB0CC;">Sign in for tenant workspaces</span></div>',
            unsafe_allow_html=True,
        )

    for idx, (_group_name, items) in enumerate(NAV_GROUPS):
        if idx > 0:
            st.sidebar.markdown('<hr style="margin:0.35rem 0;border-color:#223052;"/>', unsafe_allow_html=True)
        for path, label, icon in items:
            is_active = bool(active_page and path.endswith(active_page))
            try:
                st.sidebar.page_link(path, label=label, icon=icon, use_container_width=True)
            except Exception:
                # Standalone AppTest.from_file runs outside multipage registry
                if is_active:
                    st.sidebar.caption(f"{icon} **{label}**")


def render_page_header(
    title: str,
    subtitle: str,
    active_page: str = "",
    badge: Optional[str] = None,
    badge_tone: str = "blue",
) -> None:
    """Inject enterprise CSS, render grouped sidebar nav, and display standardized page header."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    render_sidebar_navigation(active_page=active_page)
    badge_html = ""
    if badge:
        badge_html = f'<span class="status-badge badge-{badge_tone}">{badge}</span>'
    st.markdown(f"# {title} {badge_html}", unsafe_allow_html=True)
    if subtitle:
        st.caption(subtitle)


def render_kpi_card(label: str, value: str, subtext: Optional[str] = None, negative: bool = False) -> None:
    """Render a styled enterprise KPI card."""
    sub_html = ""
    if subtext:
        cls = "kpi-sub-neg" if negative else "kpi-sub"
        sub_html = f'<div class="{cls}">{subtext}</div>'
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_comparison(
    label: str,
    current_val: str,
    baseline_val: str,
    delta_text: str,
    positive: bool = True,
) -> None:
    """Render a side-by-side metric comparison card."""
    render_kpi_card(
        label=label,
        value=current_val,
        subtext=f"{delta_text} (vs {baseline_val})",
        negative=not positive,
    )


def render_insight_panel(title: str, body: str, tone: str = "info") -> None:
    """Render a structured insight or recommendation callout panel."""
    tone_cls = {
        "info": "",
        "positive": "insight-positive",
        "warning": "insight-warning",
        "negative": "insight-negative",
    }.get(tone, "")
    st.markdown(
        f'<div class="insight-box {tone_cls}"><b>{title}</b><br/>{body}</div>',
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, message: str, action_hint: Optional[str] = None) -> None:
    """Render a clear empty-state panel when data or filters yield no records."""
    hint_html = f'<br/><span style="color:#2EC4B6;">Next step: {action_hint}</span>' if action_hint else ""
    st.markdown(
        f'<div class="empty-state"><b>{title}</b><br/>'
        f'<span style="color:#9FB0CC;">{message}</span>{hint_html}</div>',
        unsafe_allow_html=True,
    )


def render_data_table(df: pd.DataFrame, height: Optional[int] = None) -> None:
    """Render a standardized, readable enterprise dataframe."""
    kwargs = {"use_container_width": True, "hide_index": True}
    if height is not None:
        kwargs["height"] = height
    st.dataframe(df, **kwargs)


def style_plotly(
    fig: go.Figure,
    title: str,
    height: int = 360,
    x_title: Optional[str] = None,
    y_title: Optional[str] = None,
) -> go.Figure:
    """Apply consistent dark-navy BI styling to a Plotly figure."""
    layout_kwargs = dict(
        title=dict(text=title, font=dict(size=14, color=COLORS["text_primary"]), x=0.01),
        paper_bgcolor=COLORS["card_navy"],
        plot_bgcolor=COLORS["card_navy"],
        font=dict(color=COLORS["text_primary"], size=12),
        height=height,
        margin=dict(l=44, r=20, t=46, b=42),
        legend=dict(bgcolor="rgba(0,0,0,0)", orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hoverlabel=dict(bgcolor=COLORS["card_elevated"], font_color=COLORS["text_primary"]),
        xaxis=dict(gridcolor="#233154", zerolinecolor="#233154"),
        yaxis=dict(gridcolor="#233154", zerolinecolor="#233154"),
    )
    if x_title:
        layout_kwargs["xaxis"]["title"] = x_title
    if y_title:
        layout_kwargs["yaxis"]["title"] = y_title
    fig.update_layout(**layout_kwargs)
    return fig
