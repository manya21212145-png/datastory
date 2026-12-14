"""Allowlisted analytical operations (SRS FR-06, FR-09).

Ask Your Data maps a question to ONE of the functions in OPERATIONS with validated
arguments. Model-generated code is never executed.
"""

import pandas as pd
from pandas.api import types as ptypes


def _numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        raise KeyError(f"Unknown column: {column}")
    if not ptypes.is_numeric_dtype(df[column]):
        raise ValueError(f"Column '{column}' is not numeric.")
    return df[column]


def _category_column(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        raise KeyError(f"Unknown column: {column}")
    return df[column]


def total(df: pd.DataFrame, column: str) -> float:
    """Sum of a validated numeric column."""
    return float(_numeric_column(df, column).sum())


def average(df: pd.DataFrame, column: str) -> float | None:
    values = _numeric_column(df, column).dropna()
    return float(values.mean()) if not values.empty else None


def group_totals(df: pd.DataFrame, category: str, value: str, top_n: int | None = None) -> list[dict]:
    """Sum of `value` per `category`, highest first."""
    _category_column(df, category)
    _numeric_column(df, value)
    grouped = df.groupby(category, dropna=True)[value].sum().sort_values(ascending=False)
    if top_n is not None:
        grouped = grouped.head(top_n)
    return [{"category": str(k), "value": float(v)} for k, v in grouped.items()]


def top_category(df: pd.DataFrame, category: str, value: str) -> dict:
    """Category with the highest total `value`."""
    rows = group_totals(df, category, value, top_n=1)
    if not rows:
        raise ValueError("No data to compare.")
    return rows[0]


def bottom_category(df: pd.DataFrame, category: str, value: str) -> dict:
    rows = group_totals(df, category, value)
    if not rows:
        raise ValueError("No data to compare.")
    return rows[-1]


def correlation(df: pd.DataFrame, x: str, y: str) -> float | None:
    """Pearson correlation between two numeric columns.

    Returns None when there are fewer than 3 paired values or a column is constant.
    A correlation is never described as causation (SRS Rule 4).
    """
    pair = pd.DataFrame({"x": _numeric_column(df, x), "y": _numeric_column(df, y)}).dropna()
    if len(pair) < 3 or pair["x"].nunique() < 2 or pair["y"].nunique() < 2:
        return None
    return float(pair["x"].corr(pair["y"]))


def monthly_totals(df: pd.DataFrame, date: str, value: str, dayfirst: bool = True) -> list[dict]:
    """Sum of `value` per calendar month, oldest first."""
    _category_column(df, date)
    _numeric_column(df, value)
    dates = pd.to_datetime(df[date], errors="coerce", dayfirst=dayfirst, format="mixed")
    frame = pd.DataFrame({"month": dates.dt.to_period("M"), "value": df[value]}).dropna()
    grouped = frame.groupby("month")["value"].sum().sort_index()
    return [{"month": str(k), "value": float(v)} for k, v in grouped.items()]


# The only operations the question assistant may call.
OPERATIONS = {
    "total": total,
    "average": average,
    "group_totals": group_totals,
    "top_category": top_category,
    "bottom_category": bottom_category,
    "correlation": correlation,
    "monthly_totals": monthly_totals,
}
