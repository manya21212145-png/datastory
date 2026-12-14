"""Talks to Supabase (database + storage) AS THE SIGNED-IN USER.

Every request carries the user's own access token, so Supabase's Row Level
Security policies decide what the user may read or write. The backend never
holds a secret key that could bypass those rules.
"""

from typing import Any, Protocol

import httpx

from app.config import Settings

TIMEOUT = httpx.Timeout(30.0, connect=10.0)
BUCKET = "datasets"


class GatewayError(RuntimeError):
    """Supabase rejected a request or could not be reached."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class DatasetStore(Protocol):
    """What the API needs from storage. Tests use an in-memory version."""

    def select(self, table: str, filters: dict | None = None, order: str | None = None,
               limit: int | None = None) -> list[dict]: ...
    def insert(self, table: str, row: dict) -> dict: ...
    def update(self, table: str, filters: dict, fields: dict) -> None: ...
    def delete(self, table: str, filters: dict) -> None: ...
    def count(self, table: str, filters: dict | None = None) -> int: ...
    def upload_file(self, path: str, content: bytes, content_type: str) -> None: ...
    def download_file(self, path: str) -> bytes: ...
    def delete_files(self, paths: list[str]) -> None: ...


def _params(filters: dict | None) -> dict[str, str]:
    """{"id": "x", "created_at>=": "2026-01-01"} -> PostgREST query params."""
    params = {}
    for key, value in (filters or {}).items():
        if key.endswith(">="):
            params[key[:-2]] = f"gte.{value}"
        else:
            params[key] = f"eq.{value}"
    return params


class SupabaseGateway:
    def __init__(self, settings: Settings, access_token: str, client: httpx.Client | None = None):
        if not settings.supabase_url or not settings.supabase_publishable_key:
            raise GatewayError("Supabase is not configured on the server.")
        self.base = settings.supabase_url.rstrip("/")
        self.headers = {
            "apikey": settings.supabase_publishable_key,
            "Authorization": f"Bearer {access_token}",
        }
        self.client = client or httpx.Client(timeout=TIMEOUT)

    def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        headers = {**self.headers, **kwargs.pop("headers", {})}
        try:
            res = self.client.request(method, url, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise GatewayError("Could not reach Supabase.") from exc
        if res.status_code >= 400:
            # Supabase error bodies describe the problem (e.g. an RLS violation), never secrets
            raise GatewayError(f"Supabase error {res.status_code}: {res.text[:300]}", res.status_code)
        return res

    def _rest(self, table: str) -> str:
        return f"{self.base}/rest/v1/{table}"

    # ---------- database ----------
    def select(self, table, filters=None, order=None, limit=None) -> list[dict]:
        params: dict[str, Any] = {"select": "*", **_params(filters)}
        if order:
            params["order"] = order
        if limit:
            params["limit"] = str(limit)
        return self._request("GET", self._rest(table), params=params).json()

    def insert(self, table, row) -> dict:
        res = self._request("POST", self._rest(table), json=row, headers={"Prefer": "return=representation"})
        return res.json()[0]

    def update(self, table, filters, fields) -> None:
        self._request("PATCH", self._rest(table), params=_params(filters), json=fields)

    def delete(self, table, filters) -> None:
        self._request("DELETE", self._rest(table), params=_params(filters))

    def count(self, table, filters=None) -> int:
        res = self._request("HEAD", self._rest(table), params={"select": "*", **_params(filters)},
                            headers={"Prefer": "count=exact"})
        total = res.headers.get("content-range", "*/0").split("/")[-1]
        return int(total) if total.isdigit() else 0

    # ---------- storage ----------
    def upload_file(self, path, content, content_type) -> None:
        self._request("POST", f"{self.base}/storage/v1/object/{BUCKET}/{path}", content=content,
                      headers={"Content-Type": content_type, "x-upsert": "false"})

    def download_file(self, path) -> bytes:
        return self._request("GET", f"{self.base}/storage/v1/object/authenticated/{BUCKET}/{path}").content

    def delete_files(self, paths) -> None:
        if paths:
            self._request("DELETE", f"{self.base}/storage/v1/object/{BUCKET}", json={"prefixes": paths})
