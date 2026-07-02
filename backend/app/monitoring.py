from __future__ import annotations

from .models import Device
from .streaming import RtspFaceStreamService


def build_device_runtime(device: Device, stream_service: RtspFaceStreamService) -> dict:
    stream_connected = stream_service.is_connected()
    detection_enabled = stream_service.is_detection_enabled(device.id)
    face_count = (
        stream_service.latest_face_count()
        if detection_enabled and stream_connected
        else None
    )

    return {
        "id": device.id,
        "name": device.name,
        "status": device.status,
        "location": device.location,
        "ip_address": device.ip_address,
        "stream_connected": stream_connected,
        "available": device.status == "online" and stream_connected,
        "face_detection_enabled": detection_enabled,
        "face_count": face_count,
    }


def build_camera_summary(
    devices: list[Device],
    stream_service: RtspFaceStreamService,
) -> dict:
    runtime_devices = [
        build_device_runtime(device, stream_service) for device in devices
    ]
    available_devices = [device for device in runtime_devices if device["available"]]
    detection_enabled_devices = [
        device for device in runtime_devices if device["face_detection_enabled"]
    ]

    return {
        "rtsp_connected": stream_service.is_connected(),
        "rtsp_url": stream_service.rtsp_url,
        "stream_fps": stream_service.stream_fps,
        "total_devices": len(runtime_devices),
        "available_device_count": len(available_devices),
        "detection_enabled_count": len(detection_enabled_devices),
        "available_devices": available_devices,
        "devices": runtime_devices,
    }
