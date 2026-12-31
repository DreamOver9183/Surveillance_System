from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import StreamingResponse

from ..errors import DeviceUnavailable
from .deps import Service

router = APIRouter(prefix="/api/devices", tags=["streams"])

NO_CACHE = {"Cache-Control": "no-cache, no-store, must-revalidate"}


def streamable_device(device_id: int, service: Service) -> int:
    """同步的資料庫查詢放在執行緒池，影像本身由事件迴圈處理。"""
    service.require_stream(service.get(device_id))
    return device_id


Streamable = Annotated[int, Depends(streamable_device)]


@router.get("/{device_id}/stream")
async def stream_device_feed(device_id: Streamable, request: Request):
    return StreamingResponse(
        request.app.state.streams.mjpeg(device_id),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers=NO_CACHE,
    )


@router.get("/{device_id}/snapshot")
async def snapshot_device_feed(
    device_id: Streamable,
    request: Request,
    width: Annotated[int | None, Query(ge=160, le=1280)] = None,
):
    try:
        image = await request.app.state.streams.snapshot(device_id, width)
    except LookupError:  # 檢查之後、取圖之前裝置剛好被停用
        raise DeviceUnavailable("此裝置目前無法提供影像") from None
    # 斷線時回傳的是說明圖；前端據此保留攝影機真正的最後一格
    headers = {**NO_CACHE, "X-Frame-Live": "true" if image.live else "false"}
    return Response(image.jpeg, media_type="image/jpeg", headers=headers)
