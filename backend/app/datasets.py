"""Datasets: upload, list, preview, profile, cleaning, versions, export and delete
(SRS FR-02 to FR-05, FR-11, FR-12)."""

import json
import uuid

import pandas as pd
from fastapi import APIRouter, Body, Depends, File, Query, UploadFile, status
from fastapi.responses import Response

from app.auth import CurrentUser, get_current_user
from app.config import Settings, get_settings
from app.loader import (
    api_error, cache_drop, cache_put, column_types, frame_to_csv_bytes, get_owned, latest_version,
    load_frame, log_usage, storage_failed,
)
from app.services.cleaning import apply_operations, describe_operation, preview_change, suggest_cleaning
from app.services.exporting import to_safe_csv
from app.services.parsing import UploadError, parse_dataset
from app.services.profiling import profile_dataframe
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
        raise api_error(status.HTTP_503_SERVICE_UNAVAILABLE, "not_configured", str(exc))


def public(row: dict) -> dict:
    """Dataset fields safe to send to the browser (no storage paths)."""
    keys = ["id", "file_name", "file_type", "size_bytes", "row_count", "column_count", "status", "created_at"]
    return {k: row.get(k) for k in keys}


def public_version(v: dict) -> dict:
    return {k: v.get(k) for k in ("id", "dataset_id", "version_number", "parent_version_id", "transformation_log", "created_at")}


def json_rows(df: pd.DataFrame) -> list:
    """NaN -> null, dates -> ISO strings."""
    return json.loads(df.to_json(orient="values", date_format="iso"))


def resolve_version(store: DatasetStore, dataset: dict, version_id: str | None) -> dict:
    if not version_id:
        return latest_version(store, dataset["id"])
    try:
        rows = store.select("dataset_versions", {"id": version_id, "dataset_id": dataset["id"]}, limit=1)
    except GatewayError:
        raise storage_failed()
    if not rows:
        raise api_error(404, "not_found", "Dataset version not found.")
    return rows[0]


# ---------- upload / list ----------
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
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, exc.code, exc.message)

    ext = file_name.rsplit(".", 1)[-1].lower()
    dataset_id = str(uuid.uuid4())
    storage_key = f"{user.id}/{dataset_id}/original.{ext}"
    try:
        store.upload_file(storage_key, content, CONTENT_TYPES[ext])
        row = store.insert("datasets", {
            "id": dataset_id, "owner_id": user.id, "file_name": file_name, "file_type": ext,
            "size_bytes": len(content), "row_count": int(len(df)), "column_count": int(len(df.columns)),
            "storage_key": storage_key, "status": "ready",
        })
        version = store.insert("dataset_versions", {
            "dataset_id": dataset_id, "owner_id": user.id, "version_number": 1,
            "storage_key": storage_key, "transformation_log": [],
        })
        log_usage(store, user, "upload")
    except GatewayError:
        try:
            store.delete_files([storage_key])
            store.delete("datasets", {"id": dataset_id})
        except GatewayError:
            pass
        raise storage_failed("We couldn't save your file. Please try again.")

    if version.get("id"):
        cache_put(version["id"], (df, column_types(df)))
    return public(row)


@router.get("")
def list_datasets(store: DatasetStore = Depends(get_store)) -> list[dict]:
    try:
        return [public(r) for r in store.select("datasets", order="created_at.desc")]
    except GatewayError:
        raise storage_failed("Couldn't load your datasets.")


@router.get("/{dataset_id}")
def get_dataset(dataset_id: str, user: CurrentUser = Depends(get_current_user),
                store: DatasetStore = Depends(get_store)) -> dict:
    return public(get_owned(store, "datasets", dataset_id, user, "Dataset"))


@router.get("/{dataset_id}/versions")
def list_versions(dataset_id: str, user: CurrentUser = Depends(get_current_user),
                  store: DatasetStore = Depends(get_store)) -> list[dict]:
    get_owned(store, "datasets", dataset_id, user, "Dataset")
    try:
        rows = store.select("dataset_versions", {"dataset_id": dataset_id}, order="version_number.desc")
    except GatewayError:
        raise storage_failed()
    return [public_version(v) for v in rows]


# ---------- preview ----------
@router.get("/{dataset_id}/preview")
def preview_dataset(
    dataset_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=5, le=100),
    search: str = Query("", max_length=100),
    version_id: str | None = Query(None),
    user: CurrentUser = Depends(get_current_user),
    store: DatasetStore = Depends(get_store),
) -> dict:
    dataset = get_owned(store, "datasets", dataset_id, user, "Dataset")
    version = resolve_version(store, dataset, version_id)
    df, types = load_frame(store, version, dataset["file_name"])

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
    return {
        "dataset": public(dataset),
        "version": public_version(version),
        "columns": [{"name": str(c), "type": types[str(c)]} for c in df.columns],
        "rows": json_rows(chunk),
        "row_numbers": [int(i) + 2 for i in chunk.index],  # matches the spreadsheet row (header = row 1)
        "page": page, "page_size": page_size, "total_rows": total, "total_pages": total_pages, "search": term,
    }


