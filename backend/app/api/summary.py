from fastapi import APIRouter

from ..schemas import CameraSummaryResponse
from .deps import Service

router = APIRouter(tags=["summary"])


@router.get("/api/ai/camera-summary", response_model=CameraSummaryResponse)
def get_camera_summary(service: Service):
    return service.summary()
