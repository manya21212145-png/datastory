"""Talks to Supabase (database + storage) AS THE SIGNED-IN USER.

Every request carries the user's own access token, so Supabase's Row Level
Security policies decide what the user may read or write. The backend never
holds a secret key that could bypass those rules.
"""

from typing import Protocol

import httpx

from app.config import Settings

TIMEOUT = httpx.Timeout(30.0, connect=10.0)
BUCKET = "datasets"


class GatewayError(RuntimeError):
    """Supabase rejected a request or could not be reached."""


class DatasetStore(Protocol):
    """What the API needs from storage. Tests use an in-memory version."""

    def insert_dataset(self, row: dict) -> dict: ...
    def insert_version(self, row: dict) -> dict: ...
    def update_dataset(self, dataset_id: str, fields: dict) -> None: ...
    def list_datasets(self) -> list[dict]: ...
    def get_dataset(self, dataset_id: str) -> dict | None: ...
    def delete_dataset(self, dataset_id: str) -> None: ...
    def upload_file(self, path: str, content: bytes, content_type: str) -> None: ...
    def download_file(self, path: str) -> bytes: ...
    def delete_files(self, paths: list[str]) -> None: ...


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

    # ---------- helpers ----------
    def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        headers = {**self.headers, **kwargs.pop("headers", {})}
        try:
            res = self.client.request(method, url, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise GatewayError("Could not reach Supabase.") from exc
        if res.status_code >= 400:
            raise GatewayError(f"Supabase error {res.status_code}")
        return res

    def _rest(self, table: str) -> str:
        return f"{self.base}/rest/v1/{table}"

    # ---------- database ----------
    def insert_dataset(self, row: dict) -> dict:
        res = self._request("POST", self._rest("datasets"), json=row,
                            headers={"Prefer": "return=representation"})
        return res.json()[0]

    def insert_version(self, row: dict) -> dict:
        res = self._request("POST", self._rest("dataset_versions"), json=row,
                            headers={"Prefer": "return=representation"})
        return res.json()[0]

    def update_dataset(self, dataset_id: str, fields: dict) -> None:
        self._request("PATCH", self._rest("datasets"), params={"id": f"eq.{dataset_id}"}, json=fields)

    def list_datasets(self) -> list[dict]:
        res = self._request("GET", self._rest("datasets"),
                            params={"select": "*", "order": "created_at.desc"})
        return res.json()

    def get_dataset(self, dataset_id: str) -> dict | None:
        res = self._request("GET", self._rest("datasets"),
                            params={"select": "*", "id": f"eq.{dataset_id}", "limit": "1"})
        rows = res.json()
        return rows[0] if rows else None

    def delete_dataset(self, dataset_id: str) -> None:
        self._request("DELETE", self._rest("datasets"), params={"id": f"eq.{dataset_id}"})

    # ---------- storage ----------
    def upload_file(self, path: str, content: bytes, content_type: str) -> None:
        self._request("POST", f"{self.base}/storage/v1/object/{BUCKET}/{path}", content=content,
                      headers={"Content-Type": content_type, "x-upsert": "false"})

    def download_file(self, path: str) -> bytes:
        return self._request("GET", f"{self.base}/storage/v1/object/authenticated/{BUCKET}/{path}").content

    def delete_files(self, paths: list[str]) -> None:
        if paths:
            self._request("DELETE", f"{self.base}/storage/v1/object/{BUCKET}", json={"prefixes": paths})
