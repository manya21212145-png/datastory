"""Dataset upload, list, preview and delete (SRS FR-02, FR-03, FR-12).

Flow for an upload:
1. Validate and parse the file in memory (type, signature, size, rows, columns).
2. Store the ORIGINAL bytes privately at <user_id>/<dataset_id>/original.<ext>.
3. Create the `datasets` row and version 1 in `dataset_versions`.
The original file is never changed afterwards (SRS Rule 6).
"""

import json
import threading
import uuid
from collections import OrderedDict

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from app.auth import CurrentUser, get_current_user
from app.config import Settings, get_settings
from app.services.parsing import UploadError, parse_dataset
from app.services.profiling import infer_column_type
from app.supabase_gateway import DatasetStore, GatewayError, SupabaseGateway

router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])

CONTENT_TYPES = {
    "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "xls": "application/vnd.ms-excel",
}


def get_store(
    user: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> DatasetStore:
    try:
        return SupabaseGateway(settings, user.token)
    except GatewayError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))


def _error(code: int, error_code: str, message: str) -> HTTPException:
    return HTTPException(code, {"code": error_code, "message": message})


# ---------- small in-memory cache of parsed files (per server process) ----------
_CACHE: "OrderedDict[tuple[str, str], tuple[pd.DataFrame, dict]]" = OrderedDict()
_CACHE_LOCK = threading.Lock()
_CACHE_SIZE = 4


def _cache_get(key):
    with _CACHE_LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]
    return None


def _cache_put(key, value):
    with _CACHE_LOCK:
        _CACHE[key] = value
        _CACHE.move_to_end(key)
        while len(_CACHE) > _CACHE_SIZE:
            _CACHE.popitem(last=False)


def _cache_drop(key):
    with _CACHE_LOCK:
        _CACHE.pop(key, None)


def _column_types(df: pd.DataFrame) -> dict:
    return {str(c): infer_column_type(df[c]) for c in df.columns}


def _public(row: dict) -> dict:
    """Dataset fields safe to send to the browser (no storage paths)."""
    keys = ["id", "file_name", "file_type", "size_bytes", "row_count", "column_count", "status", "created_at"]
    return {k: row.get(k) for k in keys}


