"""Dataset API tests with an in-memory stand-in for Supabase."""

import io
import time

import httpx
import jwt
import pandas as pd
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app import datasets as datasets_module
from app.auth import CurrentUser, get_current_user
from app.config import Settings, get_settings
from app.datasets import get_store
from app.main import app
from app.supabase_gateway import GatewayError, SupabaseGateway

SECRET = "test-secret-that-is-long-enough-for-hs256"
ALICE, BOB = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"


class FakeStore:
    """Mimics Supabase with RLS: each user only sees their own rows."""

    def __init__(self, db, user_id):
        self.db, self.user_id = db, user_id

    def insert_dataset(self, row):
        self.db["datasets"][row["id"]] = {**row, "created_at": "2026-12-14T10:00:00Z"}
        return self.db["datasets"][row["id"]]

    def insert_version(self, row):
        self.db["versions"].append(row)
        return row

    def update_dataset(self, dataset_id, fields):
        self.db["datasets"][dataset_id].update(fields)

    def list_datasets(self):
        return [r for r in self.db["datasets"].values() if r["owner_id"] == self.user_id]

    def get_dataset(self, dataset_id):
        row = self.db["datasets"].get(dataset_id)
        return row if row and row["owner_id"] == self.user_id else None

    def delete_dataset(self, dataset_id):
        if self.get_dataset(dataset_id):
            del self.db["datasets"][dataset_id]

    def upload_file(self, path, content, content_type):
        if self.db.get("fail_upload"):
            raise GatewayError("boom")
        assert path.startswith(self.user_id + "/")
        self.db["files"][path] = content

    def download_file(self, path):
        return self.db["files"][path]

    def delete_files(self, paths):
        for p in paths:
            self.db["files"].pop(p, None)


@pytest.fixture
def env():
    db = {"datasets": {}, "versions": [], "files": {}}
    def override_store(user: CurrentUser = Depends(get_current_user)):
        return FakeStore(db, user.id)

    app.dependency_overrides[get_settings] = lambda: Settings(supabase_jwt_secret=SECRET, max_upload_mb=1)
    app.dependency_overrides[get_store] = override_store
    datasets_module._CACHE.clear()
    yield TestClient(app), db, None
    app.dependency_overrides.pop(get_store, None)


