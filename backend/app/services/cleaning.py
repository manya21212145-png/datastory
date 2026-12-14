"""Data cleaning (SRS FR-05).

Every function returns a NEW DataFrame and never changes its input, so the
original upload stays untouched (SRS Rule 6). The caller stores the result as a
new dataset version and records the operation in its transformation log.
"""

import pandas as pd
from pandas.api import types as ptypes

NUMERIC_STRATEGIES = {"mean", "median", "zero"}


def _require_column(df: pd.DataFrame, column: str) -> None:
    if column not in df.columns:
        raise KeyError(f"Unknown column: {column}")


def remove_duplicate_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with exact duplicate rows removed (first copy kept)."""
    return df.drop_duplicates(keep="first").reset_index(drop=True)


def fill_missing_numeric(df: pd.DataFrame, column: str, strategy: str) -> pd.DataFrame:
    """Return a copy with missing values in a numeric column filled.

    strategy: "mean", "median" or "zero". Raises ValueError for a non-numeric
    column or an unknown strategy.
    """
    _require_column(df, column)
    if strategy not in NUMERIC_STRATEGIES:
        raise ValueError(f"Unknown strategy '{strategy}'. Use one of {sorted(NUMERIC_STRATEGIES)}.")
    if not ptypes.is_numeric_dtype(df[column]):
        raise ValueError(f"Column '{column}' is not numeric.")
    if strategy == "mean":
        value = df[column].mean()
    elif strategy == "median":
        value = df[column].median()
    else:
        value = 0
    result = df.copy()
    result[column] = result[column].fillna(value)
    return result


def fill_missing_text(df: pd.DataFrame, column: str, value: str = "Unknown") -> pd.DataFrame:
    """Return a copy with missing values in a text column replaced by `value`."""
    _require_column(df, column)
    result = df.copy()
    result[column] = result[column].fillna(value)
    return result


def drop_rows_with_missing(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Return a copy without the rows where `column` is empty."""
    _require_column(df, column)
    return df.dropna(subset=[column]).reset_index(drop=True)


def trim_whitespace(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Return a copy with leading/trailing spaces removed from a text column."""
    _require_column(df, column)
    result = df.copy()
    mask = result[column].notna()
    result.loc[mask, column] = result.loc[mask, column].astype(str).str.strip()
    return result


def preview_change(before: pd.DataFrame, after: pd.DataFrame) -> dict:
    """Summarise what an operation would change, for the before/after preview."""
    return {
        "rows_before": int(len(before)),
        "rows_after": int(len(after)),
        "rows_removed": int(len(before) - len(after)),
        "missing_before": int(before.isna().sum().sum()),
        "missing_after": int(after.isna().sum().sum()),
    }
