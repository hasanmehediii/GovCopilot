import asyncio
import importlib.util
import traceback
from contextlib import contextmanager
from pathlib import Path as FilePath

import httpx
import structlog
from fastapi import APIRouter, HTTPException, Path, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from redis.asyncio import Redis

from app.agents.compliance_graph import question_graph
from app.security import (
    CASE_WORKERS,
    CONTENT,
    READERS,
    Scope,
    require,
    scope_for,
    service_args,
)
from app.services.mcp_client import call_tool, list_tools
from services.auth.access import Principal, public_document_ids
from services.common.config import get_settings
from services.common.contracts import (
    AskRequest,
    AskResponse,
    DocumentMetadata,
    DocumentPage,
    DocumentSummary,
    ExplanationInfo,
    ExplanationReview,
    SearchResult,
    SimplifyRequest,
    SimplifyResponse,
)
from services.common.database import get_engine, schema_status
from services.common.source_files import SourceSnapshotUnavailable, source_pdf_bytes
from services.ingestion.job_contracts import AcquisitionRequest
from services.mcp_server import audit as audit_log
from services.rag.diagnostics import RetrievalUnavailable
from services.rag.embeddings import local_assets_available
from services.rag.groq import model_status as groq_model_status
from services.rag.indexes import active_index, compatible_index
from services.rag.simplify import ReviewError, Section, explain
from services.rag.simplify import review as review_explanation

router = APIRouter()
logger = structlog.get_logger()
# Readiness requires these; Redis is optional in this baseline.
# Keep the legacy "ollama" health key for existing UI/evaluation consumers;
# its provider field identifies the configured answer service.
REQUIRED_DEPENDENCIES = ["database", "mcp", "ollama"]


def error_origin(error: BaseException) -> dict:
    """Exception type and raise location only: messages can contain request text or PII."""
    # The MCP client raises anyio task-group exception groups; report the first real cause.
    frames = traceback.extract_tb(error.__traceback__)
    while isinstance(error, BaseExceptionGroup) and error.exceptions:
        error = error.exceptions[0]
        frames = traceback.extract_tb(error.__traceback__) or frames
    where = (
        f"{FilePath(frames[-1].filename).name}:{frames[-1].lineno} in {frames[-1].name}"
        if frames
        else None
    )
    return {"error_type": type(error).__name__, "error_at": where}


async def dependency_status() -> dict:
    settings = get_settings()

    async def database():
        try:
            schema = await asyncio.to_thread(schema_status)
            return {**schema, "driver": get_engine().dialect.name}
        except Exception:
            return {"status": "unavailable", "detail": "Run npm run db:migrate; check database."}

    async def mcp_status():
        try:
            result = await call_tool("system_status", service_args())
            # The MCP server may use another database (or schema) than the API.
            status = "ready" if result.get("database") == "ready" else "unavailable"
            return {"status": status, **result}
        except Exception:
            pass
        # system_status also queries the database; tell a down server from a failed query.
        try:
            await list_tools()
        except Exception:
            return {
                "status": "unavailable",
                "reachable": False,
                "detail": "Start the MCP server on port 3001.",
            }
        return {
            "status": "unavailable",
            "reachable": True,
            "detail": "MCP server is running, but its database query failed. Check the database.",
        }

    async def ollama():
        hosted = await groq_model_status() if settings.answer_provider == "groq" else None
        if hosted is not None and (hosted["status"] != "ready" or not settings.enable_embeddings):
            return {**hosted, "embedding_enabled": settings.enable_embeddings}
        local_embeddings = None
        selected = None
        if settings.enable_embeddings:
            try:
                selected = await asyncio.to_thread(active_index)
            except Exception:
                return {
                    "provider": settings.answer_provider,
                    "status": "unavailable",
                    "embedding_enabled": True,
                    "detail": "Check database availability and apply pending migrations.",
                }
            if not compatible_index(selected):
                return {
                    **(hosted or {}),
                    "provider": settings.answer_provider,
                    "status": "unavailable",
                    "embedding_enabled": True,
                    "detail": "Build and activate a compatible pinned embedding index.",
                }
        if settings.enable_embeddings and settings.embedding_backend == "sentence_transformers":
            local_embeddings = bool(
                importlib.util.find_spec("sentence_transformers") and local_assets_available(
                    settings.embedding_model, settings.embedding_model_revision,
                    settings.local_model_cache,
                )
            )
            if hosted is not None:
                return {
                    **hosted,
                    "embedding_enabled": True,
                    "status": "ready" if local_embeddings else "unavailable",
                    **(
                        {}
                        if local_embeddings
                        else {
                            "detail": "Provision the pinned local embedding model "
                            "and activate its index."
                        }
                    ),
                }
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                response = await client.get(settings.ollama_base_url + "/api/tags")
                response.raise_for_status()
            models = [item["name"] for item in response.json()["models"]]
            required = [settings.ollama_model] if hosted is None else []
            if settings.enable_embeddings and local_embeddings is None:
                required.append(settings.embedding_model)
            missing = [
                name for name in required if name not in models and name + ":latest" not in models
            ]
            return {
                "provider": settings.answer_provider,
                "status": "missing_models" if missing or local_embeddings is False else "ready",
                "models": ([settings.groq_model] if hosted is not None else []) + models,
                "missing": missing,
                "embedding_enabled": settings.enable_embeddings,
            }
        except Exception:
            return {
                "provider": settings.answer_provider,
                "status": "unavailable",
                "detail": "Start Ollama and pull the configured embedding model."
                if hosted is not None
                else "Start Ollama and pull the configured models.",
            }

    async def redis():
        try:
            async with Redis.from_url(
                settings.redis_url, socket_connect_timeout=2, socket_timeout=2
            ) as client:
                await client.ping()
            return {"status": "ready", "required": False}
        except Exception:
            return {
                "status": "unavailable",
                "required": False,
                "detail": "Optional for this baseline.",
            }

    results = await asyncio.gather(database(), mcp_status(), ollama(), redis())
    return dict(zip(["database", "mcp", "ollama", "redis"], results))


