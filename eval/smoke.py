"""Verify an already-running local API/MCP/web baseline without fake corpus data."""

import asyncio

import httpx
from app.services.mcp_client import decode_tool_result
from mcp import Client

from services.common.config import get_settings


async def main():
    async with httpx.AsyncClient(timeout=40) as client:
        routes = ["/docs", "/dashboard", "/ask", "/rti", "/simplify", "/audit", "/admin", "/login"]
        for route in routes:
            response = await client.get("http://127.0.0.1:3000" + route)
            response.raise_for_status()
        health = await client.get("http://127.0.0.1:3000/api/health")
        health.raise_for_status()
        assert health.json()["dependencies"]["database"]["status"] == "ready"
        assert health.json()["dependencies"]["mcp"]["status"] == "ready"
        print("Frontend routes and API proxy: OK")
        print("Dependency status:", health.json()["dependencies"])
        tools = await client.get("http://127.0.0.1:8000/api/mcp/tools")
        tools.raise_for_status()
        assert "search_laws" in tools.json()["tools"]
    async with Client(get_settings().mcp_url, raise_exceptions=True) as mcp:
        result = await mcp.call_tool("system_status")
        assert not result.is_error
        print("MCP HTTP tool call: OK", decode_tool_result(result))


if __name__ == "__main__":
    asyncio.run(main())