# ---------- profile ----------
@router.get("/{dataset_id}/profile")
def profile_dataset(dataset_id: str, version_id: str | None = Query(None),
                    user: CurrentUser = Depends(get_current_user), store: DatasetStore = Depends(get_store)) -> dict:
    dataset = get_owned(store, "datasets", dataset_id, user, "Dataset")
    version = resolve_version(store, dataset, version_id)
    df, types = load_frame(store, version, dataset["file_name"])
    return {"version": public_version(version), "profile": profile_dataframe(df),
            "suggestions": suggest_cleaning(df, types)}


# ---------- cleaning ----------
def _clean(df: pd.DataFrame, operations: list) -> pd.DataFrame:
    try:
        return apply_operations(df, operations if isinstance(operations, list) else [])
    except (KeyError, ValueError) as exc:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_operation", str(exc).strip("'\""))


@router.post("/{dataset_id}/clean/preview")
def preview_cleaning(dataset_id: str, body: dict = Body(...), user: CurrentUser = Depends(get_current_user),
                     store: DatasetStore = Depends(get_store)) -> dict:
    dataset = get_owned(store, "datasets", dataset_id, user, "Dataset")
    version = resolve_version(store, dataset, body.get("version_id"))
    df, _ = load_frame(store, version, dataset["file_name"])
    result = _clean(df, body.get("operations"))
    return {"summary": preview_change(df, result), "columns": [str(c) for c in result.columns],
            "sample": json_rows(result.head(10)),
            "steps": [describe_operation(op) for op in body.get("operations") or []]}


@router.post("/{dataset_id}/clean", status_code=status.HTTP_201_CREATED)
def apply_cleaning(dataset_id: str, body: dict = Body(...), user: CurrentUser = Depends(get_current_user),
                   store: DatasetStore = Depends(get_store)) -> dict:
    """Apply approved steps to a COPY and save it as a new version. The original never changes."""
    dataset = get_owned(store, "datasets", dataset_id, user, "Dataset")
    base = resolve_version(store, dataset, body.get("version_id"))
    df, _ = load_frame(store, base, dataset["file_name"])
    operations = body.get("operations") or []
    result = _clean(df, operations)
    latest = latest_version(store, dataset_id)
    number = int(latest["version_number"]) + 1
    key = f"{user.id}/{dataset_id}/v{number}-{uuid.uuid4().hex[:8]}.csv"
    summary = preview_change(df, result)
    log = list(base.get("transformation_log") or []) + [
        {"op": op, "description": describe_operation(op)} for op in operations]
    try:
        store.upload_file(key, frame_to_csv_bytes(result), "text/csv")
        version = store.insert("dataset_versions", {
            "dataset_id": dataset_id, "owner_id": user.id, "version_number": number,
            "parent_version_id": base["id"], "storage_key": key, "transformation_log": log,
        })
    except GatewayError:
        raise storage_failed("Couldn't save the cleaned copy. Please try again.")
    cache_put(version["id"], (result, column_types(result)))

    # Point the analysis (if any) at the new version so charts use cleaned data
    analysis_id = body.get("analysis_id")
    if analysis_id:
        try:
            store.update("analyses", {"id": analysis_id}, {"dataset_version_id": version["id"], "metrics_json": None})
        except GatewayError:
            pass
    return {"version": public_version(version), "summary": summary}


# ---------- export ----------
@router.get("/{dataset_id}/export.csv")
def export_csv(dataset_id: str, version_id: str | None = Query(None),
               user: CurrentUser = Depends(get_current_user), store: DatasetStore = Depends(get_store)) -> Response:
    dataset = get_owned(store, "datasets", dataset_id, user, "Dataset")
    version = resolve_version(store, dataset, version_id)
    df, _ = load_frame(store, version, dataset["file_name"])
    stem = dataset["file_name"].rsplit(".", 1)[0]
    name = f"{stem}_cleaned_v{version['version_number']}.csv" if version["version_number"] > 1 else f"{stem}.csv"
    safe = "".join(ch if ch.isalnum() or ch in "._- " else "_" for ch in name)
    log_usage(store, user, "report")
    return Response(to_safe_csv(df).encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{safe}"'})


# ---------- delete ----------
@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: str, user: CurrentUser = Depends(get_current_user),
                   store: DatasetStore = Depends(get_store)) -> None:
    dataset = get_owned(store, "datasets", dataset_id, user, "Dataset")
    try:
        versions = store.select("dataset_versions", {"dataset_id": dataset_id})
        analyses_ids = {a["id"] for a in store.select("analyses") if a.get("dataset_version_id") in {v["id"] for v in versions}}
        reports = [r for r in store.select("reports") if r.get("analysis_id") in analyses_ids]
        keys = {dataset["storage_key"]} | {v["storage_key"] for v in versions} | {r["storage_key"] for r in reports if r.get("storage_key")}
        store.delete_files(sorted(keys))
        store.delete("datasets", {"id": dataset_id})  # versions, analyses, chats, reports cascade
    except GatewayError:
        raise storage_failed("Couldn't delete this dataset.")
    for v in versions:
        cache_drop(v["id"])
