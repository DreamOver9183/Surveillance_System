from __future__ import annotations

import json
from typing import Any

from .camera_mcp import create_camera_payload
from .camera_mcp import delete_camera_payload
from .camera_mcp import get_camera_info_payload
from .camera_mcp import get_face_detection_summary_payload
from .camera_mcp import list_camera_status_payload
from .streaming import RtspFaceStreamService


SERVER_INFO = {"name": "week6-camera-mcp", "version": "0.2.0"}
DEFAULT_PROTOCOL_VERSION = "2024-11-05"


def _ok(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _jsonrpc_error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def _tool_error_result(message: str) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": message}],
        "isError": True,
    }


def _tool_result(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
        "isError": False,
    }


def _tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": "list_camera_status",
            "description": "List current camera availability and RTSP connection status.",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "get_camera_info",
            "description": "Get the current runtime status for one camera by id or name.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "device_id": {"type": "integer"},
                    "device_name": {"type": "string"},
                },
            },
        },
        {
            "name": "create_camera",
            "description": "Create a new camera record.",
            "inputSchema": {
                "type": "object",
                "required": [
                    "name",
                    "status",
                    "location",
                    "ip_address",
                    "mac_address",
                    "serial_number",
                    "model",
                    "manufacturer",
                    "manufacture_date",
                    "warranty_expiry",
                ],
                "properties": {
                    "name": {"type": "string"},
                    "status": {
                        "type": "string",
                        "enum": ["online", "offline", "maintenance"],
                    },
                    "location": {"type": "string"},
                    "ip_address": {"type": "string"},
                    "mac_address": {"type": "string"},
                    "serial_number": {"type": "string"},
                    "model": {"type": "string"},
                    "manufacturer": {"type": "string"},
                    "manufacture_date": {"type": "string", "format": "date"},
                    "warranty_expiry": {"type": "string", "format": "date"},
                },
            },
        },
        {
            "name": "delete_camera",
            "description": "Delete a camera record by id or name.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "device_id": {"type": "integer"},
                    "device_name": {"type": "string"},
                },
            },
        },
        {
            "name": "get_face_detection_summary",
            "description": "Get face-detection status and face counts for each camera.",
            "inputSchema": {"type": "object", "properties": {}},
        },
    ]


def _parse_tool_arguments(arguments: Any) -> dict[str, Any]:
    if arguments is None:
        return {}
    if isinstance(arguments, dict):
        return arguments
    if isinstance(arguments, str):
        try:
            parsed = json.loads(arguments)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON string in tool arguments") from exc
        if not isinstance(parsed, dict):
            raise ValueError("Tool arguments JSON must decode to an object")
        return parsed
    raise ValueError("Tool arguments must be an object or JSON string")


def _handle_tool_call(
    name: str, arguments: dict[str, Any], stream_service: RtspFaceStreamService
) -> dict[str, Any]:
    if name == "list_camera_status":
        return _tool_result(list_camera_status_payload(stream_service))

    if name == "get_camera_info":
        return _tool_result(
            get_camera_info_payload(
                stream_service,
                device_id=arguments.get("device_id"),
                device_name=arguments.get("device_name"),
            )
        )

    if name == "create_camera":
        return _tool_result(create_camera_payload(stream_service, arguments))

    if name == "delete_camera":
        return _tool_result(
            delete_camera_payload(
                stream_service,
                device_id=arguments.get("device_id"),
                device_name=arguments.get("device_name"),
            )
        )

    if name == "get_face_detection_summary":
        return _tool_result(get_face_detection_summary_payload(stream_service))

    raise KeyError(f"Unknown tool: {name}")
