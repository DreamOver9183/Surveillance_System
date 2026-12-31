from fastapi import APIRouter, Request

from ..rtsp import mask_rtsp_url

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request):
    state = request.app.state
    return {
        "status": "ok",
        "rtsp_connected": state.streams.any_connected(),
        "rtsp_url": mask_rtsp_url(state.settings.shared_rtsp_url),
        "stream_fps": state.settings.camera_stream_fps,
    }
