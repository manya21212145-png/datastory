"""File validation and parsing (SRS FR-02).

Checks the extension AND the file's first bytes (its signature), because the
browser-provided content type cannot be trusted. Formulas and macros are never
executed: openpyxl reads stored cell values only.
"""

import io
from pathlib import Path

import pandas as pd

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}

XLSX_SIGNATURE = b"PK\x03\x04"  # .xlsx is a ZIP archive
XLS_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # legacy OLE2 compound file


class UploadError(ValueError):
    """A user-facing problem with an uploaded file. `code` is stable for the frontend."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def validate_upload(filename: str, content: bytes, max_bytes: int) -> str:
    """Return the normalised extension, or raise UploadError."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadError("unsupported_format", "Please upload a CSV, XLSX or XLS file.")
    if len(content) == 0:
        raise UploadError("empty_file", "The file is empty.")
    if len(content) > max_bytes:
        raise UploadError(
            "file_too_large", f"The file is larger than {max_bytes // (1024 * 1024)} MB."
        )
    if ext == ".xlsx" and not content.startswith(XLSX_SIGNATURE):
        raise UploadError("corrupted_file", "This doesn't look like a valid .xlsx file.")
    if ext == ".xls" and not content.startswith(XLS_SIGNATURE):
        raise UploadError("corrupted_file", "This doesn't look like a valid .xls file.")
    if ext == ".csv" and b"\x00" in content[:4096]:
        raise UploadError("corrupted_file", "This doesn't look like a text CSV file.")
    return ext


def parse_dataset(filename: str, content: bytes, max_bytes: int, max_rows: int, max_columns: int) -> pd.DataFrame:
    """Validate and read an upload into a DataFrame, enforcing row/column limits."""
    ext = validate_upload(filename, content, max_bytes)
    try:
        if ext == ".csv":
            try:
                text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = content.decode("latin-1")
            df = pd.read_csv(io.StringIO(text), sep=None, engine="python", nrows=max_rows + 1)
        elif ext == ".xlsx":
            df = pd.read_excel(io.BytesIO(content), engine="openpyxl", nrows=max_rows + 1)
        else:
            df = pd.read_excel(io.BytesIO(content), engine="xlrd", nrows=max_rows + 1)
    except UploadError:
        raise
    except Exception:
        raise UploadError("corrupted_file", "We couldn't read this file. It may be damaged.")

    if df.empty and len(df.columns) == 0:
        raise UploadError("empty_file", "The file has no data.")
    if len(df) > max_rows:
        raise UploadError("too_many_rows", f"The file has more than {max_rows:,} rows.")
    if len(df.columns) > max_columns:
        raise UploadError("too_many_columns", f"The file has more than {max_columns} columns.")
    df.columns = [str(c).strip() for c in df.columns]
    return df
