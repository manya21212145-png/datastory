import pandas as pd
import pytest

from app.services.profiling import infer_column_type, profile_dataframe


def test_profile_returns_dimensions_and_missing_counts():
    df = pd.DataFrame({"name": ["A", "B", None], "sales": [100, 200, 300]})
    result = profile_dataframe(df)
    assert result["row_count"] == 3
    assert result["column_count"] == 2
    assert result["missing_values"]["name"] == 1
    assert result["missing_values"]["sales"] == 0


def test_profile_numeric_summary():
    df = pd.DataFrame({"score": [10, 20, 30]})
    summary = profile_dataframe(df)["numeric_summary"]["score"]
    assert summary["min"] == 10
    assert summary["max"] == 30
    assert summary["mean"] == pytest.approx(20.0)
    assert summary["median"] == pytest.approx(20.0)
    assert summary["std"] == pytest.approx(10.0)


def test_profile_empty_dataframe_is_handled():
    result = profile_dataframe(pd.DataFrame())
    assert result["row_count"] == 0
    assert result["column_count"] == 0
    assert result["duplicate_rows"] == 0


def test_profile_detects_duplicate_rows():
    # duplicate_rows counts the extra copies: two identical rows -> 1
    df = pd.DataFrame({"product": ["Pen", "Pen", "Book"], "qty": [1, 1, 2]})
    assert profile_dataframe(df)["duplicate_rows"] == 1


def test_all_null_column_is_flagged_empty():
    df = pd.DataFrame({"notes": [None, None], "x": [1, 2]})
    result = profile_dataframe(df)
    assert result["column_types"]["notes"] == "empty"
    assert any("completely empty" in w for w in result["warnings"])


def test_mixed_column_is_flagged():
    df = pd.DataFrame({"price": ["100", "abc", "300"]})
    result = profile_dataframe(df)
    assert result["column_types"]["price"] == "mixed"
    assert result["warnings"]


def test_dates_are_detected_day_first():
    series = pd.Series(["03/04/2026", "15/04/2026", "28/05/2026"])
    assert infer_column_type(series, dayfirst=True) == "datetime"


def test_infinities_do_not_break_summary():
    df = pd.DataFrame({"v": [1.0, float("inf"), 3.0]})
    summary = profile_dataframe(df)["numeric_summary"]["v"]
    assert summary["max"] == 3.0
    assert summary["count"] == 2


def test_outliers_counted_with_iqr_rule():
    df = pd.DataFrame({"v": [10, 11, 12, 10, 11, 12, 500]})
    assert profile_dataframe(df)["numeric_summary"]["v"]["outliers"] == 1
