"""Compact, expandable global sidebar filters backed by st.session_state."""

from typing import Dict
import pandas as pd
import streamlit as st

ALL_CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
ALL_EXPERIMENTS = ["free_delivery", "control"]
ALL_SEGMENTS = ["Hybrid", "Day-Only", "Night-Only"]


def init_filter_state() -> None:
    """Initialize global filter defaults in session_state."""
    defaults = {
        "filter_cities": list(ALL_CITIES),
        "filter_weeks": (9, 16),
        "filter_day_night": ["Night", "Day"],
        "filter_hours": (0, 23),
        "filter_experiment": list(ALL_EXPERIMENTS),
        "filter_segments": list(ALL_SEGMENTS),
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _reset_filters_callback() -> None:
    st.session_state["filter_cities"] = list(ALL_CITIES)
    st.session_state["filter_weeks"] = (9, 16)
    st.session_state["filter_day_night"] = ["Night", "Day"]
    st.session_state["filter_hours"] = (0, 23)
    st.session_state["filter_experiment"] = list(ALL_EXPERIMENTS)
    st.session_state["filter_segments"] = list(ALL_SEGMENTS)


def render_sidebar_filters(show_segment_filter: bool = False) -> Dict:
    """Render compact expandable sidebar filters and return active filter dictionary."""
    init_filter_state()
    w = st.session_state["filter_weeks"]
    c_count = len(st.session_state["filter_cities"])
    summary = f"W{w[0]}–W{w[1]} · {c_count}/4 Cities · {'/'.join(st.session_state['filter_day_night']) or 'None'}"

    with st.sidebar.expander(f"Filters ({summary})", expanded=False):
        cities = st.multiselect("Cities", options=ALL_CITIES, key="filter_cities")
        weeks = st.slider("Week Range (1–8 Pre, 9–16 Post)", min_value=1, max_value=16, key="filter_weeks")
        day_night = st.multiselect("Day / Night Band", options=["Night", "Day"], key="filter_day_night")
        hours = st.slider("Hour of Day (IST)", min_value=0, max_value=23, key="filter_hours")
        exp_groups = st.multiselect("Experiment Group", options=ALL_EXPERIMENTS, key="filter_experiment")
        segments = ALL_SEGMENTS
        if show_segment_filter:
            segments = st.multiselect("Customer Segment", options=ALL_SEGMENTS, key="filter_segments")
        st.button("Reset Filters", on_click=_reset_filters_callback, use_container_width=True)

    return {
        "cities": cities,
        "weeks": weeks,
        "day_night": day_night,
        "hours": hours,
        "experiment_groups": exp_groups,
        "segments": segments,
    }


def apply_order_filters(df: pd.DataFrame, filters: Dict) -> pd.DataFrame:
    """Apply global filters safely to order-level DataFrame."""
    if df.empty:
        return df
    mask = (
        df["city"].isin(filters["cities"])
        & (df["week_number"] >= filters["weeks"][0])
        & (df["week_number"] <= filters["weeks"][1])
        & df["day_night"].isin(filters["day_night"])
        & (df["order_hour"] >= filters["hours"][0])
        & (df["order_hour"] <= filters["hours"][1])
        & df["experiment_group"].isin(filters["experiment_groups"])
    )
    return df[mask].copy()


def apply_customer_filters(df: pd.DataFrame, filters: Dict) -> pd.DataFrame:
    """Apply city, experiment, and segment filters to customer_features DataFrame."""
    if df.empty:
        return df
    mask = (
        df["city"].isin(filters["cities"])
        & df["experiment_group"].isin(filters["experiment_groups"])
        & df["segment"].isin(filters["segments"])
    )
    return df[mask].copy()
