import asyncio
import json

from mcp import Client

from services.common.config import get_settings


def decode_tool_result(result):
    if result.is_error:
        raise RuntimeError("MCP tool failed.")
    data = result.structured_content
    if data is None:
        # Unstructured JSON text is a valid MCP result for generic dict/list tools.
        blocks = [block.text for block in result.content if block.type == "text"]
        if len(blocks) != 1:
            raise ValueError("MCP tool returned no usable JSON result.")
        data = json.loads(blocks[0])
    if isinstance(data, dict) and set(data) == {"result"}:
        return data["result"]
    return data


async def call_tool(name: str, arguments: dict | None = None):
    async with asyncio.timeout(30):
        async with Client(get_settings().mcp_url, raise_exceptions=True) as client:
            result = await client.call_tool(name, arguments or {})
            return decode_tool_result(result)


async def list_tools() -> list[str]:
    async with asyncio.timeout(5):
        async with Client(get_settings().mcp_url, raise_exceptions=True) as client:
            tools = await client.list_tools()
            return [tool.name for tool in tools.tools]
