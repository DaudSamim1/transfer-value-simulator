"""Small shared helpers."""
from __future__ import annotations

import pandas as pd


def compute_age(date_of_birth: object, at: pd.Timestamp | None = None) -> float | None:
    """Age in years (1 decimal) at ``at`` (defaults to today)."""
    dob = pd.to_datetime(date_of_birth, errors="coerce")
    if pd.isna(dob):
        return None
    ref = at if at is not None else pd.Timestamp.today()
    return round((ref - dob).days / 365.25, 1)


def clean_float(value: object) -> float | None:
    """Coerce to float, mapping NaN/None to None for JSON safety."""
    num = pd.to_numeric(value, errors="coerce")
    if pd.isna(num):
        return None
    return float(num)
