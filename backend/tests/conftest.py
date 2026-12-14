"""Shared test helpers: an in-memory Supabase stand-in that enforces owner-only access."""

import copy
import time
import uuid

import jwt
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app import loader
from app.auth import CurrentUser, get_current_user
from app.config import Settings, get_settings
from app.datasets import get_store
from app.main import app
from app.supabase_gateway import GatewayError

SECRET = "test-secret-that-is-long-enough-for-hs256"
ALICE, BOB = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"
TABLES = ["datasets", "dataset_versions", "analyses", "chat_messages", "reports", "dashboard_configs", "usage_events"]


class FakeStore:
    """Mimics Supabase with RLS: each user only sees and changes their own rows."""

    def __init__(self, db, user_id):
        self.db, self.user_id = db, user_id

    def _match(self, row, filters):
        if row.get("owner_id") != self.user_id:
            return False
        for k, v in (filters or {}).items():
            if k.endswith(">="):
                if str(row.get(k[:-2], "")) < str(v):
                    return False
            elif str(row.get(k)) != str(v):
                return False
        return True

    def select(self, table, filters=None, order=None, limit=None):
        rows = [copy.deepcopy(r) for r in self.db[table] if self._match(r, filters)]
        if order:
            col, _, direction = order.partition(".")
            rows.sort(key=lambda r: (r.get(col) is None, r.get(col)), reverse=direction == "desc")
        return rows[:limit] if limit else rows

    def insert(self, table, row):
        if self.db.get("fail_insert") == table:
            raise GatewayError("boom")
        if row.get("owner_id") != self.user_id:
            raise GatewayError("RLS violation", 403)
        self.db["clock"] += 1
        stamp = f"2026-12-14T10:{self.db['clock'] // 60:02d}:{self.db['clock'] % 60:02d}+00:00"
        full = {"id": str(uuid.uuid4()), "created_at": stamp, "updated_at": stamp, **row}
        self.db[table].append(full)
        return copy.deepcopy(full)

    def update(self, table, filters, fields):
        for r in self.db[table]:
            if self._match(r, filters):
                r.update(copy.deepcopy(fields))

    def delete(self, table, filters):
        doomed = [r for r in self.db[table] if self._match(r, filters)]
        for r in doomed:
            self.db[table].remove(r)
            if table == "datasets":  # cascade like the real schema
                versions = [v for v in self.db["dataset_versions"] if v["dataset_id"] == r["id"]]
                for v in versions:
                    self.db["dataset_versions"].remove(v)
                    for a in [a for a in self.db["analyses"] if a["dataset_version_id"] == v["id"]]:
                        self.delete("analyses", {"id": a["id"]})
            if table == "analyses":
                for t in ("chat_messages", "reports", "dashboard_configs"):
                    self.db[t] = [x for x in self.db[t] if x.get("analysis_id") != r["id"]]

    def count(self, table, filters=None):
        return len(self.select(table, filters))

    def upload_file(self, path, content, content_type):
        if self.db.get("fail_upload"):
            raise GatewayError("boom")
        assert path.startswith(self.user_id + "/")
        self.db["files"][path] = content

    def download_file(self, path):
        if not path.startswith(self.user_id + "/") or path not in self.db["files"]:
            raise GatewayError("not found", 404)
        return self.db["files"][path]

    def delete_files(self, paths):
        for p in paths:
            self.db["files"].pop(p, None)


def auth(user_id=ALICE):
    token = jwt.encode({"sub": user_id, "aud": "authenticated", "exp": int(time.time()) + 600}, SECRET, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def env():
    db = {t: [] for t in TABLES}
    db.update({"files": {}, "clock": 0})

    def override_store(user: CurrentUser = Depends(get_current_user)):
        return FakeStore(db, user.id)

    app.dependency_overrides[get_settings] = lambda: Settings(supabase_jwt_secret=SECRET, max_upload_mb=1)
    app.dependency_overrides[get_store] = override_store
    loader._CACHE.clear()
    yield TestClient(app), db
    app.dependency_overrides.pop(get_store, None)


def _sales_csv() -> bytes:
    """36 rows over 6 months + 1 duplicate row + 1 row with a missing City."""
    prices = {"Laptop": 50000, "Phone": 20000, "Tablet": 30000}
    lines = ["Date,Product,City,Quantity,Revenue"]
    i = 0
    for month in range(1, 7):
        for day in (3, 17):
            for product, city in (("Laptop", "Delhi"), ("Phone", "Mumbai"), ("Tablet", "Pune")):
                qty = (i * 7) % 9 + 1
                lines.append(f"{day:02d}/{month:02d}/2026,{product},{city},{qty},{qty * prices[product]}")
                i += 1
    lines.append(lines[1])  # exact duplicate of the first data row
    lines.append("05/01/2026,Phone,,2,40000")  # missing City
    return ("\n".join(lines) + "\n").encode()


SALES_CSV = _sales_csv()


def upload(client, user=ALICE, name="sales.csv", content=SALES_CSV):
    return client.post("/api/v1/datasets", headers=auth(user), files={"file": (name, content, "text/csv")})
