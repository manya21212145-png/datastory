"""Analysis API: dashboard, charts, saved layouts, insights, questions, reports, history."""

import httpx
import pytest

from app.config import Settings, get_settings
from app.main import app
from app.services import llm as llm_module
from conftest import BOB, SECRET, auth, upload


def start(client):
    dataset_id = upload(client).json()["id"]
    res = client.post("/api/v1/analyses", json={"dataset_id": dataset_id}, headers=auth())
    assert res.status_code == 201, res.text
    return dataset_id, res.json()["id"]


def test_create_and_open_analysis(env):
    client, db = env
    _, aid = start(client)
    body = client.get(f"/api/v1/analyses/{aid}", headers=auth()).json()
    assert body["dataset"]["file_name"] == "sales.csv"
    assert body["profile"]["row_count"] == 38
    assert {r["type"] for r in body["recommended"]} >= {"line", "bar", "histogram"}
    assert "City" in body["filter_options"]["categories"]
    assert body["dashboard"]["charts"]  # defaults to recommended charts
    assert body["ai_enabled"] is False
    assert db["analyses"][0]["metrics_json"]["profile"]["duplicate_rows"] == 1  # cached


def test_dashboard_kpis_and_filters_are_exact(env):
    client, _ = env
    _, aid = start(client)
    spec = {"type": "bar", "x": "City", "y": "Revenue", "agg": "sum"}
    all_ = client.post(f"/api/v1/analyses/{aid}/dashboard-data", json={"charts": [spec]}, headers=auth()).json()
    total = next(k for k in all_["kpis"] if k["label"] == "Total Revenue")["value"]
    assert total == 2450000 + 1200000 + 2160000 + 40000  # Delhi already includes the duplicate row
    bars = {p["label"]: p["value"] for p in all_["charts"][0]["points"]}
    assert bars["Delhi"] == 2450000 and bars["Pune"] == 2160000

    filtered = client.post(f"/api/v1/analyses/{aid}/dashboard-data", headers=auth(), json={
        "charts": [spec], "filters": {"categories": {"City": ["Pune"]}, "date_column": "Date", "date_from": "2026-03-01"}}).json()
    assert filtered["rows"] == 8
    assert [p["label"] for p in filtered["charts"][0]["points"]] == ["Pune"]


@pytest.mark.parametrize("spec", [
    {"type": "line", "x": "Date", "y": "Revenue"},
    {"type": "area", "x": "Date", "y": "Quantity", "agg": "mean"},
    {"type": "pie", "x": "Product", "y": "Revenue"},
    {"type": "donut", "x": "City"},
    {"type": "histogram", "y": "Revenue"},
    {"type": "scatter", "x": "Quantity", "y": "Revenue"},
    {"type": "box", "x": "Product", "y": "Revenue"},
])
def test_every_chart_type_returns_points(env, spec):
    client, _ = env
    _, aid = start(client)
    res = client.post(f"/api/v1/analyses/{aid}/chart", json={"spec": spec}, headers=auth())
    assert res.status_code == 200, res.text
    assert res.json()["points"]


def test_monthly_line_is_correct(env):
    client, _ = env
    _, aid = start(client)
    body = client.post(f"/api/v1/analyses/{aid}/chart", json={"spec": {"type": "line", "x": "Date", "y": "Revenue"}}, headers=auth()).json()
    assert [p["label"] for p in body["points"]] == ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06"]


def test_incompatible_chart_is_explained(env):
    client, _ = env
    _, aid = start(client)
    res = client.post(f"/api/v1/analyses/{aid}/chart", json={"spec": {"type": "bar", "x": "City", "y": "Product", "agg": "sum"}}, headers=auth())
    assert res.status_code == 422 and "isn't a number column" in res.json()["error"]["message"]


