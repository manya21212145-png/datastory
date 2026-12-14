"""Automatic data profiling (SRS FR-04).

All numbers here are computed by pandas; nothing is estimated. Results are plain
Python types so they can be stored as JSON and sent to the frontend.
"""

import math

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

# A text column is treated as a date column when at least this share of its
# non-empty values parse as dates.
DATE_PARSE_THRESHOLD = 0.9


def _clean_number(value) -> float | int | None:
    """Turn numpy numbers into JSON-safe Python numbers (NaN/inf become None)."""
    if value is None:
        return None
    value = value.item() if isinstance(value, np.generic) else value
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value


def _looks_like_dates(series: pd.Series, dayfirst: bool) -> bool:
    values = series.dropna()
    if values.empty or ptypes.is_numeric_dtype(values):
        return False
    parsed = pd.to_datetime(values.astype(str), errors="coerce", dayfirst=dayfirst, format="mixed")
    return parsed.notna().mean() >= DATE_PARSE_THRESHOLD


def infer_column_type(series: pd.Series, dayfirst: bool = True) -> str:
    """Return one of: numeric, categorical, datetime, boolean, mixed, empty."""
    non_null = series.dropna()
    if non_null.empty:
        return "empty"
    if ptypes.is_bool_dtype(series):
        return "boolean"
    if ptypes.is_numeric_dtype(series):
        return "numeric"
    if ptypes.is_datetime64_any_dtype(series):
        return "datetime"
    if _looks_like_dates(series, dayfirst):
        return "datetime"
    # Text column: is it mostly numbers stored as text, mixed with words?
    as_numbers = pd.to_numeric(non_null.astype(str).str.replace(",", "", regex=False), errors="coerce")
    numeric_share = as_numbers.notna().mean()
    if numeric_share == 1:
        return "numeric"
    if numeric_share > 0:
        return "mixed"
    return "categorical"


def iqr_outlier_count(series: pd.Series) -> int:
    """Count values outside 1.5 x IQR (the MVP outlier rule, SRS FR-04)."""
    values = pd.to_numeric(series, errors="coerce").dropna()
    if len(values) < 4:
        return 0
    q1, q3 = values.quantile(0.25), values.quantile(0.75)
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return int(((values < low) | (values > high)).sum())


def numeric_summary(series: pd.Series) -> dict:
    values = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if values.empty:
        return {"count": 0, "min": None, "max": None, "mean": None, "median": None, "std": None}
    return {
        "count": int(values.count()),
        "min": _clean_number(values.min()),
        "max": _clean_number(values.max()),
        "mean": _clean_number(values.mean()),
        "median": _clean_number(values.median()),
        # Sample standard deviation (ddof=1); None when there is only one value
        "std": _clean_number(values.std()) if len(values) > 1 else None,
        "outliers": iqr_outlier_count(values),
    }


def categorical_summary(series: pd.Series, top_n: int = 10) -> dict:
    counts = series.dropna().astype(str).value_counts()
    return {
        "unique": int(counts.size),
        "top_values": [{"value": k, "count": int(v)} for k, v in counts.head(top_n).items()],
        "most_common": counts.index[0] if not counts.empty else None,
        "least_common": counts.index[-1] if not counts.empty else None,
    }


def profile_dataframe(df: pd.DataFrame, dayfirst: bool = True) -> dict:
    """Return dimensions, inferred types, missing counts, duplicate count and summaries.

    `duplicate_rows` counts the *extra* copies: two identical rows -> 1 duplicate.
    That is the number of rows "Remove duplicates" would delete.
    """
    column_types = {str(c): infer_column_type(df[c], dayfirst) for c in df.columns}
    missing = {str(c): int(df[c].isna().sum()) for c in df.columns}

    numeric = {}
    categorical = {}
    for col in df.columns:
        kind = column_types[str(col)]
        if kind == "numeric":
            numeric[str(col)] = numeric_summary(df[col])
        elif kind in ("categorical", "mixed", "boolean"):
            categorical[str(col)] = categorical_summary(df[col])

    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "column_types": column_types,
        "missing_values": missing,
        "total_missing": int(sum(missing.values())),
        "duplicate_rows": int(df.duplicated().sum()) if len(df.columns) else 0,
        "unique_values": {str(c): int(df[c].nunique(dropna=True)) for c in df.columns},
        "numeric_summary": numeric,
        "categorical_summary": categorical,
        "warnings": [
            f"Column '{c}' mixes numbers and text." for c, t in column_types.items() if t == "mixed"
        ]
        + [f"Column '{c}' is completely empty." for c, t in column_types.items() if t == "empty"],
    }
