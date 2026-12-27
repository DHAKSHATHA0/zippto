"""Consistent Indian Rupee (INR) currency, percentage, and delta formatters."""

from typing import Optional


def fmt_inr(val: Optional[float], decimals: int = 0) -> str:
    """Format numeric value as Indian Rupees (₹)."""
    if val is None:
        return "—"
    try:
        v = float(val)
    except (TypeError, ValueError):
        return "—"
    sign = "-" if v < 0 else ""
    v_abs = abs(v)
    if decimals == 0:
        return f"{sign}₹{v_abs:,.0f}"
    return f"{sign}₹{v_abs:,.{decimals}f}"


def fmt_pct(val: Optional[float], decimals: int = 2) -> str:
    """Format numeric value as percentage."""
    if val is None:
        return "—"
    try:
        return f"{float(val):.{decimals}f}%"
    except (TypeError, ValueError):
        return "—"


def fmt_int(val: Optional[float]) -> str:
    """Format integer with thousands separator."""
    if val is None:
        return "—"
    try:
        return f"{int(round(float(val))):,}"
    except (TypeError, ValueError):
        return "—"