def auth(user_id):
    token = jwt.encode({"sub": user_id, "aud": "authenticated", "exp": int(time.time()) + 600}, SECRET, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


CSV = b"Date,Product,Region,Revenue\n01/01/2026,Pen,North,100\n02/01/2026,Book,South,250\n03/01/2026,Pen,,90\n"


def upload(client, user=ALICE, name="sales.csv", content=CSV):
    return client.post("/api/v1/datasets", headers=auth(user), files={"file": (name, content, "text/csv")})


def test_upload_creates_dataset_version_and_file(env):
    client, db, _ = env
    res = upload(client)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["row_count"] == 3 and body["column_count"] == 4 and body["file_type"] == "csv"
    assert "storage_key" not in body  # storage paths are not exposed
    assert len(db["versions"]) == 1 and db["versions"][0]["version_number"] == 1
    assert list(db["files"]) == [f"{ALICE}/{body['id']}/original.csv"]


def test_upload_requires_login(env):
    client, _, _ = env
    res = client.post("/api/v1/datasets", files={"file": ("a.csv", CSV, "text/csv")})
    assert res.status_code == 401
    assert res.json()["error"]["message"] == "Not signed in"


@pytest.mark.parametrize("name, content, code", [
    ("notes.txt", b"hello", "unsupported_format"),
    ("empty.csv", b"", "empty_file"),
    ("fake.xlsx", b"not a zip", "corrupted_file"),
    ("big.csv", b"a\n" + b"1\n" * 600_000, "file_too_large"),
], ids=["txt", "empty", "fake-xlsx", "too-big"])
def test_bad_uploads_return_clear_errors(env, name, content, code):
    client, db, _ = env
    res = upload(client, name=name, content=content)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == code
    assert db["datasets"] == {} and db["files"] == {}


def test_failed_storage_leaves_nothing_behind(env):
    client, db, _ = env
    db["fail_upload"] = True
    res = upload(client)
    assert res.status_code == 502
    assert db["datasets"] == {}


def test_list_only_shows_own_datasets(env):
    client, _, _ = env
    upload(client, user=ALICE)
    upload(client, user=BOB, name="bob.csv")
    names = [d["file_name"] for d in client.get("/api/v1/datasets", headers=auth(ALICE)).json()]
    assert names == ["sales.csv"]


def test_preview_pagination_types_and_search(env):
    client, _, _ = env
    dataset_id = upload(client).json()["id"]
    datasets_module._CACHE.clear()  # force a re-read from storage

    res = client.get(f"/api/v1/datasets/{dataset_id}/preview?page_size=5", headers=auth(ALICE))
    assert res.status_code == 200
    body = res.json()
    assert body["total_rows"] == 3 and body["total_pages"] == 1
    types = {c["name"]: c["type"] for c in body["columns"]}
    assert types == {"Date": "datetime", "Product": "categorical", "Region": "categorical", "Revenue": "numeric"}
    assert body["rows"][2] == ["03/01/2026", "Pen", None, 90]  # missing value -> null
    assert body["row_numbers"] == [2, 3, 4]

    found = client.get(f"/api/v1/datasets/{dataset_id}/preview?search=book", headers=auth(ALICE)).json()
    assert found["total_rows"] == 1 and found["rows"][0][1] == "Book"


def test_preview_page_beyond_end_is_clamped(env):
    client, _, _ = env
    rows = "\n".join(f"{i},{i * 2}" for i in range(30))
    dataset_id = upload(client, content=("a,b\n" + rows).encode()).json()["id"]
    body = client.get(f"/api/v1/datasets/{dataset_id}/preview?page=99&page_size=10", headers=auth(ALICE)).json()
    assert body["page"] == 3 and len(body["rows"]) == 10


def test_other_user_cannot_preview_or_delete(env):
    client, db, _ = env
    dataset_id = upload(client, user=ALICE).json()["id"]
    assert client.get(f"/api/v1/datasets/{dataset_id}/preview", headers=auth(BOB)).status_code == 404
    assert client.delete(f"/api/v1/datasets/{dataset_id}", headers=auth(BOB)).status_code == 404
    assert dataset_id in db["datasets"]


def test_invalid_id_is_not_found(env):
    client, _, _ = env
    assert client.get("/api/v1/datasets/not-a-uuid", headers=auth(ALICE)).status_code == 404


def test_delete_removes_row_and_file(env):
    client, db, _ = env
    dataset_id = upload(client).json()["id"]
    assert client.delete(f"/api/v1/datasets/{dataset_id}", headers=auth(ALICE)).status_code == 204
    assert db["datasets"] == {} and db["files"] == {}


def test_excel_upload(env):
    client, _, _ = env
    buffer = io.BytesIO()
    pd.DataFrame({"City": ["Delhi", "Mumbai"], "Sales": [10, 20]}).to_excel(buffer, index=False)
    res = client.post("/api/v1/datasets", headers=auth(ALICE),
                      files={"file": ("cities.xlsx", buffer.getvalue(), "application/octet-stream")})
    assert res.status_code == 201 and res.json()["row_count"] == 2


# ---------- the real gateway, against a mocked Supabase HTTP server ----------
def test_gateway_sends_user_token_and_publishable_key():
    seen = []

    def handler(request: httpx.Request):
        seen.append(request)
        if request.url.path.startswith("/rest/v1/datasets") and request.method == "GET":
            return httpx.Response(200, json=[{"id": "x", "owner_id": ALICE}])
        return httpx.Response(200, json=[{}])

    settings = Settings(supabase_url="https://proj.supabase.co", supabase_publishable_key="sb_publishable_abc")
    gw = SupabaseGateway(settings, "user-token", client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert gw.get_dataset("x")["owner_id"] == ALICE
    gw.upload_file(f"{ALICE}/x/original.csv", b"a,b", "text/csv")

    assert all(r.headers["authorization"] == "Bearer user-token" for r in seen)
    assert all(r.headers["apikey"] == "sb_publishable_abc" for r in seen)
    assert seen[1].url.path == f"/storage/v1/object/datasets/{ALICE}/x/original.csv"


def test_gateway_raises_on_supabase_error():
    settings = Settings(supabase_url="https://proj.supabase.co", supabase_publishable_key="k")
    gw = SupabaseGateway(settings, "t", client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403))))
    with pytest.raises(GatewayError):
        gw.list_datasets()
