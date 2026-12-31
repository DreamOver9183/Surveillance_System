import asyncio
from contextlib import asynccontextmanager, contextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from .api import devices, docs, health, mcp_bridge, streams, summary
from .config import Settings, get_settings
from .database import SessionLocal
from .errors import (
    AmbiguousDevice,
    DeviceError,
    DeviceNotFound,
    DeviceUnavailable,
    DuplicateDevice,
    InvalidDevice,
    describe_pydantic_errors,
)
from .mcp_app import create_mcp
from .models import Device
from .request_guard import RequestGuard
from .services.devices import DeviceService
from .streaming import StreamManager

# 正式環境由 nginx 同源代理，不需要 CORS；只有 Vite 開發伺服器會跨來源
DEV_ORIGINS = ["http://localhost:5173"]

_STATUS_CODES = {
    DeviceNotFound: 404,
    DuplicateDevice: 400,
    AmbiguousDevice: 409,
    DeviceUnavailable: 409,
}


def _handle_device_error(_: Request, exc: DeviceError) -> JSONResponse:
    if isinstance(exc, InvalidDevice):
        detail = [
            {"loc": ["body", field] if field else ["body"], "msg": message, "type": "value_error"}
            for field, message in exc.errors
        ]
        return JSONResponse({"detail": detail}, status_code=422)
    return JSONResponse({"detail": str(exc)}, status_code=_STATUS_CODES.get(type(exc), 400))


def _handle_request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": describe_pydantic_errors(exc.errors())}, status_code=422)


def create_app(settings: Settings | None = None, stream_service=None) -> FastAPI:
    settings = settings or get_settings()
    stream_service = stream_service or StreamManager(settings)

    @contextmanager
    def service_scope():
        with SessionLocal() as db:
            yield DeviceService(db, stream_service, settings)

    mcp = create_mcp(service_scope)
    # 必須先呼叫，session_manager 才會建立
    mcp_http_app = mcp.streamable_http_app()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async with mcp.session_manager.run():
            stream_service.start()
            with SessionLocal() as db:
                for device in db.scalars(select(Device)):
                    stream_service.sync(device)
            try:
                yield
            finally:
                await asyncio.to_thread(stream_service.stop)

    app = FastAPI(title="多媒體week6作業 API", version="3.0.0", docs_url=None, lifespan=lifespan)
    app.state.settings = settings
    app.state.streams = stream_service
    app.state.mcp = mcp

    app.add_middleware(
        CORSMiddleware,
        allow_origins=DEV_ORIGINS,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # 最後加入的在最外層，所有路由（含 /mcp）都先經過檢查
    app.add_middleware(
        RequestGuard,
        allowed_hosts=[host.strip() for host in settings.allowed_hosts.split(",") if host.strip()],
        allowed_origins=DEV_ORIGINS,
    )
    app.add_exception_handler(DeviceError, _handle_device_error)
    app.add_exception_handler(RequestValidationError, _handle_request_validation)

    for module in (health, docs, devices, streams, summary, mcp_bridge):
        app.include_router(module.router)
    # Streamable HTTP：http://localhost:8000/mcp/
    app.mount("/mcp", mcp_http_app)
    return app


app = create_app()
