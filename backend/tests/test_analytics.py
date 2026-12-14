import pandas as pd
import pytest

from app.services.analytics import (
    OPERATIONS,
    bottom_category,
    correlation,
    group_totals,
    monthly_totals,
    top_category,
    total,
)


def test_total_sums_numeric_values():
    df = pd.DataFrame({"revenue": [100, 250, 150]})
    assert total(df, "revenue") == 500


def test_top_category_returns_highest_aggregate():
    df = pd.DataFrame({"product": ["Laptop", "Phone", "Laptop"], "revenue": [500, 300, 700]})
    result = top_category(df, category="product", value="revenue")
    assert result["category"] == "Laptop"
    assert result["value"] == 1200


def test_bottom_category_and_group_order():
    df = pd.DataFrame({"city": ["Delhi", "Mumbai", "Pune"], "sales": [50, 90, 10]})
    assert bottom_category(df, "city", "sales")["category"] == "Pune"
    assert [r["category"] for r in group_totals(df, "city", "sales")] == ["Mumbai", "Delhi", "Pune"]


def test_total_rejects_unknown_column():
    df = pd.DataFrame({"revenue": [100]})
    with pytest.raises((KeyError, ValueError)):
        total(df, "missing_column")


def test_total_rejects_text_column():
    df = pd.DataFrame({"name": ["a", "b"]})
    with pytest.raises(ValueError):
        total(df, "name")


def test_correlation_for_perfect_positive_relationship():
    df = pd.DataFrame({"x": [1, 2, 3], "y": [2, 4, 6]})
    assert correlation(df, "x", "y") == pytest.approx(1.0)


def test_correlation_insufficient_data_returns_none():
    df = pd.DataFrame({"x": [1, 2], "y": [2, 4]})
    assert correlation(df, "x", "y") is None


def test_monthly_totals_day_first():
    df = pd.DataFrame(
        {"date": ["05/01/2026", "20/01/2026", "03/02/2026"], "revenue": [100, 50, 70]}
    )
    assert monthly_totals(df, "date", "revenue") == [
        {"month": "2026-01", "value": 150.0},
        {"month": "2026-02", "value": 70.0},
    ]


def test_operations_allowlist_is_fixed():
    assert set(OPERATIONS) == {
        "total", "average", "group_totals", "top_category",
        "bottom_category", "correlation", "monthly_totals",
    }
