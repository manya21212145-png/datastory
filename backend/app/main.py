"""DataStory API entry point. Run with: uvicorn app.main:app --reload"""

import uuid

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from starlette.exceptions import HTTPException as StarletteHTTPException

from app.auth import CurrentUser, get_current_user
from app.config import get_settings
from app.analyses import router as analyses_router
from app.datasets import router as datasets_router

settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Report-Id", "Content-Disposition", "x-request-id"],
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Attach a request id to every response so errors can be traced in logs."""
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    return response


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    # One error shape for the frontend: {"error": {"code", "message"}, "request_id"}
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": detail, "request_id": getattr(request.state, "request_id", None)},
        headers=getattr(exc, "headers", None),
    )


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    # Consistent JSON error shape; no stack traces or dataset contents leak to the client
    return JSONResponse(
        status_code=500,
        content={
            "error": {"code": "internal_error", "message": "Something went wrong."},
            "request_id": getattr(request.state, "request_id", None),
        },
    )


app.include_router(datasets_router)
app.include_router(analyses_router)


@app.get("/api/v1/health")
def health() -> dict:
    return {"status": "ok", "service": settings.app_name}


@app.get("/api/v1/me")
def me(user: CurrentUser = Depends(get_current_user)) -> dict:
    """Simple protected route: proves the frontend's Supabase session works with the API."""
    return {"id": user.id, "email": user.email}


@app.get("/api/v1/limits")
def limits() -> dict:
    """Upload limits, shown on the upload page."""
    return {
        "max_upload_mb": settings.max_upload_mb,
        "max_rows": settings.max_rows,
        "max_columns": settings.max_columns,
        "supported_formats": [".csv", ".xlsx", ".xls"],
        "ai_enabled": bool(settings.gemini_api_key),
    }
