"""舊版 JSON-RPC 橋接。外部 MCP 用戶端請改用 /mcp/ 的 Streamable HTTP。"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from mcp.server.fastmcp.exceptions import ToolError

from ..mcp_app import SERVER_NAME, SERVER_VERSION

router = APIRouter(tags=["mcp"])

DEFAULT_PROTOCOL_VERSION = "2024-11-05"


def _error(request_id: Any, code: int, message: str, status_code: int) -> JSONResponse:
    body = {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}
    return JSONResponse(body, status_code=status_code)


def _parse_arguments(arguments: Any) -> dict[str, Any]:
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError:
            raise ToolError("arguments 不是有效的 JSON") from None
    if arguments is None:
        return {}
    if not isinstance(arguments, dict):
        raise ToolError("arguments 必須是物件")
    return arguments


async def _call_tool(mcp, params: dict[str, Any]) -> dict[str, Any]:
    try:
        result = await mcp.call_tool(str(params.get("name", "")), _parse_arguments(params.get("arguments")))
    except ToolError as exc:
        return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
    content = result[0] if isinstance(result, tuple) else result
    return {"content": [item.model_dump(mode="json", exclude_none=True) for item in content], "isError": False}


@router.post("/api/mcp")
async def mcp_json_rpc_bridge(request: Request):
    """Legacy JSON-RPC bridge for MCP tools."""
    try:
        payload = await request.json()
    except ValueError:
        return _error(None, -32700, "Parse error", 400)
    if not isinstance(payload, dict):
        return _error(None, -32600, "Invalid Request: 請求必須是 JSON 物件", 400)

    request_id = payload.get("id")
    method = payload.get("method")
    params = payload.get("params") or {}
    if not isinstance(params, dict):
        return _error(request_id, -32602, "Invalid params: params 必須是物件", 400)

    mcp = request.app.state.mcp
    if method == "notifications/initialized":
        return Response(status_code=status.HTTP_202_ACCEPTED)
    if method == "initialize":
        result: dict[str, Any] = {
            "protocolVersion": params.get("protocolVersion", DEFAULT_PROTOCOL_VERSION),
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        tools = await mcp.list_tools()
        result = {"tools": [tool.model_dump(mode="json", by_alias=True, exclude_none=True) for tool in tools]}
    elif method == "tools/call":
        result = await _call_tool(mcp, params)
    else:
        return _error(request_id, -32601, f"Method not found: {method}", 404)
    return {"jsonrpc": "2.0", "id": request_id, "result": result}
