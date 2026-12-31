"""MCP 工具。/mcp/（Streamable HTTP）與 /api/mcp（JSON-RPC 相容橋接）共用這一份定義。"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import ValidationError

from .errors import DeviceError, summarize_validation_error
from .schemas import DeviceStatus, DeviceWrite
from .services.devices import DeviceService

SERVER_NAME = "week6-camera-mcp"
SERVER_VERSION = "0.3.0"

# 檢查 Host 以防 DNS rebinding。backend 是 compose 內 Agent 連線使用的主機名稱
_LOCAL_HOSTS = ("localhost:*", "127.0.0.1:*", "[::1]:*")
TRANSPORT_SECURITY = TransportSecuritySettings(
    allowed_hosts=[*_LOCAL_HOSTS, "backend:*"],
    allowed_origins=[f"http://{host}" for host in _LOCAL_HOSTS],
)


class CameraMCP(FastMCP):
    async def call_tool(self, name: str, arguments: dict[str, Any]):
        try:
            return await super().call_tool(name, arguments)
        except ToolError as exc:
            # FastMCP 預設把整個例外轉成文字，其中會包含參數原值（可能有 RTSP 密碼）
            cause = exc.__cause__
            if isinstance(cause, ValidationError):
                raise ToolError(summarize_validation_error(cause)) from None
            if isinstance(cause, DeviceError):
                raise ToolError(str(cause)) from None
            if cause is not None:
                raise ToolError(f"工具執行失敗（{type(cause).__name__}）") from None
            raise


def create_mcp(service_scope: Callable[[], AbstractContextManager[DeviceService]]) -> CameraMCP:
    mcp = CameraMCP(
        SERVER_NAME,
        json_response=True,
        stateless_http=True,
        streamable_http_path="/",
        transport_security=TRANSPORT_SECURITY,
    )
    mcp._mcp_server.version = SERVER_VERSION

    def describe(service: DeviceService, device) -> dict[str, Any]:
        runtime = service.runtime(device)
        extra = (
            "stream_connected", "available", "face_count", "reason", "detector_status", "detector_error"
        )  # fmt: skip
        return {
            **service.to_read(device).model_dump(mode="json", exclude={"created_at", "updated_at"}),
            **{key: runtime[key] for key in extra},
        }

    @mcp.tool()
    def list_camera_status() -> dict:
        """List current camera availability and RTSP connection status."""
        with service_scope() as service:
            return service.summary()

    @mcp.tool()
    def get_camera_info(device_id: int | None = None, device_name: str | None = None) -> dict:
        """Get the current runtime status for one camera by id or name."""
        with service_scope() as service:
            device = service.find(device_id, device_name)
            return {"device": describe(service, device), "summary": service.summary([device])}

    @mcp.tool()
    def create_camera(
        name: str,
        status: DeviceStatus,
        location: str,
        ip_address: str,
        mac_address: str,
        serial_number: str,
        model: str,
        manufacturer: str,
        manufacture_date: str,
        warranty_expiry: str,
        rtsp_url: str | None = None,
    ) -> dict:
        """Create a new camera record. Omit rtsp_url to use the shared RTSP source."""
        payload = DeviceWrite.model_validate(
            {
                "name": name,
                "status": status,
                "location": location,
                "ip_address": ip_address,
                "mac_address": mac_address,
                "serial_number": serial_number,
                "model": model,
                "manufacturer": manufacturer,
                "manufacture_date": manufacture_date,
                "warranty_expiry": warranty_expiry,
                "rtsp_url": rtsp_url,
            }
        )
        with service_scope() as service:
            device = service.create(payload)
            return {"device": describe(service, device), "message": f"已新增攝影機：{device.name}"}

    @mcp.tool()
    def delete_camera(device_id: int | None = None, device_name: str | None = None) -> dict:
        """Delete a camera record by id or name."""
        with service_scope() as service:
            device = service.find(device_id, device_name)
            deleted = describe(service, device)
            service.delete(device.id)
            return {"deleted_device": deleted, "message": f"已刪除攝影機：{deleted['name']}"}

    @mcp.tool()
    def get_face_detection_summary() -> dict:
        """Get face-detection status and face counts for each camera."""
        with service_scope() as service:
            summary = service.summary()
        keys = ("id", "name", "face_detection_enabled", "face_count")
        return {
            "rtsp_connected": summary["rtsp_connected"],
            "detection_enabled_count": summary["detection_enabled_count"],
            "devices": [{key: device[key] for key in keys} for device in summary["devices"]],
        }

    return mcp
