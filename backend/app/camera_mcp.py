from __future__ import annotations

import os
from typing import Any

from sqlalchemy import select

from .database import SessionLocal
from .models import Device
from .monitoring import build_camera_summary
from .schemas import DeviceCreate

PUBLIC_API_BASE_URL = os.getenv("PUBLIC_API_BASE_URL", "http://localhost:8000")


def _warranty_status_for(warranty_expiry) -> str:
    from datetime import date

    return "有效" if warranty_expiry >= date.today() else "已過期"


def _camera_stream_url_for(device: Device) -> str:
    return f"{PUBLIC_API_BASE_URL}/api/devices/{device.id}/stream"


def _camera_snapshot_url_for(device: Device) -> str:
    return f"{PUBLIC_API_BASE_URL}/api/devices/{device.id}/snapshot"


def _device_payload(device: Device, stream_service) -> dict[str, Any]:
    return {
        "id": device.id,
        "name": device.name,
        "status": device.status,
        "location": device.location,
        "ip_address": device.ip_address,
        "mac_address": device.mac_address,
        "serial_number": device.serial_number,
        "model": device.model,
        "manufacturer": device.manufacturer,
        "manufacture_date": device.manufacture_date.isoformat(),
        "warranty_expiry": device.warranty_expiry.isoformat(),
        "warranty_status": _warranty_status_for(device.warranty_expiry),
        "stream_url": _camera_stream_url_for(device),
        "snapshot_url": _camera_snapshot_url_for(device),
        "rtsp_url": stream_service.rtsp_url,
        "face_detection_enabled": stream_service.is_detection_enabled(device.id),
    }


def _find_device(
    db,
    *,
    device_id: int | None = None,
    device_name: str | None = None,
) -> Device:
    if device_id is not None:
        device = db.get(Device, device_id)
        if device:
            return device
        raise ValueError(f"找不到 id 為 {device_id} 的攝影機")

    if device_name:
        normalized_name = device_name.strip()
        exact_match = db.scalars(
            select(Device).where(Device.name.ilike(normalized_name))
        ).first()
        if exact_match:
            return exact_match

        partial_matches = db.scalars(
            select(Device).where(Device.name.ilike(f"%{normalized_name}%"))
        ).all()
        if len(partial_matches) == 1:
            return partial_matches[0]
        if len(partial_matches) > 1:
            names = ", ".join(device.name for device in partial_matches)
            raise ValueError(f"找到多台符合條件的攝影機：{names}")

        raise ValueError(f"找不到名稱包含 {device_name} 的攝影機")

    raise ValueError("請提供攝影機 id 或名稱")


def list_camera_status_payload(stream_service) -> dict[str, Any]:
    with SessionLocal() as db:
        devices = db.scalars(select(Device).order_by(Device.id.asc())).all()
        summary = build_camera_summary(devices, stream_service)
        return summary


def get_face_detection_summary_payload(stream_service) -> dict[str, Any]:
    summary = list_camera_status_payload(stream_service)
    return {
        "rtsp_connected": summary["rtsp_connected"],
        "detection_enabled_count": summary["detection_enabled_count"],
        "devices": [
            {
                "id": device["id"],
                "name": device["name"],
                "face_detection_enabled": device["face_detection_enabled"],
                "face_count": device["face_count"],
            }
            for device in summary["devices"]
        ],
    }


def get_camera_info_payload(
    stream_service,
    *,
    device_id: int | None = None,
    device_name: str | None = None,
) -> dict[str, Any]:
    with SessionLocal() as db:
        device = _find_device(db, device_id=device_id, device_name=device_name)
        summary = build_camera_summary([device], stream_service)
        return {
            "device": {
                **_device_payload(device, stream_service),
                "stream_connected": stream_service.is_connected(),
                "available": device.status == "online"
                and stream_service.is_connected(),
                "face_count": (
                    stream_service.latest_face_count()
                    if stream_service.is_detection_enabled(device.id)
                    and stream_service.is_connected()
                    else None
                ),
            },
            "summary": summary,
        }


def create_camera_payload(
    stream_service, camera_data: dict[str, Any]
) -> dict[str, Any]:
    payload = DeviceCreate.model_validate(camera_data)

    with SessionLocal() as db:
        device = Device(**payload.model_dump())
        db.add(device)
        db.commit()
        db.refresh(device)

    stream_service.set_detection_enabled(device.id, False)
    return {
        "device": {
            **_device_payload(device, stream_service),
            "stream_connected": stream_service.is_connected(),
            "available": device.status == "online" and stream_service.is_connected(),
            "face_count": None,
        },
        "message": f"已新增攝影機：{device.name}",
    }


def delete_camera_payload(
    stream_service,
    *,
    device_id: int | None = None,
    device_name: str | None = None,
) -> dict[str, Any]:
    with SessionLocal() as db:
        device = _find_device(db, device_id=device_id, device_name=device_name)
        deleted = _device_payload(device, stream_service)
        db.delete(device)
        db.commit()

    stream_service.set_detection_enabled(deleted["id"], False)
    return {
        "deleted_device": deleted,
        "message": f"已刪除攝影機：{deleted['name']}",
    }
