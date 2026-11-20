"""Hosted answer generation; keys stay on the Python backend."""

import httpx

from services.common.config import get_settings
from services.rag.guardrails import GroundedOutput

BASE_URL = "https://api.groq.com/openai/v1"


def headers() -> dict[str, str]:
    key = get_settings().groq_api_key.get_secret_value().strip()
    if not key:
        raise httpx.HTTPError("GROQ_API_KEY is not configured.")
    return {"Authorization": f"Bearer {key}"}


async def generate_content(messages: list[dict]) -> str:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=settings.groq_timeout_seconds) as client:
        response = await client.post(
            BASE_URL + "/chat/completions",
            headers=headers(),
            json={
                "model": settings.groq_model,
                "messages": messages,
                "temperature": 0,
                "max_completion_tokens": 2048,
                "stream": False,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "grounded_answer",
                        "strict": False,
                        "schema": GroundedOutput.model_json_schema(),
                    },
                },
            },
        )
        response.raise_for_status()
        choices = response.json().get("choices") or []
        if not choices or choices[0].get("finish_reason") == "length":
            raise ValueError("Missing or truncated model output.")
        content = choices[0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Empty model output.")
        return content


async def model_status() -> dict:
    settings = get_settings()
    base = {"provider": "groq", "models": [settings.groq_model]}
    if not settings.groq_api_key.get_secret_value().strip():
        return {**base, "status": "unavailable", "detail": "Set GROQ_API_KEY on the backend."}
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(BASE_URL + "/models", headers=headers())
            response.raise_for_status()
        models = {item["id"] for item in response.json()["data"]}
        missing = [] if settings.groq_model in models else [settings.groq_model]
        return {**base, "status": "missing_models" if missing else "ready", "missing": missing}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return {
            **base,
            "status": "unavailable",
            "detail": "Groq is unavailable. Check the API key, model access and account limits.",
        }