@router.get("/health")
async def health():
    dependencies = await dependency_status()
    return {
        "status": "ready"
        if all(dependencies[key]["status"] == "ready" for key in REQUIRED_DEPENDENCIES)
        else "degraded",
        "service": "GovCopilot API",
        "version": "0.1.0",
        "dependencies": dependencies,
    }


@router.get("/ready", status_code=200)
async def ready(request: Request):
    health_result = await health()
    if health_result["status"] != "ready":
        # Keep the shared envelope: message is always a string; details go in "health".
        waiting = [
            name
            for name in REQUIRED_DEPENDENCIES
            if health_result["dependencies"][name]["status"] != "ready"
        ]
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "message": f"Not ready: {', '.join(waiting)}.",
                    "trace_id": request.state.trace_id,
                    "health": health_result,
                }
            },
        )
    return health_result


async def mcp_call(name: str, args: dict | None = None):
    try:
        return await call_tool(name, args)
    except Exception as error:
        logger.warning("mcp_unavailable", tool=name, **error_origin(error))
        raise HTTPException(503, "MCP service unavailable. Start MCP and run database migrations.")


@router.get("/mcp/tools")
async def tools(_: Principal = require("source_admin", "operator")):
    try:
        return {"tools": await list_tools()}
    except Exception:
        raise HTTPException(503, "MCP service unavailable.")


@router.get("/documents")
async def documents(principal: Principal = require(*READERS)):
    scope = await scope_for(principal)
    return {"documents": await mcp_call("list_documents", scope.args())}


async def acquisition_call(name: str, arguments: dict, principal: Principal) -> dict:
    result = await mcp_call(name, (await scope_for(principal)).args(arguments))
    if not result["ok"]:
        code = result["code"]
        status = {
            "job_not_found": 404,
            "acquisition_disabled": 503,
            "queue_full": 429,
            "daily_limit": 429,
            "invalid_limit": 422,
        }.get(code, 409)
        raise HTTPException(status, code)
    return result


@router.get("/acquisition/jobs")
async def acquisition_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    principal: Principal = require("source_admin"),
):
    return await acquisition_call("list_source_acquisitions", {"limit": limit}, principal)


@router.post("/acquisition/jobs")
async def request_acquisition(
    body: AcquisitionRequest, response: Response, principal: Principal = require("source_admin")
):
    result = await acquisition_call(
        "request_source_acquisition", {"request": body.model_dump()}, principal
    )
    response.status_code = 201 if result["created"] else 200
    return result


