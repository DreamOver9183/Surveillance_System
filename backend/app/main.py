import os
from contextlib import AsyncExitStack
from datetime import date
import html
import time
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mcp.server.fastmcp import FastMCP

from .camera_mcp import create_camera_payload
from .camera_mcp import delete_camera_payload
from .camera_mcp import get_camera_info_payload
from .camera_mcp import get_face_detection_summary_payload
from .camera_mcp import list_camera_status_payload
from .database import Base, SessionLocal, engine
from .mcp_server import (
    DEFAULT_PROTOCOL_VERSION,
    SERVER_INFO,
    _handle_tool_call,
    _jsonrpc_error,
    _ok,
    _parse_tool_arguments,
    _tool_definitions,
    _tool_error_result,
)
from .models import Device
from .monitoring import build_camera_summary
from .schemas import (
    CameraSummaryResponse,
    DeviceCreate,
    DeviceRead,
    DeviceUpdate,
    FaceDetectionState,
    FaceDetectionToggle,
)
from .streaming import RtspFaceStreamService

PUBLIC_API_BASE_URL = os.getenv("PUBLIC_API_BASE_URL", "http://localhost:8000")
stream_service = RtspFaceStreamService()
mcp_lifespan = AsyncExitStack()

app = FastAPI(title="多媒體week6作業 API", version="2.0.0", docs_url=None)

# 🛡️ Security: Parse ALLOWED_ORIGINS from environment variable to prevent overly permissive CORS
allowed_origins_str = os.environ.get("ALLOWED_ORIGINS", "")
allowed_origins = [origin.strip() for origin in allowed_origins_str.split(",")] if allowed_origins_str else []

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# MCP Server Definition
mcp = FastMCP(
    "week6-camera-mcp",
    json_response=True,
    stateless_http=True,
    streamable_http_path="/",
)


def build_summary_for_mcp() -> dict:
    return list_camera_status_payload(stream_service)


@mcp.tool()
def list_camera_status() -> dict:
    """List current camera availability and RTSP connection status."""
    return build_summary_for_mcp()


@mcp.tool()
def get_camera_info(device_id: int | None = None, device_name: str | None = None) -> dict:
    """Get the current runtime status for one camera by id or name."""
    return get_camera_info_payload(
        stream_service,
        device_id=device_id,
        device_name=device_name,
    )


@mcp.tool()
def create_camera(
    name: str,
    status: str,
    location: str,
    ip_address: str,
    mac_address: str,
    serial_number: str,
    model: str,
    manufacturer: str,
    manufacture_date: str,
    warranty_expiry: str,
) -> dict:
    """Create a new camera record."""
    return create_camera_payload(
        stream_service,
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
        },
    )


@mcp.tool()
def delete_camera(device_id: int | None = None, device_name: str | None = None) -> dict:
    """Delete a camera record by id or name."""
    return delete_camera_payload(
        stream_service,
        device_id=device_id,
        device_name=device_name,
    )


@mcp.tool()
def get_face_detection_summary() -> dict:
    """Get face-detection status and face counts for each camera."""
    return get_face_detection_summary_payload(stream_service)
# Streamable HTTP transport endpoint: POST/GET/DELETE http://localhost:8000/mcp
app.mount("/mcp", mcp.streamable_http_app())

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def warranty_status_for(warranty_expiry: date) -> str:
    return "有效" if warranty_expiry >= date.today() else "已過期"


def camera_stream_url_for(device: Device) -> str:
    return f"{PUBLIC_API_BASE_URL}/api/devices/{device.id}/stream"


def camera_snapshot_url_for(device: Device) -> str:
    return f"{PUBLIC_API_BASE_URL}/api/devices/{device.id}/snapshot"


def to_device_read(device: Device) -> DeviceRead:
    return DeviceRead.model_validate(
        {
            "id": device.id,
            "name": device.name,
            "status": device.status,
            "location": device.location,
            "ip_address": device.ip_address,
            "mac_address": device.mac_address,
            "serial_number": device.serial_number,
            "model": device.model,
            "manufacturer": device.manufacturer,
            "manufacture_date": device.manufacture_date,
            "warranty_expiry": device.warranty_expiry,
            "warranty_status": warranty_status_for(device.warranty_expiry),
            "stream_url": camera_stream_url_for(device),
            "snapshot_url": camera_snapshot_url_for(device),
            "rtsp_url": stream_service.rtsp_url,
            "face_detection_enabled": stream_service.is_detection_enabled(device.id),
            "created_at": device.created_at,
            "updated_at": device.updated_at,
        }
    )


