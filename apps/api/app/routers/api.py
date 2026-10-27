import asyncio

import httpx
import structlog
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from sqlalchemy import text

from app.agents.compliance_graph import question_graph
from app.services.mcp_client import call_tool, list_tools
from services.common.config import get_settings
from services.common.contracts import AskRequest, AskResponse, SearchResult
from services.common.database import get_engine

router = APIRouter()
logger = structlog.get_logger()


async def dependency_status() -> dict:
    settings = get_settings()

    async def database():
        try:

            def ping():
                with get_engine().connect() as connection:
                    connection.execute(text("SELECT 1 FROM documents LIMIT 1"))

            await asyncio.to_thread(ping)
            return {"status": "ready", "driver": get_engine().dialect.name}
        except Exception:
            return {"status": "unavailable", "detail": "Run npm run db:migrate; check database."}

    async def mcp_status():
        try:
            result = await call_tool("system_status")
            return {"status": "ready", **result}
        except Exception:
            return {"status": "unavailable", "detail": "Start the MCP server on port 3001."}

    async def ollama():
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                response = await client.get(settings.ollama_base_url + "/api/tags")
                response.raise_for_status()
            models = [item["name"] for item in response.json()["models"]]
            required = [settings.ollama_model]
            if settings.enable_embeddings:
                required.append(settings.embedding_model)
            missing = [
                name for name in required if name not in models and name + ":latest" not in models
            ]
            return {
                "status": "missing_models" if missing else "ready",
                "models": models,
                "missing": missing,
                "embedding_enabled": settings.enable_embeddings,
            }
        except Exception:
            return {
                "status": "unavailable",
                "detail": "Start Ollama and pull the configured models.",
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
        if all(dependencies[key]["status"] == "ready" for key in ["database", "mcp", "ollama"])
        else "degraded",
        "service": "GovCopilot API",
        "version": "0.1.0",
        "dependencies": dependencies,
    }


@router.get("/ready", status_code=200)
async def ready():
    health_result = await health()
    if health_result["status"] != "ready":
        raise HTTPException(503, detail=health_result)
    return health_result


async def mcp_call(name: str, args: dict | None = None):
    try:
        return await call_tool(name, args)
    except Exception:
        logger.warning("mcp_unavailable", tool=name)
        raise HTTPException(503, "MCP service unavailable. Start MCP and run database migrations.")


@router.get("/mcp/tools")
async def tools():
    try:
        return {"tools": await list_tools()}
    except Exception:
        raise HTTPException(503, "MCP service unavailable.")


@router.get("/documents")
async def documents():
    return {"documents": await mcp_call("list_documents")}


@router.get("/search", response_model=SearchResult)
async def search(
    q: str = Query(min_length=1, max_length=4000), top_k: int = Query(default=5, ge=1, le=10)
):
    return await mcp_call("search_laws", {"query": q, "top_k": top_k})


@router.post("/ask", response_model=AskResponse)
async def ask(body: AskRequest, request: Request):
    try:
        result = await question_graph.ainvoke(body.model_dump())
        response = result["response"]
        response.trace_id = request.state.trace_id
        return response
    except Exception:
        logger.warning("question_failed", trace_id=request.state.trace_id)
        raise HTTPException(503, "Question workflow unavailable. Check MCP and database readiness.")


class RedactRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


@router.post("/pii/redact")
async def pii(body: RedactRequest):
    return await mcp_call("redact_text", body.model_dump())


@router.get("/audit/verify")
async def audit():
    return await mcp_call("verify_audit_chain")
