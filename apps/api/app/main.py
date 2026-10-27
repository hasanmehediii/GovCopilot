import time
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.routers.api import router
from services.common.config import get_settings

structlog.configure(
    processors=[structlog.processors.TimeStamper(fmt="iso"), structlog.processors.JSONRenderer()]
)
logger = structlog.get_logger()
app = FastAPI(
    title="GovCopilot API",
    version="0.1.0",
    description="Local development baseline. Auth/RBAC and full RTI workflows are pending.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def trace_request(request: Request, call_next):
    request.state.trace_id = str(uuid4())
    started = time.monotonic()
    response = await call_next(request)
    response.headers["X-Trace-Id"] = request.state.trace_id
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
    return JSONResponse(
        status_code=error.status_code,
        content={
            "error": {"message": error.detail, "trace_id": request.state.trace_id},
        },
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
