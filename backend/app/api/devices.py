from fastapi import APIRouter, Response, status

from ..schemas import DeviceRead, DeviceWrite, FaceDetectionState, FaceDetectionToggle
from .deps import Service

router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.get("", response_model=list[DeviceRead])
def list_devices(service: Service):
    return [service.to_read(device) for device in service.list()]


@router.post("", response_model=DeviceRead, status_code=status.HTTP_201_CREATED)
def create_device(payload: DeviceWrite, service: Service):
    return service.to_read(service.create(payload))


@router.get("/{device_id}", response_model=DeviceRead)
def get_device(device_id: int, service: Service):
    return service.to_read(service.get(device_id))


@router.put("/{device_id}", response_model=DeviceRead)
def update_device(device_id: int, payload: DeviceWrite, service: Service):
    return service.to_read(service.update(device_id, payload))


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device_id: int, service: Service):
    service.delete(service.get(device_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{device_id}/reconnect", status_code=status.HTTP_202_ACCEPTED)
def reconnect_device(device_id: int, service: Service):
    """立即重試連線；已連線時不做任何事。"""
    service.reconnect(device_id)
    return {"device_id": device_id}


@router.get("/{device_id}/face-detection", response_model=FaceDetectionState)
def get_face_detection_state(device_id: int, service: Service):
    service.get(device_id)
    return FaceDetectionState(
        device_id=device_id, enabled=service.streams.is_detection_enabled(device_id)
    )


@router.put("/{device_id}/face-detection", response_model=FaceDetectionState)
def update_face_detection_state(device_id: int, payload: FaceDetectionToggle, service: Service):
    service.set_detection(device_id, payload.enabled)
    return FaceDetectionState(device_id=device_id, enabled=payload.enabled)
