"""City name normalization using an explicit canonical mapping."""

from typing import Dict, Tuple
import pandas as pd

CITY_MAPPING = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def normalize_cities(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """
    Normalize city spellings to canonical names:
    Bengaluru, Mumbai, Gurugram, Hyderabad.

    Preserves `original_city` and flags any unknown city values.
    """
    out = df.copy()
    out["original_city"] = out["city"]
    cleaned_key = out["city"].astype(str).str.strip().str.lower()
    mapped = cleaned_key.map(CITY_MAPPING)

    unknown_mask = mapped.isna()
    unknown_values = out.loc[unknown_mask, "original_city"].value_counts(dropna=False).to_dict()
    if unknown_mask.any():
        raise ValueError(f"Found unknown city values: {unknown_values}")

    out["is_unknown_city"] = unknown_mask
    out["city"] = mapped
    transformed_rows = int((out["original_city"].astype(str) != out["city"]).sum())

    stats = {
        "total_rows": int(len(out)),
        "raw_distinct_cities": int(out["original_city"].nunique(dropna=False)),
        "canonical_distinct_cities": int(out["city"].nunique(dropna=False)),
        "transformed_rows": transformed_rows,
        "unknown_city_rows": int(unknown_mask.sum()),
        "canonical_counts": {str(k): int(v) for k, v in out["city"].value_counts().to_dict().items()},
    }
    return out, stats