def get_device_or_404(db: Session, device_id: int) -> Device:
    device = db.get(Device, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="找不到裝置")
    return device


def build_summary(db: Session) -> dict:
    devices = db.scalars(select(Device).order_by(Device.id.asc())).all()
    return build_camera_summary(devices, stream_service)


def multipart_stream(device: Device):
    last_version = -1
    frame_delay = 1 / stream_service.stream_fps

    while True:
        _, _, last_version = stream_service.wait_for_next_frame(last_version, timeout=1.0)
        payload = stream_service.render_jpeg(device.name, device.id)
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n"
            + f"Content-Length: {len(payload)}\r\n\r\n".encode()
            + payload
            + b"\r\n"
        )
        time.sleep(frame_delay)


@app.get("/docs", include_in_schema=False)
def custom_swagger_ui() -> HTMLResponse:
    schema = app.openapi()
    endpoint_cards: list[str] = []

    for path, operations in schema.get("paths", {}).items():
        for method, operation in operations.items():
            summary = operation.get("summary") or operation.get("operationId", "")
            description = operation.get("description") or "No description"
            tags = ", ".join(operation.get("tags", [])) or "-"
            responses = ", ".join(operation.get("responses", {}).keys()) or "-"
            endpoint_cards.append(
                f"""
                <article class="endpoint-card">
                  <div class="endpoint-head">
                    <span class="method method-{html.escape(method)}">{html.escape(method.upper())}</span>
                    <code>{html.escape(path)}</code>
                  </div>
                  <h2>{html.escape(summary)}</h2>
                  <p>{html.escape(description)}</p>
                  <dl class="meta-grid">
                    <div><dt>Tags</dt><dd>{html.escape(tags)}</dd></div>
                    <div><dt>Responses</dt><dd>{html.escape(responses)}</dd></div>
                  </dl>
                </article>
                """
            )

    html_body = f"""
    <!DOCTYPE html>
    <html lang="zh-Hant">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>{html.escape(app.title)} Docs</title>
      <style>
        :root {{
          color-scheme: light;
          font-family: "Segoe UI", "Noto Sans TC", sans-serif;
          background:
            radial-gradient(circle at top right, rgba(160, 214, 202, 0.45), transparent 25%),
            linear-gradient(135deg, #eef6f2 0%, #dbe7ee 100%);
          color: #12303b;
        }}
        * {{ box-sizing: border-box; }}
        body {{ margin: 0; }}
        .page {{
          max-width: 1100px;
          margin: 0 auto;
          padding: 32px 20px 56px;
        }}
        .hero, .endpoint-card, .schema-box {{
          background: rgba(255,255,255,0.86);
          border: 1px solid rgba(94,127,137,0.18);
          border-radius: 24px;
          box-shadow: 0 18px 45px rgba(40, 75, 82, 0.12);
        }}
        .hero {{ padding: 28px; margin-bottom: 24px; }}
        h1, h2, p {{ margin-top: 0; }}
        .hero p {{ color: #47646d; }}
        .quick-links {{ display: flex; flex-wrap: wrap; gap: 12px; margin-top: 18px; }}
        .quick-links a {{
          display: inline-flex;
          padding: 10px 14px;
          border-radius: 999px;
          background: #e8f2f0;
          color: #18404a;
          text-decoration: none;
          font-weight: 600;
        }}
        .endpoint-list {{ display: grid; gap: 16px; margin-bottom: 24px; }}
        .endpoint-card {{ padding: 20px 22px; }}
        .endpoint-head {{ display: flex; align-items: center; gap: 12px; margin-bottom: 14px; flex-wrap: wrap; }}
        .method {{
          display: inline-flex;
          min-width: 72px;
          justify-content: center;
          border-radius: 999px;
          padding: 6px 10px;
          color: white;
          font-weight: 700;
        }}
        .method-get {{ background: #1f7c4d; }}
        .method-post {{ background: #12606d; }}
        .method-put {{ background: #9b6d13; }}
        .method-delete {{ background: #a33f2c; }}
        code {{
          padding: 2px 8px;
          border-radius: 10px;
          background: #f1f6f7;
          font-family: Consolas, monospace;
        }}
        .meta-grid {{
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
          gap: 10px;
          margin: 0;
        }}
        dt {{
          font-size: 0.8rem;
          text-transform: uppercase;
          letter-spacing: 0.08em;
          color: #5c7881;
          margin-bottom: 4px;
        }}
        dd {{ margin: 0; color: #20414a; }}
        .schema-box {{ padding: 20px 22px; }}
        pre {{
          overflow-x: auto;
          padding: 18px;
          border-radius: 16px;
          background: #0f2027;
          color: #e8f6f3;
        }}
      </style>
    </head>
    <body>
      <main class="page">
        <section class="hero">
          <h1>{html.escape(app.title)} 文件頁</h1>
          <p>後端直接讀取 RTSP 串流，並可選擇在畫面上疊出 YOLO 輕量人臉偵測結果。</p>
          <div class="quick-links">
            <a href="/openapi.json" target="_blank" rel="noreferrer">OpenAPI JSON</a>
            <a href="/health" target="_blank" rel="noreferrer">Health Check</a>
            <a href="/api/devices" target="_blank" rel="noreferrer">Devices API</a>
          </div>
        </section>
        <section class="endpoint-list">
          {''.join(endpoint_cards)}
        </section>
        <section class="schema-box">
          <h2>OpenAPI 路徑摘要</h2>
          <pre>{html.escape(str(list(schema.get("paths", {}).keys())))}</pre>
        </section>
      </main>
    </body>
    </html>
    """
    return HTMLResponse(content=html_body)


