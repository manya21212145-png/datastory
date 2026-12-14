"""Loading datasets, versions and analyses for the signed-in user, with a small cache."""

import io
import threading
import uuid
from collections import OrderedDict

import pandas as pd
from fastapi import HTTPException, status

from app.auth import CurrentUser
from app.config import get_settings
from app.services.parsing import UploadError, parse_dataset
from app.services.profiling import infer_column_type
from app.supabase_gateway import DatasetStore, GatewayError


def api_error(code: int, error_code: str, message: str) -> HTTPException:
    return HTTPException(code, {"code": error_code, "message": message})


def not_found(what: str = "Dataset") -> HTTPException:
    return api_error(status.HTTP_404_NOT_FOUND, "not_found", f"{what} not found.")


def storage_failed(message: str = "Something went wrong while talking to storage. Please try again.") -> HTTPException:
    return api_error(status.HTTP_502_BAD_GATEWAY, "storage_failed", message)


def check_uuid(value: str, what: str = "Dataset") -> None:
    try:
        uuid.UUID(value)
    except ValueError:
        raise not_found(what)


# ---------- cache of parsed versions (per server process) ----------
_CACHE: "OrderedDict[str, tuple[pd.DataFrame, dict]]" = OrderedDict()
_LOCK = threading.Lock()
_SIZE = 6


def cache_get(key: str):
    with _LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]
    return None


def cache_put(key: str, value) -> None:
    with _LOCK:
        _CACHE[key] = value
        _CACHE.move_to_end(key)
        while len(_CACHE) > _SIZE:
            _CACHE.popitem(last=False)


def cache_drop(key: str) -> None:
    with _LOCK:
        _CACHE.pop(key, None)


def column_types(df: pd.DataFrame) -> dict:
    return {str(c): infer_column_type(df[c]) for c in df.columns}


# ---------- lookups (RLS already limits rows to the owner; we double-check) ----------
def get_owned(store: DatasetStore, table: str, row_id: str, user: CurrentUser, what: str) -> dict:
    check_uuid(row_id, what)
    try:
        rows = store.select(table, {"id": row_id}, limit=1)
    except GatewayError:
        raise storage_failed()
    if not rows or rows[0].get("owner_id") != user.id:
        raise not_found(what)
    return rows[0]


def latest_version(store: DatasetStore, dataset_id: str) -> dict:
    try:
        versions = store.select("dataset_versions", {"dataset_id": dataset_id}, order="version_number.desc", limit=1)
    except GatewayError:
        raise storage_failed()
    if not versions:
        raise not_found("Dataset version")
    return versions[0]


def load_frame(store: DatasetStore, version: dict, file_name: str) -> tuple[pd.DataFrame, dict]:
    """Parse the file behind a dataset version (cached by version id)."""
    cached = cache_get(version["id"])
    if cached:
        return cached
    settings = get_settings()
    try:
        content = store.download_file(version["storage_key"])
    except GatewayError:
        raise storage_failed("Couldn't read this dataset from storage.")
    # Cleaned versions are stored as CSV; version 1 is the original upload
    name = file_name if version["storage_key"].endswith("original." + file_name.rsplit(".", 1)[-1].lower()) else "v.csv"
    try:
        df = parse_dataset(name, content, len(content) + 1, settings.max_rows, settings.max_columns)
    except UploadError:
        raise storage_failed("Couldn't read this dataset.")
    value = (df, column_types(df))
    cache_put(version["id"], value)
    return value


def frame_to_csv_bytes(df: pd.DataFrame) -> bytes:
    buffer = io.StringIO()
    df.to_csv(buffer, index=False)
    return buffer.getvalue().encode("utf-8")


def log_usage(store: DatasetStore, user: CurrentUser, kind: str) -> None:
    try:
        store.insert("usage_events", {"owner_id": user.id, "kind": kind})
    except GatewayError:
        pass  # usage counting must never break the main action