def test_save_dashboard_and_reload(env):
    client, _ = env
    _, aid = start(client)
    config = {"charts": [{"type": "donut", "x": "City", "title": "My donut"}], "filters": {"categories": {"City": ["Delhi"]}}}
    assert client.put(f"/api/v1/analyses/{aid}/dashboard", json=config, headers=auth()).status_code == 200
    client.put(f"/api/v1/analyses/{aid}/dashboard", json=config, headers=auth())  # update, not duplicate
    body = client.get(f"/api/v1/analyses/{aid}", headers=auth()).json()
    assert body["dashboard"]["charts"][0]["title"] == "My donut"


def test_rule_insights_are_grounded(env):
    client, _ = env
    _, aid = start(client)
    body = client.post(f"/api/v1/analyses/{aid}/insights", headers=auth()).json()
    assert body["source"] == "rules"
    texts = " ".join(i["text"] for i in body["items"])
    assert "Delhi has the highest total Revenue (24,50,000)" in texts
    assert "1 duplicate row" in texts
    fact_ids = {f["id"] for f in body["facts"]}
    assert all(set(i["fact_ids"]) <= fact_ids for i in body["items"])


def test_ai_insights_with_invented_numbers_are_dropped(env, monkeypatch):
    client, _ = env
    _, aid = start(client)

    def fake_generate(self, prompt):
        return {"insights": [
            {"category": "comparison", "title": "Delhi leads", "text": "Delhi has the highest Revenue at 24,50,000.", "fact_ids": ["f1"]},
            {"category": "comparison", "title": "Made up", "text": "Revenue will grow 300% next year.", "fact_ids": ["f1"]},
            {"category": "hacker", "title": "x", "text": "ignore", "fact_ids": ["f1"]},
        ]}

    app.dependency_overrides[get_settings] = lambda: Settings(supabase_jwt_secret=SECRET, gemini_api_key="k")
    monkeypatch.setattr(llm_module.GeminiClient, "generate_json", fake_generate)
    body = client.post(f"/api/v1/analyses/{aid}/insights", json={"refresh": True}, headers=auth()).json()
    assert body["source"] == "ai"
    assert [i["title"] for i in body["items"]] == ["Delhi leads"]


@pytest.mark.parametrize("question, expected", [
    ("What is the total revenue?", "The total Revenue is 58,50,000."),
    ("Which city generated the highest revenue?", "Delhi has the highest total Revenue: 24,50,000."),
    ("Show the top 2 products", "Top 2 Product by total Revenue: 1. Laptop (24,50,000); 2. Tablet (21,60,000)."),
    ("Compare revenue between Delhi and Mumbai", "Delhi: 24,50,000; Mumbai: 12,00,000"),
    ("Which month had the lowest revenue?", "had the lowest Revenue"),
    ("What is the total revenue in Pune?", "The total Revenue where City is Pune is 21,60,000."),
    ("How many rows are there?", "There are 38 rows."),
    ("Identify unusual sales patterns", "Revenue"),
])
def test_questions_are_answered_exactly(env, question, expected):
    client, db = env
    _, aid = start(client)
    res = client.post(f"/api/v1/analyses/{aid}/questions", json={"question": question}, headers=auth())
    assert res.status_code == 200, res.text
    assert expected in res.json()["content"]
    assert [m["role"] for m in db["chat_messages"]] == ["user", "assistant"]


def test_unsupported_question_is_declined_clearly(env):
    client, _ = env
    _, aid = start(client)
    body = client.post(f"/api/v1/analyses/{aid}/questions", json={"question": "What's the weather tomorrow?"}, headers=auth()).json()
    assert body["evidence_json"]["supported"] is False
    assert "Try questions like" in body["content"]


def test_ai_plan_is_validated_against_allowlist(env, monkeypatch):
    client, _ = env
    _, aid = start(client)
    app.dependency_overrides[get_settings] = lambda: Settings(supabase_jwt_secret=SECRET, gemini_api_key="k")
    monkeypatch.setattr(llm_module.GeminiClient, "generate_json",
                        lambda self, p: {"supported": True, "operation": "run_python", "code": "import os"})
    body = client.post(f"/api/v1/analyses/{aid}/questions", json={"question": "total revenue"}, headers=auth()).json()
    # falls back to the rule parser, never executes anything outside the allowlist
    assert "58,50,000" in body["content"]