@app.on_event("startup")
async def on_startup():
    await mcp_lifespan.enter_async_context(mcp.session_manager.run())

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        exists = db.scalar(select(Device.id).limit(1))
        if not exists:
            db.add_all(
                [
                    Device(
                        name="North Lobby Camera",
                        status="online",
                        location="1F 北側大廳",
                        ip_address="127.0.0.11",
                        mac_address="00:1A:C2:10:00:11",
                        serial_number="CAM-100011",
                        model="VisionPro C200",
                        manufacturer="SecureEye",
                        manufacture_date=date(2024, 1, 15),
                        warranty_expiry=date(2027, 1, 15),
                    ),
                    Device(
                        name="Parking Entrance Camera",
                        status="maintenance",
                        location="B1 停車場入口",
                        ip_address="127.0.0.25",
                        mac_address="00:1A:C2:10:00:25",
                        serial_number="CAM-100025",
                        model="VisionPro P450",
                        manufacturer="SecureEye",
                        manufacture_date=date(2023, 8, 3),
                        warranty_expiry=date(2026, 8, 3),
                    ),
                ]
            )
            db.commit()

        for device_id in db.scalars(select(Device.id)).all():
            stream_service.set_detection_enabled(device_id, False)

    stream_service.start()


@app.on_event("shutdown")
async def on_shutdown():
    stream_service.stop()
    await mcp_lifespan.aclose()


@app.get("/health")
def health():
    return {
        "status": "ok",
        "rtsp_connected": stream_service.is_connected(),
        "rtsp_url": stream_service.rtsp_url,
        "stream_fps": stream_service.stream_fps,
    }