# ---------- routes ----------
@router.post("", status_code=status.HTTP_201_CREATED)
def upload_dataset(
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
    store: DatasetStore = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> dict:
    max_bytes = settings.max_upload_mb * 1024 * 1024
    content = file.file.read(max_bytes + 1)
    file_name = (file.filename or "dataset").strip()[:200]
    try:
        df = parse_dataset(file_name, content, max_bytes, settings.max_rows, settings.max_columns)
    except UploadError as exc:
        raise _error(status.HTTP_422_UNPROCESSABLE_ENTITY, exc.code, exc.message)

    ext = file_name.rsplit(".", 1)[-1].lower()
    dataset_id = str(uuid.uuid4())
    storage_key = f"{user.id}/{dataset_id}/original.{ext}"

    try:
        store.upload_file(storage_key, content, CONTENT_TYPES[ext])
        row = store.insert_dataset({
            "id": dataset_id,
            "owner_id": user.id,
            "file_name": file_name,
            "file_type": ext,
            "size_bytes": len(content),
            "row_count": int(len(df)),
            "column_count": int(len(df.columns)),
            "storage_key": storage_key,
            "status": "ready",
        })
        store.insert_version({
            "dataset_id": dataset_id,
            "owner_id": user.id,
            "version_number": 1,
            "storage_key": storage_key,
            "transformation_log": [],
        })
    except GatewayError:
        # Don't leave half-saved uploads behind
        try:
            store.delete_files([storage_key])
            store.delete_dataset(dataset_id)
        except GatewayError:
            pass
        raise _error(status.HTTP_502_BAD_GATEWAY, "storage_failed", "We couldn't save your file. Please try again.")

    _cache_put((user.id, dataset_id), (df, _column_types(df)))
    return _public(row)


@router.get("")
def list_datasets(store: DatasetStore = Depends(get_store)) -> list[dict]:
    try:
        return [_public(r) for r in store.list_datasets()]
    except GatewayError:
        raise _error(status.HTTP_502_BAD_GATEWAY, "storage_failed", "Couldn't load your datasets.")


def _load(dataset_id: str, user: CurrentUser, store: DatasetStore) -> tuple[dict, pd.DataFrame, dict]:
    try:
        uuid.UUID(dataset_id)
    except ValueError:
        raise _error(status.HTTP_404_NOT_FOUND, "not_found", "Dataset not found.")
    try:
        row = store.get_dataset(dataset_id)
    except GatewayError:
        raise _error(status.HTTP_502_BAD_GATEWAY, "storage_failed", "Couldn't load this dataset.")
    # RLS returns nothing for other users' datasets, so this is also the ownership check
    if row is None or row.get("owner_id") != user.id:
        raise _error(status.HTTP_404_NOT_FOUND, "not_found", "Dataset not found.")

    cached = _cache_get((user.id, dataset_id))
    if cached:
        return row, *cached
    settings = get_settings()
    try:
        content = store.download_file(row["storage_key"])
        df = parse_dataset(row["file_name"], content, len(content) + 1, settings.max_rows, settings.max_columns)
    except (GatewayError, UploadError):
        raise _error(status.HTTP_502_BAD_GATEWAY, "storage_failed", "Couldn't read this dataset.")
    types = _column_types(df)
    _cache_put((user.id, dataset_id), (df, types))
    return row, df, types


@router.get("/{dataset_id}")
def get_dataset(
    dataset_id: str,
    user: CurrentUser = Depends(get_current_user),
    store: DatasetStore = Depends(get_store),
) -> dict:
    row, _, _ = _load(dataset_id, user, store)
    return _public(row)


@router.get("/{dataset_id}/preview")
def preview_dataset(
    dataset_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=5, le=100),
    search: str = Query("", max_length=100),
    user: CurrentUser = Depends(get_current_user),
    store: DatasetStore = Depends(get_store),
) -> dict:
    row, df, types = _load(dataset_id, user, store)

    view = df
    term = search.strip()
    if term:
        mask = df.astype(str).apply(lambda col: col.str.contains(term, case=False, regex=False)).any(axis=1)
        view = df[mask]

    total = int(len(view))
    total_pages = max(1, -(-total // page_size))
    page = min(page, total_pages)
    start = (page - 1) * page_size
    chunk = view.iloc[start:start + page_size]
    # to_json turns NaN into null and dates into ISO strings
    rows = json.loads(chunk.to_json(orient="values", date_format="iso"))

    return {
        "dataset": _public(row),
        "columns": [{"name": str(c), "type": types[str(c)]} for c in df.columns],
        "rows": rows,
        "row_numbers": [int(i) + 2 for i in chunk.index],  # matches the spreadsheet row (header = row 1)
        "page": page,
        "page_size": page_size,
        "total_rows": total,
        "total_pages": total_pages,
        "search": term,
    }


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: str,
    user: CurrentUser = Depends(get_current_user),
    store: DatasetStore = Depends(get_store),
) -> None:
    try:
        uuid.UUID(dataset_id)
        row = store.get_dataset(dataset_id)
    except ValueError:
        raise _error(status.HTTP_404_NOT_FOUND, "not_found", "Dataset not found.")
    except GatewayError:
        raise _error(status.HTTP_502_BAD_GATEWAY, "storage_failed", "Couldn't delete this dataset.")
    if row is None or row.get("owner_id") != user.id:
        raise _error(status.HTTP_404_NOT_FOUND, "not_found", "Dataset not found.")
    try:
        store.delete_files([row["storage_key"]])
        store.delete_dataset(dataset_id)  # versions, analyses, reports cascade
    except GatewayError:
        raise _error(status.HTTP_502_BAD_GATEWAY, "storage_failed", "Couldn't delete this dataset.")
    _cache_drop((user.id, dataset_id))