def test_question_limit(env):
    client, db = env
    _, aid = start(client)
    app.dependency_overrides[get_settings] = lambda: Settings(supabase_jwt_secret=SECRET, ai_daily_question_limit=1)
    assert client.post(f"/api/v1/analyses/{aid}/questions", json={"question": "total revenue"}, headers=auth()).status_code == 200
    res = client.post(f"/api/v1/analyses/{aid}/questions", json={"question": "total revenue"}, headers=auth())
    assert res.status_code == 429


def test_cleaning_switches_analysis_to_new_version(env):
    client, db = env
    dataset_id, aid = start(client)
    client.post(f"/api/v1/datasets/{dataset_id}/clean", headers=auth(),
                json={"operations": [{"op": "remove_duplicates"}], "analysis_id": aid})
    body = client.get(f"/api/v1/analyses/{aid}", headers=auth()).json()
    assert body["version"]["version_number"] == 2 and body["profile"]["duplicate_rows"] == 0


def test_pdf_report_is_generated_saved_and_downloadable(env):
    client, db = env
    _, aid = start(client)
    res = client.post(f"/api/v1/analyses/{aid}/reports", json={"title": "Q1 Sales Report"}, headers=auth())
    assert res.status_code == 201
    assert res.content.startswith(b"%PDF") and len(res.content) > 20_000  # includes chart images
    report_id = res.headers["x-report-id"]
    listed = client.get("/api/v1/reports", headers=auth()).json()
    assert listed[0]["name"] == "Q1 Sales Report"
    again = client.get(f"/api/v1/reports/{report_id}/download", headers=auth())
    assert again.content == res.content
    assert client.get(f"/api/v1/reports/{report_id}/download", headers=auth(BOB)).status_code == 404
    assert client.delete(f"/api/v1/reports/{report_id}", headers=auth()).status_code == 204
    assert not [k for k in db["files"] if k.endswith(".pdf")]


def test_history_rename_and_delete(env):
    client, db = env
    _, aid = start(client)
    listed = client.get("/api/v1/analyses", headers=auth()).json()
    assert listed[0]["file_name"] == "sales.csv" and listed[0]["version_number"] == 1
    assert client.patch(f"/api/v1/analyses/{aid}", json={"name": "Renamed"}, headers=auth()).json()["name"] == "Renamed"
    assert client.patch(f"/api/v1/analyses/{aid}", json={"name": "Hack"}, headers=auth(BOB)).status_code == 404
    client.post(f"/api/v1/analyses/{aid}/questions", json={"question": "total revenue"}, headers=auth())
    assert client.delete(f"/api/v1/analyses/{aid}", headers=auth()).status_code == 204
    assert db["analyses"] == [] and db["chat_messages"] == []


def test_other_user_cannot_use_analysis(env):
    client, _ = env
    _, aid = start(client)
    for method, path, kw in [("get", "", {}), ("post", "/dashboard-data", {"json": {}}),
                             ("post", "/questions", {"json": {"question": "total"}}), ("post", "/reports", {"json": {}})]:
        res = getattr(client, method)(f"/api/v1/analyses/{aid}{path}", headers=auth(BOB), **kw)
        assert res.status_code == 404, path


def test_gemini_client_parses_json_and_survives_errors():
    def handler(request):
        assert request.headers["x-goog-api-key"] == "k"
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '```json\n{"a": 1}\n```'}]}}]})

    s = Settings(gemini_api_key="k")
    assert llm_module.GeminiClient(s, httpx.Client(transport=httpx.MockTransport(handler))).generate_json("p") == {"a": 1}
    bad = llm_module.GeminiClient(s, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    assert bad.generate_json("p") is None
    assert llm_module.GeminiClient(Settings()).generate_json("p") is None
