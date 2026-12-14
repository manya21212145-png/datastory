import pandas as pd
import pytest

from app.services.cleaning import (
    drop_rows_with_missing,
    fill_missing_numeric,
    fill_missing_text,
    preview_change,
    remove_duplicate_rows,
    trim_whitespace,
)


def test_remove_duplicate_rows():
    source = pd.DataFrame({"item": ["Pen", "Pen", "Book"], "qty": [1, 1, 2]})
    cleaned = remove_duplicate_rows(source)
    assert len(cleaned) == 2
    assert len(source) == 3  # source remains unchanged


def test_fill_missing_numeric_with_mean():
    source = pd.DataFrame({"score": [10.0, None, 30.0]})
    cleaned = fill_missing_numeric(source, column="score", strategy="mean")
    assert cleaned["score"].isna().sum() == 0
    assert cleaned.loc[1, "score"] == 20.0
    assert source["score"].isna().sum() == 1


def test_fill_missing_rejects_non_numeric_column():
    source = pd.DataFrame({"name": ["A", None, "B"]})
    with pytest.raises(ValueError):
        fill_missing_numeric(source, column="name", strategy="mean")


def test_fill_missing_rejects_unknown_strategy():
    source = pd.DataFrame({"score": [1.0, None]})
    with pytest.raises(ValueError):
        fill_missing_numeric(source, column="score", strategy="mode")


def test_fill_missing_text_and_drop_rows_do_not_mutate_source():
    source = pd.DataFrame({"region": ["North", None, "South"], "v": [1, 2, 3]})
    filled = fill_missing_text(source, "region")
    dropped = drop_rows_with_missing(source, "region")
    assert filled.loc[1, "region"] == "Unknown"
    assert len(dropped) == 2
    assert source["region"].isna().sum() == 1


def test_trim_whitespace():
    source = pd.DataFrame({"city": ["  Delhi ", "Mumbai", None]})
    cleaned = trim_whitespace(source, "city")
    assert cleaned.loc[0, "city"] == "Delhi"
    assert source.loc[0, "city"] == "  Delhi "


def test_preview_change_counts():
    before = pd.DataFrame({"a": [1, 1, None]})
    after = remove_duplicate_rows(before)
    preview = preview_change(before, after)
    assert preview["rows_removed"] == 1
    assert preview["missing_before"] == 1
