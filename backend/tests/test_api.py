import time

import jwt
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app

SECRET = "test-secret-that-is-long-enough-for-hs256"


def override_settings():
    return Settings(supabase_jwt_secret=SECRET, supabase_url="")


app.dependency_overrides[get_settings] = override_settings
client = TestClient(app)


def make_token(sub="user-123", aud="authenticated", exp_offset=3600):
    return jwt.encode(
        {"sub": sub, "email": "a@example.com", "aud": aud, "exp": int(time.time()) + exp_offset},
        SECRET,
        algorithm="HS256",
    )


def test_health_is_public():
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers["x-request-id"]


def test_me_requires_token():
    assert client.get("/api/v1/me").status_code == 401


def test_me_with_valid_token():
    res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {make_token()}"})
    assert res.status_code == 200
    assert res.json()["id"] == "user-123"


def test_expired_token_is_rejected():
    token = make_token(exp_offset=-10)
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_wrong_audience_is_rejected():
    token = make_token(aud="anon")
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
