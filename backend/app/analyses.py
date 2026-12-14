"""Analyses: dashboard data, charts, saved dashboards, AI insights, Ask Your Data,
reports and history (SRS FR-06 to FR-12)."""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, status
from fastapi.responses import Response

from app.auth import CurrentUser, get_current_user
from app.config import Settings, get_settings
from app.datasets import get_store, public, public_version
from app.loader import api_error, get_owned, latest_version, load_frame, log_usage, storage_failed
from app.services import charts as ch
from app.services import insights as ins
from app.services import questions as qa
from app.services.llm import GeminiClient
from app.services.profiling import profile_dataframe
from app.services.reporting import build_pdf
from app.supabase_gateway import DatasetStore, GatewayError

router = APIRouter(prefix="/api/v1", tags=["analyses"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _context(store: DatasetStore, analysis_id: str, user: CurrentUser):
    """Analysis + its dataset version + parsed data."""
    analysis = get_owned(store, "analyses", analysis_id, user, "Analysis")
    try:
        versions = store.select("dataset_versions", {"id": analysis["dataset_version_id"]}, limit=1)
    except GatewayError:
        raise storage_failed()
    if not versions:
        raise api_error(404, "not_found", "The data for this analysis no longer exists.")
    version = versions[0]
    dataset = get_owned(store, "datasets", version["dataset_id"], user, "Dataset")
    df, types = load_frame(store, version, dataset["file_name"])
    return analysis, version, dataset, df, types


def _metrics(store: DatasetStore, analysis: dict, df, types) -> dict:
    """Profile + facts + recommendations, computed once per data version and saved."""
    m = analysis.get("metrics_json")
    if m and m.get("version_id") == analysis["dataset_version_id"]:
        return m
    profile = profile_dataframe(df)
    m = {
        "version_id": analysis["dataset_version_id"],
        "profile": profile,
        "facts": ins.build_facts(df, types, profile),
        "recommended": ch.recommend_charts(df, types),
        "insights": None,
    }
    try:
        store.update("analyses", {"id": analysis["id"]}, {"metrics_json": m, "profile_json": profile,
                                                         "status": "ready", "updated_at": _now()})
    except GatewayError:
        pass
    analysis["metrics_json"] = m
    return m


def _summary(a: dict) -> dict:
    return {k: a.get(k) for k in ("id", "name", "status", "dataset_version_id", "created_at", "updated_at")}


# ---------- create / list / rename / delete ----------
@router.post("/analyses", status_code=status.HTTP_201_CREATED)
def create_analysis(body: dict = Body(...), user: CurrentUser = Depends(get_current_user),
                    store: DatasetStore = Depends(get_store)) -> dict:
    dataset = get_owned(store, "datasets", str(body.get("dataset_id", "")), user, "Dataset")
    version = latest_version(store, dataset["id"])
    name = (str(body.get("name") or "").strip() or f"Analysis of {dataset['file_name']}")[:120]
    try:
        row = store.insert("analyses", {"owner_id": user.id, "dataset_version_id": version["id"],
                                        "name": name, "status": "pending"})
    except GatewayError:
        raise storage_failed("Couldn't create the analysis.")
    log_usage(store, user, "analysis")
    return _summary(row)


@router.get("/analyses")
def list_analyses(store: DatasetStore = Depends(get_store)) -> list[dict]:
    try:
        analyses = store.select("analyses", order="updated_at.desc")
        versions = {v["id"]: v for v in store.select("dataset_versions")}
        datasets = {d["id"]: d for d in store.select("datasets")}
    except GatewayError:
        raise storage_failed("Couldn't load your analyses.")
    out = []
    for a in analyses:
        v = versions.get(a["dataset_version_id"], {})
        d = datasets.get(v.get("dataset_id"), {})
        out.append({**_summary(a), "dataset_id": d.get("id"), "file_name": d.get("file_name"),
                    "version_number": v.get("version_number")})
    return out


@router.get("/analyses/{analysis_id}")
def get_analysis(analysis_id: str, user: CurrentUser = Depends(get_current_user),
                 store: DatasetStore = Depends(get_store), settings: Settings = Depends(get_settings)) -> dict:
    analysis, version, dataset, df, types = _context(store, analysis_id, user)
    m = _metrics(store, analysis, df, types)
    try:
        configs = store.select("dashboard_configs", {"analysis_id": analysis_id}, limit=1)
    except GatewayError:
        configs = []
    return {
        **_summary(analysis), "dataset": public(dataset), "version": public_version(version),
        "columns": [{"name": c, "type": t} for c, t in types.items()],
        "profile": m["profile"], "recommended": m["recommended"],
        "filter_options": ch.filter_options(df, types),
        "dashboard": (configs[0]["config_json"] if configs else None) or {"charts": m["recommended"][:4]},
        "ai_enabled": GeminiClient(settings).enabled,
    }


@router.patch("/analyses/{analysis_id}")
def rename_analysis(analysis_id: str, body: dict = Body(...), user: CurrentUser = Depends(get_current_user),
                    store: DatasetStore = Depends(get_store)) -> dict:
    get_owned(store, "analyses", analysis_id, user, "Analysis")
    name = str(body.get("name") or "").strip()[:120]
    if not name:
        raise api_error(422, "invalid_name", "Enter a name.")
    try:
        store.update("analyses", {"id": analysis_id}, {"name": name, "updated_at": _now()})
    except GatewayError:
        raise storage_failed()
    return {"id": analysis_id, "name": name}


@router.delete("/analyses/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(analysis_id: str, user: CurrentUser = Depends(get_current_user),
                    store: DatasetStore = Depends(get_store)) -> None:
    get_owned(store, "analyses", analysis_id, user, "Analysis")
    try:
        reports = store.select("reports", {"analysis_id": analysis_id})
        store.delete_files([r["storage_key"] for r in reports if r.get("storage_key")])
        store.delete("analyses", {"id": analysis_id})  # chat messages, reports and dashboard config cascade
    except GatewayError:
        raise storage_failed("Couldn't delete this analysis.")


# ---------- dashboard ----------
@router.post("/analyses/{analysis_id}/dashboard-data")
def dashboard_data(analysis_id: str, body: dict = Body(default={}), user: CurrentUser = Depends(get_current_user),
                   store: DatasetStore = Depends(get_store)) -> dict:
    """KPIs + data for the given charts, with filters applied (all computed server-side)."""
    _, _, _, df, types = _context(store, analysis_id, user)
    view = ch.apply_filters(df, types, body.get("filters"))
    results = []
    for spec in (body.get("charts") or [])[:12]:
        try:
            results.append(ch.chart_data(view, types, spec))
        except ch.ChartError as exc:
            results.append({"spec": spec, "title": spec.get("title") or "Chart", "points": [], "error": str(exc)})
    return {"kpis": ch.kpis(view, types), "charts": results, "rows": int(len(view)), "total_rows": int(len(df))}


@router.post("/analyses/{analysis_id}/chart")
def single_chart(analysis_id: str, body: dict = Body(...), user: CurrentUser = Depends(get_current_user),
                 store: DatasetStore = Depends(get_store)) -> dict:
    _, _, _, df, types = _context(store, analysis_id, user)
    view = ch.apply_filters(df, types, body.get("filters"))
    try:
        return ch.chart_data(view, types, body.get("spec") or {})
    except ch.ChartError as exc:
        raise api_error(422, "invalid_chart", str(exc))


@router.put("/analyses/{analysis_id}/dashboard")
def save_dashboard(analysis_id: str, body: dict = Body(...), user: CurrentUser = Depends(get_current_user),
                   store: DatasetStore = Depends(get_store)) -> dict:
    get_owned(store, "analyses", analysis_id, user, "Analysis")
    charts = [c for c in (body.get("charts") or []) if isinstance(c, dict)][:12]
    config = {"charts": charts, "filters": body.get("filters") or {}}
    if len(json.dumps(config)) > 50_000:
        raise api_error(422, "too_large", "This dashboard is too large to save.")
    try:
        existing = store.select("dashboard_configs", {"analysis_id": analysis_id}, limit=1)
        if existing:
            store.update("dashboard_configs", {"analysis_id": analysis_id}, {"config_json": config, "updated_at": _now()})
        else:
            store.insert("dashboard_configs", {"analysis_id": analysis_id, "owner_id": user.id, "config_json": config})
    except GatewayError:
        raise storage_failed("Couldn't save the dashboard.")
    return config


# ---------- AI insights ----------
def _insights(store, analysis, df, types, settings: Settings, refresh: bool = False) -> dict:
    m = _metrics(store, analysis, df, types)
    if m.get("insights") and not refresh:
        return m["insights"]
    facts = m["facts"]
    llm = GeminiClient(settings)
    items, source = [], "rules"
    if llm.enabled and facts:
        raw = llm.generate_json(ins.insights_prompt(facts, [{"name": c, "type": t} for c, t in types.items()]))
        items = ins.validate_ai_insights((raw or {}).get("insights"), facts)
        source = "ai" if items else "rules"
    if not items:
        items = ins.rule_insights(facts)
    result = {"items": items, "source": source, "facts": facts, "generated_at": _now(),
              "note": None if facts else "There isn't enough suitable data to generate insights."}
    m["insights"] = result
    try:
        store.update("analyses", {"id": analysis["id"]}, {"metrics_json": m})
    except GatewayError:
        pass
    return result


@router.post("/analyses/{analysis_id}/insights")
def generate_insights(analysis_id: str, body: dict = Body(default={}), user: CurrentUser = Depends(get_current_user),
                      store: DatasetStore = Depends(get_store), settings: Settings = Depends(get_settings)) -> dict:
    analysis, _, _, df, types = _context(store, analysis_id, user)
    return _insights(store, analysis, df, types, settings, refresh=bool(body.get("refresh")))


# ---------- Ask Your Data ----------
@router.get("/analyses/{analysis_id}/messages")
def list_messages(analysis_id: str, user: CurrentUser = Depends(get_current_user),
                  store: DatasetStore = Depends(get_store)) -> list[dict]:
    get_owned(store, "analyses", analysis_id, user, "Analysis")
    try:
        rows = store.select("chat_messages", {"analysis_id": analysis_id}, order="created_at.asc")
    except GatewayError:
        raise storage_failed()
    return [{k: r.get(k) for k in ("id", "role", "content", "evidence_json", "created_at")} for r in rows]


@router.post("/analyses/{analysis_id}/questions")
def ask_question(analysis_id: str, body: dict = Body(...), user: CurrentUser = Depends(get_current_user),
                 store: DatasetStore = Depends(get_store), settings: Settings = Depends(get_settings)) -> dict:
    question = str(body.get("question") or "").strip()[:500]
    if not question:
        raise api_error(422, "empty_question", "Type a question first.")
    analysis, _, _, df, types = _context(store, analysis_id, user)

    since = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    try:
        used = store.count("usage_events", {"kind": "question", "created_at>=": since})
    except GatewayError:
        used = 0
    if used >= settings.ai_daily_question_limit:
        raise api_error(429, "limit_reached", f"You've asked {settings.ai_daily_question_limit} questions today. The limit resets at midnight (UTC).")

    try:
        history = [{"role": m["role"], "content": m["content"]} for m in
                   store.select("chat_messages", {"analysis_id": analysis_id}, order="created_at.desc", limit=6)][::-1]
    except GatewayError:
        history = []

    plan, source = None, "rules"
    llm = GeminiClient(settings)
    if llm.enabled:
        raw = llm.generate_json(qa.ai_prompt(question, history, df, types))
        if raw and raw.get("supported") is False:
            plan = {"unsupported": raw.get("reason")}
        elif raw:
            plan, source = raw, "ai"
    if plan is None or (source == "ai" and plan.get("operation") not in qa.OPERATIONS):
        plan, source = qa.rule_parse(question, df, types), "rules"

    try:
        if not plan or "unsupported" in plan:
            raise qa.QuestionError(qa.unsupported_message((plan or {}).get("unsupported")))
        clean = qa.validate_plan(plan, df, types)
        result = qa.execute(clean, df, types)
        result.update({"operation": clean, "supported": True})
    except qa.QuestionError as exc:
        msg = str(exc)
        if "Try questions like" not in msg:
            msg = qa.unsupported_message(msg)
        result = {"answer": msg, "supported": False, "chart": None, "evidence": [], "result": {}}

    evidence = {"evidence": result.get("evidence"), "operation": result.get("operation"), "chart": result.get("chart"),
                "supported": result["supported"], "understood_by": source}
    try:
        store.insert("chat_messages", {"analysis_id": analysis_id, "owner_id": user.id, "role": "user", "content": question})
        saved = store.insert("chat_messages", {"analysis_id": analysis_id, "owner_id": user.id, "role": "assistant",
                                               "content": result["answer"], "evidence_json": evidence})
    except GatewayError:
        saved = {}
    log_usage(store, user, "question")
    return {"id": saved.get("id"), "role": "assistant", "content": result["answer"], "evidence_json": evidence,
            "remaining_today": max(0, settings.ai_daily_question_limit - used - 1)}


# ---------- reports ----------
@router.post("/analyses/{analysis_id}/reports", status_code=status.HTTP_201_CREATED)
def create_report(analysis_id: str, body: dict = Body(default={}), user: CurrentUser = Depends(get_current_user),
                  store: DatasetStore = Depends(get_store), settings: Settings = Depends(get_settings)) -> Response:
    analysis, version, dataset, df, types = _context(store, analysis_id, user)
    m = _metrics(store, analysis, df, types)
    insight = _insights(store, analysis, df, types, settings)
    try:
        configs = store.select("dashboard_configs", {"analysis_id": analysis_id}, limit=1)
    except GatewayError:
        configs = []
    specs = ((configs[0]["config_json"] or {}).get("charts") if configs else None) or m["recommended"][:4]
    charts = []
    for spec in specs[:6]:
        try:
            charts.append(ch.chart_data(df, types, spec))
        except ch.ChartError:
            pass
    title = (str(body.get("title") or "").strip() or analysis["name"])[:120]
    pdf = build_pdf(title=title, dataset=dataset, version=version, profile=m["profile"], kpis=ch.kpis(df, types),
                    charts=charts, insights=insight["items"], insights_source=insight["source"])
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    key = f"{user.id}/{dataset['id']}/reports/{analysis_id}-{stamp}.pdf"
    report_id = None
    try:
        store.upload_file(key, pdf, "application/pdf")
        report_id = store.insert("reports", {"analysis_id": analysis_id, "owner_id": user.id, "name": title,
                                             "format": "pdf", "storage_key": key, "status": "ready"}).get("id")
    except GatewayError:
        pass  # the user still gets the PDF even if saving a copy failed
    log_usage(store, user, "report")
    filename = "".join(c if c.isalnum() or c in "._- " else "_" for c in title) + ".pdf"
    return Response(pdf, media_type="application/pdf", status_code=201,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"',
                             "X-Report-Id": report_id or ""})


@router.get("/reports")
def list_reports(store: DatasetStore = Depends(get_store)) -> list[dict]:
    try:
        rows = store.select("reports", order="created_at.desc")
    except GatewayError:
        raise storage_failed("Couldn't load your reports.")
    return [{k: r.get(k) for k in ("id", "analysis_id", "name", "format", "status", "created_at")} for r in rows]


@router.get("/reports/{report_id}/download")
def download_report(report_id: str, user: CurrentUser = Depends(get_current_user),
                    store: DatasetStore = Depends(get_store)) -> Response:
    report = get_owned(store, "reports", report_id, user, "Report")
    try:
        pdf = store.download_file(report["storage_key"])
    except GatewayError:
        raise storage_failed("Couldn't download this report.")
    filename = "".join(c if c.isalnum() or c in "._- " else "_" for c in report["name"]) + ".pdf"
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(report_id: str, user: CurrentUser = Depends(get_current_user),
                  store: DatasetStore = Depends(get_store)) -> None:
    report = get_owned(store, "reports", report_id, user, "Report")
    try:
        if report.get("storage_key"):
            store.delete_files([report["storage_key"]])
        store.delete("reports", {"id": report_id})
    except GatewayError:
        raise storage_failed("Couldn't delete this report.")