@app.post("/api/mcp")
async def mcp_json_rpc_bridge(request: Request):
    """Legacy JSON-RPC bridge for MCP tools.

    External MCP clients should use the Streamable HTTP endpoint at /mcp.
    """
    try:
        payload: dict[str, Any] = await request.json()
    except Exception:
        return JSONResponse(_jsonrpc_error(None, -32700, "Parse error"), status_code=400)

    request_id = payload.get("id")
    method = payload.get("method")
    params = payload.get("params", {}) or {}

    try:
        if method == "initialize":
            protocol_version = params.get("protocolVersion", DEFAULT_PROTOCOL_VERSION)
            return _ok(
                request_id,
                {
                    "protocolVersion": protocol_version,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": SERVER_INFO,
                },
            )

        if method == "notifications/initialized":
            return Response(status_code=status.HTTP_202_ACCEPTED)

        if method == "ping":
            return _ok(request_id, {})

        if method == "tools/list":
            return _ok(request_id, {"tools": _tool_definitions()})

        if method == "tools/call":
            try:
                tool_name = str(params.get("name", ""))
                arguments = _parse_tool_arguments(params.get("arguments", {}))
                return _ok(request_id, _handle_tool_call(tool_name, arguments, stream_service))
            except KeyError as exc:
                detail = exc.args[0] if exc.args else str(exc)
                return _ok(request_id, _tool_error_result(str(detail)))
            except ValueError as exc:
                return _ok(request_id, _tool_error_result(str(exc)))
            except Exception as exc:  # pragma: no cover - defensive
                return _ok(request_id, _tool_error_result(f"Tool execution failed: {exc}"))

        return JSONResponse(
            _jsonrpc_error(request_id, -32601, f"Method not found: {method}"),
            status_code=404,
        )
    except Exception as exc:  # pragma: no cover - defensive
        return JSONResponse(_jsonrpc_error(request_id, -32000, f"Internal error: {exc}"), status_code=500)


@app.get("/api/devices", response_model=list[DeviceRead])
def list_devices(db: Session = Depends(get_db)):
    devices = db.scalars(select(Device).order_by(Device.id.desc())).all()
    return [to_device_read(device) for device in devices]


@app.get("/api/ai/camera-summary", response_model=CameraSummaryResponse)
def get_camera_summary(db: Session = Depends(get_db)):
    return build_summary(db)


@app.get("/api/devices/{device_id}/stream")
def stream_device_feed(device_id: int, db: Session = Depends(get_db)):
    device = get_device_or_404(db, device_id)
    if device.status != "online":
        raise HTTPException(status_code=409, detail="此裝置目前不提供即時畫面")

    return StreamingResponse(
        multipart_stream(device),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Connection": "keep-alive",
        },
    )


@app.get("/api/devices/{device_id}/snapshot")
def snapshot_device_feed(device_id: int, db: Session = Depends(get_db)):
    device = get_device_or_404(db, device_id)
    if device.status != "online":
        raise HTTPException(status_code=409, detail="此裝置目前不提供快照")

    payload = stream_service.render_jpeg(device.name, device.id)
    return Response(
        content=payload,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


@app.get("/api/devices/{device_id}/face-detection", response_model=FaceDetectionState)
def get_face_detection_state(device_id: int, db: Session = Depends(get_db)):
    get_device_or_404(db, device_id)
    return FaceDetectionState(
        device_id=device_id,
        enabled=stream_service.is_detection_enabled(device_id),
    )


@app.put("/api/devices/{device_id}/face-detection", response_model=FaceDetectionState)
def update_face_detection_state(
    device_id: int,
    payload: FaceDetectionToggle,
    db: Session = Depends(get_db),
):
    get_device_or_404(db, device_id)
    stream_service.set_detection_enabled(device_id, payload.enabled)
    return FaceDetectionState(device_id=device_id, enabled=payload.enabled)


@app.post("/api/devices", response_model=DeviceRead, status_code=status.HTTP_201_CREATED)
def create_device(payload: DeviceCreate, db: Session = Depends(get_db)):
    device = Device(**payload.model_dump())
    db.add(device)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail="IP、MAC 或 SN 已存在") from exc
    db.refresh(device)
    stream_service.set_detection_enabled(device.id, False)
    return to_device_read(device)


@app.put("/api/devices/{device_id}", response_model=DeviceRead)
def update_device(device_id: int, payload: DeviceUpdate, db: Session = Depends(get_db)):
    device = get_device_or_404(db, device_id)

    for field, value in payload.model_dump().items():
        setattr(device, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail="IP、MAC 或 SN 已存在") from exc
    db.refresh(device)
    return to_device_read(device)


@app.delete("/api/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device_id: int, db: Session = Depends(get_db)):
    device = get_device_or_404(db, device_id)
    db.delete(device)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
