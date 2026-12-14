"""Chart recommendations, chart data, KPIs and dashboard filters (SRS FR-07, FR-10).

All chart numbers are computed here, on the server. The browser only draws them.
"""

import math
import re

import numpy as np
import pandas as pd

CHART_TYPES = {"bar", "line", "area", "pie", "donut", "histogram", "scatter", "box"}
AGGS = {"sum", "mean", "count", "median", "min", "max"}
AGG_LABELS = {"sum": "Total", "mean": "Average", "count": "Count", "median": "Median", "min": "Minimum", "max": "Maximum"}
MONEY_HINTS = re.compile(r"revenue|sales|amount|price|profit|income|cost|total|value|salary|spend|fee", re.I)


class ChartError(ValueError):
    pass


def _num(v):
    if v is None:
        return None
    v = float(v)
    if math.isnan(v) or math.isinf(v):
        return None
    return round(v, 4)


def parse_dates(series: pd.Series, dayfirst: bool = True) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    return pd.to_datetime(series.astype(str).where(series.notna()), errors="coerce", dayfirst=dayfirst, format="mixed")


def main_numeric(types: dict) -> str | None:
    nums = [c for c, t in types.items() if t == "numeric"]
    if not nums:
        return None
    money = [c for c in nums if MONEY_HINTS.search(c)]
    return money[0] if money else nums[-1]


def categorical_columns(df: pd.DataFrame, types: dict, max_unique: int = 30) -> list[str]:
    return [c for c, t in types.items() if t in ("categorical", "boolean") and 1 < df[c].nunique() <= max_unique]


# ---------- filters ----------
def apply_filters(df: pd.DataFrame, types: dict, filters: dict | None) -> pd.DataFrame:
    """filters = {"categories": {col: [values]}, "date_column": col, "date_from": "YYYY-MM-DD", "date_to": ...}"""
    if not filters:
        return df
    out = df
    for col, values in (filters.get("categories") or {}).items():
        if col in out.columns and values:
            wanted = {str(v) for v in values}
            out = out[out[col].astype(str).isin(wanted)]
    date_col = filters.get("date_column")
    if date_col and date_col in out.columns and (filters.get("date_from") or filters.get("date_to")):
        dates = parse_dates(out[date_col])
        mask = pd.Series(True, index=out.index)
        if filters.get("date_from"):
            mask &= dates >= pd.Timestamp(filters["date_from"])
        if filters.get("date_to"):
            mask &= dates <= pd.Timestamp(filters["date_to"])
        out = out[mask]
    return out


def filter_options(df: pd.DataFrame, types: dict) -> dict:
    cats = {c: sorted(df[c].dropna().astype(str).unique().tolist())[:50] for c in categorical_columns(df, types, 50)}
    dates = {}
    for c, t in types.items():
        if t == "datetime":
            d = parse_dates(df[c]).dropna()
            if not d.empty:
                dates[c] = {"min": d.min().date().isoformat(), "max": d.max().date().isoformat()}
    return {"categories": cats, "dates": dates}


# ---------- KPIs ----------
def kpis(df: pd.DataFrame, types: dict) -> list[dict]:
    cards = [{"label": "Records", "value": int(len(df)), "format": "number"}]
    nums = [c for c, t in types.items() if t == "numeric"]
    nums = sorted(nums, key=lambda c: 0 if MONEY_HINTS.search(c) else 1)[:2]
    for c in nums:
        values = pd.to_numeric(df[c], errors="coerce")
        cards.append({"label": f"Total {c}", "value": _num(values.sum()), "format": "number", "column": c})
        cards.append({"label": f"Average {c}", "value": _num(values.mean()) if values.notna().any() else None,
                      "format": "number", "column": c})
    main = main_numeric(types)
    cats = categorical_columns(df, types)
    if main and cats and len(df):
        grouped = df.groupby(cats[0])[main].sum(numeric_only=True).sort_values(ascending=False)
        if not grouped.empty:
            cards.append({"label": f"Top {cats[0]} by {main}", "value": str(grouped.index[0]), "format": "text",
                          "detail": _num(grouped.iloc[0])})
    return cards[:6]