@router.get("/acquisition/jobs/{job_id}")
async def acquisition_job(job_id: str, principal: Principal = require("source_admin")):
    return await acquisition_call("get_source_acquisition", {"job_id": job_id}, principal)


@router.post("/acquisition/jobs/{job_id}/cancel")
async def cancel_acquisition(job_id: str, principal: Principal = require("source_admin")):
    return await acquisition_call("cancel_source_acquisition", {"job_id": job_id}, principal)


async def indexed_document(document_id: str, scope: Scope) -> DocumentMetadata:
    scope.require_document(document_id)
    result = await mcp_call("get_document_metadata", scope.args({"document_id": document_id}))
    if result["document"] is None:
        raise HTTPException(
            404, "Indexed document not found.", headers={"X-Diagnostic-Code": "document_not_found"}
        )
    return DocumentMetadata.model_validate(result["document"])


@router.get("/documents/{document_id}", response_model=DocumentSummary)
async def document_metadata(document_id: str, principal: Principal = require(*READERS)):
    return await indexed_document(document_id, await scope_for(principal))


@router.get("/documents/{document_id}/pages/{page}", response_model=DocumentPage)
async def document_page(
    document_id: str,
    page: int = Path(ge=1, le=1000),
    principal: Principal = require(*READERS),
):
    scope = await scope_for(principal)
    scope.require_document(document_id)
    result = await mcp_call(
        "get_document_page", scope.args({"document_id": document_id, "page": page})
    )
    if result["page"] is None:
        raise HTTPException(404, "Indexed source page not found.")
    return result["page"]


@router.get("/documents/{document_id}/pdf")
async def source_pdf(
    document_id: str,
    version: str | None = Query(default=None, pattern=r"^[0-9a-f]{64}$"),
    principal: Principal = require(*READERS),
):
    document = await indexed_document(document_id, await scope_for(principal))
    try:
        content = await asyncio.to_thread(source_pdf_bytes, document, version)
    except SourceSnapshotUnavailable as error:
        raise HTTPException(409, str(error)) from error
    return Response(
        content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'inline; filename="source.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Document-Version": version or document.pdf_sha256,
        },
    )


@router.get("/search", response_model=SearchResult)
async def search(
    # Must contain a non-space character: a blank query would fail inside MCP as a fake outage.
    q: str = Query(min_length=1, max_length=4000, pattern=r"\S"),
    top_k: int = Query(default=5, ge=1, le=10),
    document_id: str | None = Query(default=None, pattern=r"^[A-Za-z0-9_-]{1,128}$"),
    principal: Principal = require(*CONTENT),
):
    scope = await scope_for(principal)
    if document_id:
        scope.require_document(document_id)
    return await mcp_call(
        "search_laws",
        scope.args({"query": q, "top_k": top_k, "document_id": document_id}),
    )


questions_in_progress = 0


async def wait_for_disconnect(request: Request) -> None:
    # FastAPI has already consumed the request body before calling the handler.
    while (await request.receive())["type"] != "http.disconnect":
        pass


@router.post("/ask", response_model=AskResponse)
async def ask(body: AskRequest, request: Request, principal: Principal = require(*CONTENT)):
    scope = await scope_for(principal)
    if body.document_id:
        scope.require_document(body.document_id)
    # The egress check (access contract §6) applies with and without login.
    public = scope.public_documents
    if public is None:
        try:
            public = await asyncio.to_thread(public_document_ids)
        except Exception as error:
            # Fail closed: without classifications nothing may leave for a hosted model.
            logger.warning("classification_unavailable", **error_origin(error))
            public = frozenset()
    # The local model answers one question at a time; refuse instead of queueing without limit.
    global questions_in_progress
    if questions_in_progress >= get_settings().ask_max_concurrent:
        raise HTTPException(429, "Too many questions in progress. Try again shortly.")
    questions_in_progress += 1
    try:
        workflow = asyncio.create_task(
            question_graph.ainvoke(
                {
                    **body.model_dump(),
                    "scope": scope.token,
                    "public_documents": public,
                }
            )
        )
        disconnect = asyncio.create_task(wait_for_disconnect(request))
        try:
            done, _ = await asyncio.wait(
                (workflow, disconnect), return_when=asyncio.FIRST_COMPLETED
            )
            if disconnect in done:
                disconnect.result()
                return Response(status_code=499)
            result = workflow.result()
        finally:
            for task in (workflow, disconnect):
                if not task.done():
                    task.cancel()
            # Keep the slot reserved until workflow cancellation has unwound.
            await asyncio.gather(workflow, disconnect, return_exceptions=True)
        response = result["response"]
        response.trace_id = request.state.trace_id
        return response
    except Exception as error:
        logger.warning("question_failed", trace_id=request.state.trace_id, **error_origin(error))
        code = (
            "retrieval_unavailable"
            if isinstance(error, RetrievalUnavailable)
            else ("workflow_unavailable")
        )
        raise HTTPException(
            503,
            "Question workflow unavailable. Check MCP and database readiness.",
            headers={"X-Diagnostic-Code": code},
        ) from error
    finally:
        questions_in_progress -= 1


