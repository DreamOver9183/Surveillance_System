import time

from fastapi import APIRouter, Response
from fastapi.responses import StreamingResponse

from .deps import Service

router = APIRouter(prefix="/api/devices", tags=["streams"])

NO_CACHE = {"Cache-Control": "no-cache, no-store, must-revalidate"}


def multipart_stream(streams, device_id: int):
    last_version = -1
    while True:
        last_version = streams.wait_for_next_frame(last_version, timeout=1.0)
        payload = streams.render_jpeg(device_id)
        yield (
            b"--frame\r\nContent-Type: image/jpeg\r\n"
            + f"Content-Length: {len(payload)}\r\n\r\n".encode()
            + payload
            + b"\r\n"
        )
        time.sleep(1 / streams.stream_fps)


@router.get("/{device_id}/stream")
def stream_device_feed(device_id: int, service: Service):
    service.require_online(service.get(device_id))
    return StreamingResponse(
        multipart_stream(service.streams, device_id),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers=NO_CACHE,
    )


@router.get("/{device_id}/snapshot")
def snapshot_device_feed(device_id: int, service: Service):
    service.require_online(service.get(device_id))
    return Response(
        service.streams.render_jpeg(device_id), media_type="image/jpeg", headers=NO_CACHE
    )
