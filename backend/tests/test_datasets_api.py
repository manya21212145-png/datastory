"""Dataset API: upload, list, preview, profile, cleaning versions, export, delete."""

import io

import httpx
import pandas as pd
import pytest

from app.config import Settings
from app.supabase_gateway import GatewayError, SupabaseGateway
from conftest import ALICE, BOB, SALES_CSV, auth, upload


def test_upload_creates_dataset_version_and_file(env):
    client, db = env
    res = upload(client)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["row_count"] == 38 and body["column_count"] == 5 and body["file_type"] == "csv"
    assert "storage_key" not in body  # storage paths are not exposed
    assert db["dataset_versions"][0]["version_number"] == 1
    assert list(db["files"]) == [f"{ALICE}/{body['id']}/original.csv"]


def test_upload_requires_login(env):
    client, _ = env
    res = client.post("/api/v1/datasets", files={"file": ("a.csv", SALES_CSV, "text/csv")})
    assert res.status_code == 401
    assert res.json()["error"]["message"] == "Not signed in"


@pytest.mark.parametrize("name, content, code", [
    ("notes.txt", b"hello", "unsupported_format"),
    ("empty.csv", b"", "empty_file"),
    ("fake.xlsx", b"not a zip", "corrupted_file"),
    ("big.csv", b"a\n" + b"1\n" * 600_000, "file_too_large"),
], ids=["txt", "empty", "fake-xlsx", "too-big"])
def test_bad_uploads_return_clear_errors(env, name, content, code):
    client, db = env
    res = upload(client, name=name, content=content)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == code
    assert db["datasets"] == [] and db["files"] == {}


def test_failed_storage_leaves_nothing_behind(env):
    client, db = env
    db["fail_upload"] = True
    assert upload(client).status_code == 502
    assert db["datasets"] == []


def test_list_only_shows_own_datasets(env):
    client, _ = env
    upload(client, user=ALICE)
    upload(client, user=BOB, name="bob.csv")
    names = [d["file_name"] for d in client.get("/api/v1/datasets", headers=auth(ALICE)).json()]
    assert names == ["sales.csv"]


def test_preview_pagination_types_and_search(env):
    client, _ = env
    dataset_id = upload(client).json()["id"]
    from app import loader
    loader._CACHE.clear()  # force a re-read from storage
    body = client.get(f"/api/v1/datasets/{dataset_id}/preview?page_size=10", headers=auth()).json()
    assert body["total_rows"] == 38 and body["total_pages"] == 4
    types = {c["name"]: c["type"] for c in body["columns"]}
    assert types == {"Date": "datetime", "Product": "categorical", "City": "categorical",
                     "Quantity": "numeric", "Revenue": "numeric"}
    assert body["row_numbers"][0] == 2
    found = client.get(f"/api/v1/datasets/{dataset_id}/preview?search=mumbai&page_size=100", headers=auth()).json()
    assert found["total_rows"] == 12


def test_preview_page_beyond_end_is_clamped(env):
    client, _ = env
    dataset_id = upload(client).json()["id"]
    body = client.get(f"/api/v1/datasets/{dataset_id}/preview?page=99&page_size=10", headers=auth()).json()
    assert body["page"] == 4 and len(body["rows"]) == 8


def test_other_user_cannot_read_or_delete(env):
    client, db = env
    dataset_id = upload(client, user=ALICE).json()["id"]
    for path in ("preview", "profile", "export.csv"):
        assert client.get(f"/api/v1/datasets/{dataset_id}/{path}", headers=auth(BOB)).status_code == 404
    assert client.delete(f"/api/v1/datasets/{dataset_id}", headers=auth(BOB)).status_code == 404
    assert len(db["datasets"]) == 1


def test_invalid_id_is_not_found(env):
    client, _ = env
    assert client.get("/api/v1/datasets/not-a-uuid", headers=auth()).status_code == 404


def test_profile_and_suggestions(env):
    client, _ = env
    dataset_id = upload(client).json()["id"]
    body = client.get(f"/api/v1/datasets/{dataset_id}/profile", headers=auth()).json()
    assert body["profile"]["duplicate_rows"] == 1
    assert body["profile"]["missing_values"]["City"] == 1
    ids = {s["id"] for s in body["suggestions"]}
    assert {"duplicates", "missing:City"} <= ids


