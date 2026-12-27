"""Timestamp normalization to timezone-aware Asia/Kolkata (IST)."""

from typing import Dict, Tuple
import pandas as pd


def normalize_timestamps(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """
    Normalize mixed UTC ('Z' / '+00:00') and naive IST timestamps to Asia/Kolkata.

    - Preserves `created_at` as `created_at_raw`.
    - Creates `timestamp_source` ('UTC' or 'IST_NAIVE').
    - Creates `created_at_ist` (datetime64[ns, Asia/Kolkata]) and `created_at_ist_iso` (str).
    """
    out = df.copy()
    raw_str = out["created_at"].astype(str).str.strip()
    out["created_at_raw"] = out["created_at"]

    is_utc = raw_str.str.endswith("Z") | raw_str.str.contains(r"\+00:00$", regex=True)
    out["timestamp_source"] = "IST_NAIVE"
    out.loc[is_utc, "timestamp_source"] = "UTC"

    ts_ist = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns, Asia/Kolkata]")

    if is_utc.any():
        parsed_utc = pd.to_datetime(raw_str[is_utc], utc=True, errors="coerce")
        ts_ist.loc[is_utc] = parsed_utc.dt.tz_convert("Asia/Kolkata")

    if (~is_utc).any():
        parsed_naive = pd.to_datetime(raw_str[~is_utc], errors="coerce")
        ts_ist.loc[~is_utc] = parsed_naive.dt.tz_localize("Asia/Kolkata")

    null_count = int(ts_ist.isna().sum())
    if null_count > 0:
        raise ValueError(f"Timestamp normalization produced {null_count} null/malformed timestamps!")

    out["created_at_ist"] = ts_ist
    out["created_at_ist_iso"] = ts_ist.dt.strftime("%Y-%m-%d %H:%M:%S%z")

    stats = {
        "total_rows": int(len(out)),
        "utc_rows": int(is_utc.sum()),
        "naive_ist_rows": int((~is_utc).sum()),
        "null_normalized_timestamps": null_count,
        "min_ist": str(ts_ist.min()),
        "max_ist": str(ts_ist.max()),
        "utc_by_source_system": {
            str(k): int(v)
            for k, v in out.groupby(["source_system", "timestamp_source"]).size().to_dict().items()
        },
    }
    return out, stats
