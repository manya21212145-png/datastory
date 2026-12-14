import io

import pandas as pd
import pytest

from app.services.exporting import to_safe_csv
from app.services.parsing import UploadError, parse_dataset

MB = 1024 * 1024


def parse(name, content, max_rows=1000, max_columns=50):
    return parse_dataset(name, content, max_bytes=MB, max_rows=max_rows, max_columns=max_columns)


def test_parse_csv():
    df = parse("sales.csv", b"Product,Revenue\nPen,10\nBook,20\n")
    assert list(df.columns) == ["Product", "Revenue"]
    assert len(df) == 2


def test_parse_xlsx():
    buffer = io.BytesIO()
    pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}).to_excel(buffer, index=False)
    df = parse("data.xlsx", buffer.getvalue())
    assert df.shape == (2, 2)


@pytest.mark.parametrize(
    "name, content, code",
    [
        ("notes.txt", b"hello", "unsupported_format"),
        ("empty.csv", b"", "empty_file"),
        ("fake.xlsx", b"this is not a zip", "corrupted_file"),
        ("fake.xls", b"PK\x03\x04 not ole", "corrupted_file"),
    ],
)
def test_bad_uploads_are_rejected(name, content, code):
    with pytest.raises(UploadError) as err:
        parse(name, content)
    assert err.value.code == code


def test_too_large_is_rejected():
    with pytest.raises(UploadError) as err:
        parse_dataset("big.csv", b"a\n" + b"1\n" * MB, max_bytes=MB, max_rows=10, max_columns=5)
    assert err.value.code == "file_too_large"


def test_row_limit_is_enforced():
    content = b"a\n" + b"1\n" * 20
    with pytest.raises(UploadError) as err:
        parse("rows.csv", content, max_rows=10)
    assert err.value.code == "too_many_rows"


def test_export_neutralises_formulas():
    df = pd.DataFrame({"name": ["=HYPERLINK(\"x\")", "Pen"], "qty": [-5, 3]})
    csv = to_safe_csv(df)
    assert "'=HYPERLINK" in csv
    assert "-5" in csv and "'-5" not in csv  # real numbers are left alone
