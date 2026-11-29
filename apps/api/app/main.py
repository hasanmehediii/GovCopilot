import time
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.routers.api import router
from app.routers.auth import router as auth_router
from app.routers.sources import router as sources_router
from app.routers.versions import router as versions_router
from services.common.config import get_settings

structlog.configure(
    processors=[structlog.processors.TimeStamper(fmt="iso"), structlog.processors.JSONRenderer()]
)
logger = structlog.get_logger()
app = FastAPI(
    title="GovCopilot API",
    version="0.1.0",
    description=(
        "Local development baseline. Login and document permissions follow "
        "docs/guideline/access-contract.md (AUTH_MODE); full RTI workflows are pending."
    ),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# Fetch Metadata: only the web app's own pages (proxied as same-origin) or direct navigation.
# Other localhost ports are "same-site" and other websites "cross-site"; both are refused.
# Scripts and curl send no header and are allowed.
BROWSER_SITES_ALLOWED = {"same-origin", "none"}
# Read-only API documentation pages: opening them from the web app (port 3000) is a
# "same-site" navigation and must work. They have no side effects (#60).
DOCS_PATHS = {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}


def browser_site_allowed(request: Request) -> bool:
    site = request.headers.get("sec-fetch-site", "same-origin").lower()
    return site in BROWSER_SITES_ALLOWED


# API responses must never be framed or MIME-sniffed; the source viewer uses blob URLs.
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
}


def error_response(request: Request, status: int, message: str) -> JSONResponse:
    trace_id = request.state.trace_id
    return JSONResponse(
        status_code=status,
        content={"error": {"message": message, "trace_id": trace_id}},
        headers={"X-Trace-Id": trace_id},
    )


def host_name(host: str) -> str:
    """Return the Host header without its port ("[::1]:8000" -> "[::1]")."""
    host = host.strip().lower()
    if host.startswith("["):
        return host.split("]", 1)[0] + "]"
    return host.rsplit(":", 1)[0]


class BodySizeLimit:
    """Refuse request bodies over the limit before the app parses them, with or without
    Content-Length. Bodies are small JSON, so the bounded body is buffered and replayed."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH"}:
            return await self.app(scope, receive, send)
        limit = get_settings().api_max_body_bytes
        length = dict(scope["headers"]).get(b"content-length", b"")
        if length.isdigit() and int(length) > limit:
            return await self.reject(scope, receive, send)
        messages, size = [], 0
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] != "http.request":
                break
            size += len(message.get("body", b""))
            if size > limit:
                return await self.reject(scope, receive, send)
            if not message.get("more_body"):
                break

        async def replay():
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)

    @staticmethod
    async def reject(scope, receive, send):
        # Runs inside trace_request, which adds X-Trace-Id and logs the request.
        trace_id = scope.get("state", {}).get("trace_id", "")
        response = JSONResponse(
            status_code=413,
            content={"error": {"message": "Request body is too large.", "trace_id": trace_id}},
        )
        await response(scope, receive, send)


app.add_middleware(BodySizeLimit)


@app.middleware("http")
async def trace_request(request: Request, call_next):
    request.state.trace_id = str(uuid4())
    started = time.monotonic()
    # Independent of login (and the only guard when AUTH_MODE=off): refuse a rebound
    # DNS name (unknown Host) and browser requests marked cross-site (e.g. <img> or forms).
    if host_name(request.headers.get("host", "")) not in get_settings().api_allowed_hosts:
        response = error_response(request, 400, "Unknown host.")
    elif request.url.path not in DOCS_PATHS and not browser_site_allowed(request):
        response = error_response(request, 403, "Cross-site requests are not allowed.")
    else:
        response = await call_next(request)
    response.headers["X-Trace-Id"] = request.state.trace_id
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        trace_id=request.state.trace_id,
        duration_ms=round((time.monotonic() - started) * 1000),
    )
    return response


@app.exception_handler(HTTPException)
async def http_error(request: Request, error: HTTPException):
    diagnostic = (error.headers or {}).get("X-Diagnostic-Code")
    return JSONResponse(
        status_code=error.status_code,
        content={
            "error": {
                "message": error.detail, "trace_id": request.state.trace_id,
                **({"code": diagnostic} if diagnostic else {}),
            },
        },
        # Keep headers such as Allow (405) or Retry-After.
        headers=getattr(error, "headers", None),
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "message": "Invalid request.",
                "trace_id": request.state.trace_id,
                "fields": [
                    {"location": list(item["loc"]), "message": item["msg"]}
                    for item in error.errors()
                ],
            },
        },
    )


@app.get("/health")
def live():
    return {"status": "ok", "service": "GovCopilot API", "version": "0.1.0"}


app.include_router(router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(sources_router, prefix="/api")
app.include_router(versions_router, prefix="/api")