# ---------- chart data ----------
def _aggregate(groups, y: str | None, agg: str) -> pd.Series:
    if agg == "count" or not y:
        return groups.size()
    return getattr(groups[y], agg)()


def validate_spec(spec: dict, types: dict) -> dict:
    kind = spec.get("type")
    if kind not in CHART_TYPES:
        raise ChartError("Choose a chart type.")
    x, y = spec.get("x"), spec.get("y")
    agg = spec.get("agg") or ("count" if not y else "sum")
    if agg not in AGGS:
        raise ChartError("Unknown aggregation.")
    for col in (x, y):
        if col and col not in types:
            raise ChartError(f"Column “{col}” doesn't exist.")
    if y and agg != "count" and types.get(y) != "numeric":
        raise ChartError(f"“{y}” isn't a number column, so it can't be added up. Use Count instead.")
    if kind in ("bar", "pie", "donut", "line", "area") and not x:
        raise ChartError("Choose a column for the X-axis.")
    if kind in ("histogram", "box") and (not y or types.get(y) != "numeric"):
        raise ChartError("Choose a number column for the Y-axis.")
    if kind == "scatter" and (types.get(x) != "numeric" or types.get(y) != "numeric"):
        raise ChartError("A scatter plot needs two number columns.")
    return {**spec, "agg": agg, "limit": max(3, min(int(spec.get("limit") or 12), 50))}


def chart_data(df: pd.DataFrame, types: dict, spec: dict) -> dict:
    spec = validate_spec(spec, types)
    if spec["type"] == "box" and spec.get("x") and types.get(spec["x"]) not in ("categorical", "boolean"):
        spec = {**spec, "x": None, "title": None}  # box plots group by a category only
    kind, x, y, agg = spec["type"], spec.get("x"), spec.get("y"), spec["agg"]
    title = spec.get("title") or default_title(spec)
    if df.empty:
        return {"spec": spec, "title": title, "points": [], "note": "No rows match the current filters."}

    if kind in ("bar", "pie", "donut", "line", "area"):
        frame = df
        if types.get(x) == "datetime":
            months = parse_dates(df[x]).dt.to_period("M")
            frame = df.assign(_period=months).dropna(subset=["_period"])
            series = _aggregate(frame.groupby("_period"), y, agg).sort_index()
            points = [{"label": str(k), "value": _num(v)} for k, v in series.items()]
            if not spec.get("title"):
                title = f"{'Rows' if agg == 'count' or not y else AGG_LABELS[agg] + ' ' + y} by month"
            return {"spec": spec, "title": title, "points": points, "x_is_time": True}
        series = _aggregate(frame.groupby(x, dropna=True), y, agg)
        sort = spec.get("sort", "value_desc")
        if kind in ("line", "area") and types.get(x) == "numeric":
            sort = "label"
        series = series.sort_index() if sort == "label" else series.sort_values(ascending=(sort == "value_asc"))
        limit = 8 if kind in ("pie", "donut") else spec["limit"]
        points = [{"label": str(k), "value": _num(v)} for k, v in series.head(limit).items()]
        if kind in ("pie", "donut") and len(series) > limit and agg in ("sum", "count"):
            points.append({"label": "Other", "value": _num(series.iloc[limit:].sum())})
        note = f"Showing top {limit} of {len(series)}." if len(series) > limit and kind not in ("pie", "donut") else None
        return {"spec": spec, "title": title, "points": points, "note": note}

    if kind == "histogram":
        values = pd.to_numeric(df[y], errors="coerce").dropna()
        if values.empty:
            return {"spec": spec, "title": title, "points": []}
        counts, edges = np.histogram(values, bins=min(12, max(1, values.nunique())))
        points = [{"label": f"{_fmt(edges[i])}–{_fmt(edges[i + 1])}", "value": int(counts[i])} for i in range(len(counts))]
        return {"spec": spec, "title": title, "points": points}

    if kind == "scatter":
        pair = pd.DataFrame({"x": pd.to_numeric(df[x], errors="coerce"), "y": pd.to_numeric(df[y], errors="coerce")}).dropna()
        sample = pair.sample(500, random_state=0) if len(pair) > 500 else pair
        corr = _num(pair["x"].corr(pair["y"])) if len(pair) >= 3 and pair["x"].nunique() > 1 and pair["y"].nunique() > 1 else None
        return {"spec": spec, "title": title, "points": [{"x": _num(a), "y": _num(b)} for a, b in sample.values],
                "correlation": corr, "note": f"Showing 500 of {len(pair)} points." if len(pair) > 500 else None}

    # box plot
    groups = [(y, df)] if not x or types.get(x) not in ("categorical", "boolean") else list(df.groupby(x))[:10]
    points = []
    for label, part in groups:
        values = pd.to_numeric(part[y], errors="coerce").dropna()
        if values.empty:
            continue
        q1, med, q3 = values.quantile([0.25, 0.5, 0.75])
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        inside = values[(values >= low) & (values <= high)]
        points.append({"label": str(label), "min": _num(inside.min()), "q1": _num(q1), "median": _num(med),
                       "q3": _num(q3), "max": _num(inside.max()), "outliers": int(((values < low) | (values > high)).sum())})
    return {"spec": spec, "title": title, "points": points}


