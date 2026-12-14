"""Data cleaning (SRS FR-05).

Every function returns a NEW DataFrame and never changes its input, so the
original upload stays untouched (SRS Rule 6). The caller stores the result as a
new dataset version and records the operations in its transformation log.
"""

import pandas as pd
from pandas.api import types as ptypes

NUMERIC_STRATEGIES = {"mean", "median", "zero"}
CASES = {"title", "lower", "upper"}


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
    result[column] = result[column].astype(object).where(result[column].notna(), value)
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
    result[column] = result[column].astype(object)
    result.loc[mask, column] = result.loc[mask, column].astype(str).str.strip()
    return result


def standardize_case(df: pd.DataFrame, column: str, case: str = "title") -> pd.DataFrame:
    """Return a copy where text like 'delhi', 'DELHI ' becomes 'Delhi'."""
    _require_column(df, column)
    if case not in CASES:
        raise ValueError(f"Unknown case '{case}'.")
    result = trim_whitespace(df, column)
    mask = result[column].notna()
    s = result.loc[mask, column].astype(str)
    result.loc[mask, column] = s.str.title() if case == "title" else s.str.lower() if case == "lower" else s.str.upper()
    return result


def convert_to_number(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Return a copy where a text column like '1,200' becomes numeric. Values that
    aren't numbers become empty (they are counted in the preview first)."""
    _require_column(df, column)
    result = df.copy()
    cleaned = result[column].astype(str).str.replace(",", "", regex=False).str.replace("₹", "", regex=False).str.strip()
    cleaned = cleaned.where(result[column].notna())
    result[column] = pd.to_numeric(cleaned, errors="coerce")
    return result


def preview_change(before: pd.DataFrame, after: pd.DataFrame) -> dict:
    """Summarise what an operation would change, for the before/after preview."""
    return {
        "rows_before": int(len(before)),
        "rows_after": int(len(after)),
        "rows_removed": int(len(before) - len(after)),
        "missing_before": int(before.isna().sum().sum()),
        "missing_after": int(after.isna().sum().sum()),
        "duplicates_before": int(before.duplicated().sum()) if len(before.columns) else 0,
        "duplicates_after": int(after.duplicated().sum()) if len(after.columns) else 0,
    }


# ---------- operations from the API (validated, allowlisted) ----------
def apply_operation(df: pd.DataFrame, op: dict) -> pd.DataFrame:
    kind = op.get("op")
    column = op.get("column")
    if kind == "remove_duplicates":
        return remove_duplicate_rows(df)
    if column is None:
        raise ValueError("This step needs a column.")
    if kind == "fill_missing":
        strategy = op.get("strategy", "median")
        if strategy == "value":
            return fill_missing_text(df, column, str(op.get("value", "Unknown"))[:100])
        return fill_missing_numeric(df, column, strategy)
    if kind == "drop_missing":
        return drop_rows_with_missing(df, column)
    if kind == "trim_whitespace":
        return trim_whitespace(df, column)
    if kind == "standardize_case":
        return standardize_case(df, column, op.get("case", "title"))
    if kind == "convert_numeric":
        return convert_to_number(df, column)
    raise ValueError(f"Unknown cleaning step '{kind}'.")


def apply_operations(df: pd.DataFrame, ops: list[dict]) -> pd.DataFrame:
    if not ops:
        raise ValueError("Choose at least one cleaning step.")
    if len(ops) > 30:
        raise ValueError("Too many steps at once.")
    result = df
    for op in ops:
        result = apply_operation(result, op)
    return result


def describe_operation(op: dict) -> str:
    kind, col = op.get("op"), op.get("column")
    if kind == "remove_duplicates":
        return "Remove duplicate rows"
    if kind == "fill_missing":
        s = op.get("strategy")
        how = f"“{op.get('value', 'Unknown')}”" if s == "value" else {"mean": "the average", "median": "the median", "zero": "0"}.get(s, s)
        return f"Fill empty “{col}” values with {how}"
    if kind == "drop_missing":
        return f"Remove rows where “{col}” is empty"
    if kind == "trim_whitespace":
        return f"Trim extra spaces in “{col}”"
    if kind == "standardize_case":
        return f"Make “{col}” capitalisation consistent"
    if kind == "convert_numeric":
        return f"Convert “{col}” to numbers"
    return str(kind)


def suggest_cleaning(df: pd.DataFrame, column_types: dict) -> list[dict]:
    """Detect common problems and propose a fix for each (nothing is applied)."""
    suggestions = []
    dupes = int(df.duplicated().sum()) if len(df.columns) else 0
    if dupes:
        suggestions.append({
            "id": "duplicates", "issue": f"{dupes} duplicate row{'s' if dupes != 1 else ''}",
            "severity": "high", "operation": {"op": "remove_duplicates"},
            "explanation": "Exact copies of another row usually come from copy-paste or double entry and inflate totals.",
        })
    for col in df.columns:
        c = str(col)
        kind = column_types.get(c)
        series = df[col]
        missing = int(series.isna().sum())
        if kind == "mixed":
            as_num = pd.to_numeric(series.dropna().astype(str).str.replace(",", "", regex=False), errors="coerce")
            bad = int(as_num.isna().sum())
            if as_num.notna().mean() >= 0.8:
                suggestions.append({
                    "id": f"convert:{c}", "issue": f"“{c}” mixes numbers and text ({bad} non-number value{'s' if bad != 1 else ''})",
                    "severity": "medium", "operation": {"op": "convert_numeric", "column": c},
                    "explanation": "Converting makes the column usable for totals and charts; values that aren't numbers become empty.",
                })
        if missing and kind != "empty":
            if kind == "numeric":
                op = {"op": "fill_missing", "column": c, "strategy": "median"}
                why = "The median isn't pulled by extreme values. You can also remove those rows instead."
            else:
                op = {"op": "fill_missing", "column": c, "strategy": "value", "value": "Unknown"}
                why = "Marks the gaps clearly instead of hiding them. You can also remove those rows instead."
            suggestions.append({
                "id": f"missing:{c}", "issue": f"{missing} empty value{'s' if missing != 1 else ''} in “{c}”",
                "severity": "medium", "operation": op, "explanation": why,
                "alternatives": [{"op": "drop_missing", "column": c}],
            })
        if kind in ("categorical", "mixed") and series.notna().any():
            text = series.dropna().astype(str)
            if (text != text.str.strip()).any():
                n = int((text != text.str.strip()).sum())
                suggestions.append({
                    "id": f"trim:{c}", "issue": f"{n} value{'s' if n != 1 else ''} in “{c}” have extra spaces",
                    "severity": "low", "operation": {"op": "trim_whitespace", "column": c},
                    "explanation": "“Delhi ” and “Delhi” would otherwise be counted as different values.",
                })
            stripped = text.str.strip()
            if stripped.nunique() > stripped.str.lower().nunique():
                suggestions.append({
                    "id": f"case:{c}", "issue": f"“{c}” has the same value in different capitalisation",
                    "severity": "low", "operation": {"op": "standardize_case", "column": c, "case": "title"},
                    "explanation": "For example “delhi” and “Delhi” — making them consistent groups them together.",
                })
    for s in suggestions:
        s["title"] = describe_operation(s["operation"])
    return suggestions