def test_cleaning_preview_then_apply_creates_new_version_and_keeps_original(env):
    client, db = env
    dataset_id = upload(client).json()["id"]
    ops = [{"op": "remove_duplicates"}, {"op": "fill_missing", "column": "City", "strategy": "value", "value": "Unknown"}]
    preview = client.post(f"/api/v1/datasets/{dataset_id}/clean/preview", json={"operations": ops}, headers=auth()).json()
    assert preview["summary"]["rows_removed"] == 1 and preview["summary"]["missing_after"] == 0
    assert len(db["dataset_versions"]) == 1  # preview changes nothing

    res = client.post(f"/api/v1/datasets/{dataset_id}/clean", json={"operations": ops}, headers=auth())
    assert res.status_code == 201, res.text
    assert res.json()["version"]["version_number"] == 2
    assert len(res.json()["version"]["transformation_log"]) == 2
    original_key = f"{ALICE}/{dataset_id}/original.csv"
    assert db["files"][original_key] == SALES_CSV  # original untouched

    cleaned = client.get(f"/api/v1/datasets/{dataset_id}/preview?page_size=100", headers=auth()).json()
    assert cleaned["total_rows"] == 37 and cleaned["version"]["version_number"] == 2
    versions = client.get(f"/api/v1/datasets/{dataset_id}/versions", headers=auth()).json()
    assert [v["version_number"] for v in versions] == [2, 1]


def test_invalid_cleaning_step_is_rejected(env):
    client, _ = env
    dataset_id = upload(client).json()["id"]
    res = client.post(f"/api/v1/datasets/{dataset_id}/clean", json={"operations": [{"op": "fill_missing", "column": "City", "strategy": "mean"}]}, headers=auth())
    assert res.status_code == 422 and "not numeric" in res.json()["error"]["message"]
    res = client.post(f"/api/v1/datasets/{dataset_id}/clean", json={"operations": [{"op": "drop_table"}]}, headers=auth())
    assert res.status_code == 422


def test_export_csv_is_safe(env):
    client, _ = env
    content = b"Name,Amount\n=HYPERLINK(\"http://x\"),5\nPen,-3\n"
    dataset_id = upload(client, content=content).json()["id"]
    res = client.get(f"/api/v1/datasets/{dataset_id}/export.csv", headers=auth())
    assert res.status_code == 200
    text = res.content.decode("utf-8-sig")
    assert "'=HYPERLINK" in text and "-3" in text and "'-3" not in text
    assert "attachment" in res.headers["content-disposition"]


def test_delete_removes_rows_files_and_versions(env):
    client, db = env
    dataset_id = upload(client).json()["id"]
    client.post(f"/api/v1/datasets/{dataset_id}/clean", json={"operations": [{"op": "remove_duplicates"}]}, headers=auth())
    assert len(db["files"]) == 2
    assert client.delete(f"/api/v1/datasets/{dataset_id}", headers=auth()).status_code == 204
    assert db["datasets"] == [] and db["dataset_versions"] == [] and db["files"] == {}


def test_excel_upload(env):
    client, _ = env
    buffer = io.BytesIO()
    pd.DataFrame({"City": ["Delhi", "Mumbai"], "Sales": [10, 20]}).to_excel(buffer, index=False)
    res = client.post("/api/v1/datasets", headers=auth(),
                      files={"file": ("cities.xlsx", buffer.getvalue(), "application/octet-stream")})
    assert res.status_code == 201 and res.json()["row_count"] == 2


# ---------- the real gateway, against a mocked Supabase HTTP server ----------
def test_gateway_sends_user_token_and_publishable_key():
    seen = []

    def handler(request: httpx.Request):
        seen.append(request)
        if request.method == "HEAD":
            return httpx.Response(200, headers={"content-range": "0-2/3"})
        if request.url.path.startswith("/rest/v1/datasets") and request.method == "GET":
            return httpx.Response(200, json=[{"id": "x", "owner_id": ALICE}])
        return httpx.Response(200, json=[{}])

    settings = Settings(supabase_url="https://proj.supabase.co", supabase_publishable_key="sb_publishable_abc")
    gw = SupabaseGateway(settings, "user-token", client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert gw.select("datasets", {"id": "x"}, limit=1)[0]["owner_id"] == ALICE
    gw.upload_file(f"{ALICE}/x/original.csv", b"a,b", "text/csv")
    assert gw.count("usage_events", {"kind": "question", "created_at>=": "2026-12-14"}) == 3

    assert all(r.headers["authorization"] == "Bearer user-token" for r in seen)
    assert all(r.headers["apikey"] == "sb_publishable_abc" for r in seen)
    assert seen[0].url.params["id"] == "eq.x"
    assert seen[1].url.path == f"/storage/v1/object/datasets/{ALICE}/x/original.csv"
    assert seen[2].url.params["created_at"] == "gte.2026-12-14"


def test_gateway_raises_on_supabase_error():
    settings = Settings(supabase_url="https://proj.supabase.co", supabase_publishable_key="k")
    gw = SupabaseGateway(settings, "t", client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403, text="denied"))))
    with pytest.raises(GatewayError) as err:
        gw.select("datasets")
    assert err.value.status == 403