SECTION_ERRORS = {
    "document_not_found": (404, "Indexed document not found."),
    "section_not_found": (404, "The section was not found near that page."),
    "section_invalid": (422, "Give a numbered section, such as ৭.২."),
    "version_not_indexed": (
        409, "This version is not the indexed version. Open its PDF to read it."
    ),
}


async def public_ids(scope: Scope) -> frozenset:
    public = scope.public_documents
    if public is not None:
        return public
    try:
        return await asyncio.to_thread(public_document_ids)
    except Exception as error:
        # Fail closed: without classifications nothing may leave for a hosted model.
        logger.warning("classification_unavailable", **error_origin(error))
        return frozenset()


@contextmanager
def shared_model_slot():
    """Shares the answer model's capacity with /ask; taken only when a model call is due."""
    global questions_in_progress
    if questions_in_progress >= get_settings().ask_max_concurrent:
        raise HTTPException(429, "Too many requests in progress. Try again shortly.")
    questions_in_progress += 1
    try:
        yield
    finally:
        questions_in_progress -= 1


@router.post("/simplify", response_model=SimplifyResponse)
async def simplify(
    body: SimplifyRequest, request: Request, principal: Principal = require(*CONTENT)
):
    """Explain one section of one document version; see docs/guideline/simplify-contract.md."""
    scope = await scope_for(principal)
    scope.require_document(body.document_id)
    result = await mcp_call(
        "get_section",
        scope.args({
            "document_id": body.document_id,
            "version": body.version,
            "section": body.section,
            "page": body.page,
        }),
    )
    if result["section"] is None:
        code = result["code"] or "section_not_found"
        status, message = SECTION_ERRORS.get(code, (404, "Section not found."))
        raise HTTPException(status, message, headers={"X-Diagnostic-Code": code})
    section = Section.model_validate(result["section"])
    external_allowed = body.document_id in await public_ids(scope)
    response = await explain(
        section, body.language, external_allowed=external_allowed,
        actor=principal.user_id, model_slot=shared_model_slot,
    )
    response.trace_id = request.state.trace_id
    return response


@router.post("/simplify/explanations/{explanation_id}/review", response_model=ExplanationInfo)
async def review_simplify(
    body: ExplanationReview,
    explanation_id: int = Path(ge=1),
    principal: Principal = require("reviewer"),
):
    scope = await scope_for(principal)
    allowed = frozenset(scope.documents) if scope.documents is not None else None
    try:
        return await asyncio.to_thread(
            review_explanation, explanation_id, body.decision, principal.user_id, allowed
        )
    except ReviewError as error:
        status = 404 if error.code == "explanation_not_found" else 409
        raise HTTPException(
            status, str(error), headers={"X-Diagnostic-Code": error.code}
        ) from error


class RedactRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


@router.post("/pii/redact")
async def pii(body: RedactRequest, principal: Principal = require(*CASE_WORKERS)):
    return await mcp_call("redact_text", (await scope_for(principal)).args(body.model_dump()))


@router.get("/audit/verify")
async def audit(principal: Principal = require("operator")):
    return await mcp_call("verify_audit_chain", (await scope_for(principal)).args())


@router.get("/audit/events")
async def audit_events(
    before: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    _: Principal = require("operator"),
):
    """Operator event history: time, action, event ID and subject identifiers only."""
    return await asyncio.to_thread(audit_log.list_events, before, limit)