def _fmt(v: float) -> str:
    """Short Indian-style labels: 3500 -> 3.5K, 250000 -> 2.5L, 12000000 -> 1.2Cr."""
    a = abs(v)
    for size, suffix in ((1e7, "Cr"), (1e5, "L"), (1e3, "K")):
        if a >= size:
            return f"{v / size:.1f}".rstrip("0").rstrip(".") + suffix
    return f"{v:.2f}".rstrip("0").rstrip(".")


def default_title(spec: dict) -> str:
    kind, x, y, agg = spec.get("type"), spec.get("x"), spec.get("y"), spec.get("agg", "sum")
    if kind == "histogram":
        return f"Distribution of {y}"
    if kind == "scatter":
        return f"{y} vs {x}"
    if kind == "box":
        return f"Spread of {y}" + (f" by {x}" if x else "")
    if agg == "count" or not y:
        return f"Rows by {x}"
    return f"{AGG_LABELS[agg]} {y} by {x}"


def recommend_charts(df: pd.DataFrame, types: dict) -> list[dict]:
    """Pick sensible starting charts from the column types (SRS FR-07)."""
    recs = []
    main = main_numeric(types)
    dates = [c for c, t in types.items() if t == "datetime"]
    cats = categorical_columns(df, types)
    nums = [c for c, t in types.items() if t == "numeric"]
    if dates and main:
        recs.append({"type": "line", "x": dates[0], "y": main, "agg": "sum",
                     "why": f"{dates[0]} is a date, so a line shows how {main} changes month by month."})
    if cats and main:
        recs.append({"type": "bar", "x": cats[0], "y": main, "agg": "sum",
                     "why": f"A bar chart compares {main} across each {cats[0]}."})
    low_card = [c for c in cats if df[c].nunique() <= 6]
    if low_card:
        c = low_card[1] if len(low_card) > 1 else low_card[0]
        recs.append({"type": "donut", "x": c, "y": main, "agg": "sum" if main else "count",
                     "why": f"{c} has only a few values, so a donut shows each one's share."})
    if main:
        recs.append({"type": "histogram", "y": main, "why": f"Shows how {main} values are spread out."})
    if len(nums) >= 2:
        recs.append({"type": "scatter", "x": nums[0], "y": nums[1] if nums[1] != nums[0] else nums[-1],
                     "why": "Shows whether two number columns move together."})
    if main and cats:
        recs.append({"type": "box", "x": cats[0], "y": main, "why": f"Compares the typical range of {main} for each {cats[0]}."})
    for r in recs:
        r.setdefault("agg", "sum")
        r["title"] = default_title(r) if r.get("x") not in dates else f"{AGG_LABELS[r['agg']]} {r['y']} by month"
    return recs[:6]
