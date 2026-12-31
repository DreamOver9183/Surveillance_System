"""裝置的商業邏輯。REST、/mcp/ 與 /api/mcp 都只透過這裡操作裝置。"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import Settings
from ..errors import AmbiguousDevice, DeviceNotFound, DeviceUnavailable, DuplicateDevice
from ..models import Device
from ..rtsp import mask_rtsp_url
from ..schemas import DeviceRead, DeviceWrite
from ..validation import normalize, validate_changes

_UNIQUE_LABELS = {
    "ip_address": "IP 位址",
    "mac_address": "MAC 位址",
    "serial_number": "序號",
    "bim_global_id": "3D 對應",
}


class DeviceService:
    def __init__(self, db: Session, streams, settings: Settings):
        self.db = db
        self.streams = streams
        self.settings = settings

    # ---- 查詢 ----

    def list(self) -> list[Device]:
        return list(self.db.scalars(select(Device).order_by(Device.id.desc())))

    def get(self, device_id: int) -> Device:
        device = self.db.get(Device, device_id)
        if device is None:
            raise DeviceNotFound(f"找不到 id 為 {device_id} 的裝置")
        return device

    def find(self, device_id: int | None = None, device_name: str | None = None) -> Device:
        """以 id 或名稱尋找；名稱先比對完全相同（不分大小寫），再比對部分相同。"""
        if device_id is not None:
            return self.get(device_id)
        name = (device_name or "").strip()
        if not name:
            raise DeviceNotFound("請提供攝影機 id 或名稱")

        for condition in (
            func.lower(Device.name) == name.lower(),
            Device.name.icontains(name, autoescape=True),
        ):
            matches = list(self.db.scalars(select(Device).where(condition).order_by(Device.id)))
            if len(matches) == 1:
                return matches[0]
            if matches:
                found = "、".join(f"{device.name}（id {device.id}）" for device in matches)
                raise AmbiguousDevice(f"找到多台符合條件的攝影機，請改用 id 指定：{found}")
        raise DeviceNotFound(f"找不到名稱包含 {name} 的攝影機")

    # ---- 寫入 ----

    def create(self, payload: DeviceWrite) -> Device:
        device = Device(**validate_changes(normalize(payload.model_dump())))
        self.db.add(device)
        self._commit()
        self.streams.sync(device)
        return device

    def update(self, device_id: int, payload: DeviceWrite) -> Device:
        device = self.get(device_id)
        current = {field: getattr(device, field) for field in DeviceWrite.model_fields}
        submitted = normalize(payload.model_dump(include=payload.model_fields_set))
        changes = {field: value for field, value in submitted.items() if value != current[field]}
        for field, value in validate_changes(changes, current).items():
            setattr(device, field, value)
        self._commit()
        self.streams.sync(device)
        return device

    def delete(self, device: Device) -> None:
        device_id = device.id
        self.db.delete(device)
        self.db.commit()
        self.streams.remove(device_id)

    def set_detection(self, device_id: int, enabled: bool) -> None:
        device = self.get(device_id)
        if enabled:
            self.require_online(device)
        self.streams.set_detection_enabled(device_id, enabled)

    def require_online(self, device: Device) -> None:
        if device.status != "online":
            raise DeviceUnavailable("此裝置目前不是 online 狀態，無法提供影像或偵測")

    def _commit(self) -> None:
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", "") or ""
            for field, label in _UNIQUE_LABELS.items():
                if field in constraint:
                    raise DuplicateDevice(f"{label}已被其他裝置使用") from None
            raise

    # ---- 輸出 ----

    def to_read(self, device: Device) -> DeviceRead:
        base = f"{self.settings.public_api_base_url}/api/devices/{device.id}"
        fields = {field: getattr(device, field) for field in DeviceWrite.model_fields}
        return DeviceRead(
            **{
                **fields,
                "id": device.id,
                "warranty_status": "有效" if device.warranty_expiry >= date.today() else "已過期",
                "rtsp_url": mask_rtsp_url(device.rtsp_url),
                "effective_rtsp_url": mask_rtsp_url(device.rtsp_url or self.settings.camera_rtsp_url),
                "stream_url": f"{base}/stream",
                "snapshot_url": f"{base}/snapshot",
                "face_detection_enabled": self.streams.is_detection_enabled(device.id),
                "created_at": device.created_at,
                "updated_at": device.updated_at,
            }
        )

    def runtime(self, device: Device) -> dict[str, Any]:
        connected = self.streams.is_connected()
        detecting = self.streams.is_detection_enabled(device.id)
        return {
            "id": device.id,
            "name": device.name,
            "status": device.status,
            "location": device.location,
            "ip_address": device.ip_address,
            "stream_connected": connected,
            "available": device.status == "online" and connected,
            "face_detection_enabled": detecting,
            "face_count": self.streams.latest_face_count() if detecting and connected else None,
        }

    def summary(self, devices: list[Device] | None = None) -> dict[str, Any]:
        if devices is None:
            devices = list(self.db.scalars(select(Device).order_by(Device.id)))
        runtime = [self.runtime(device) for device in devices]
        available = [item for item in runtime if item["available"]]
        return {
            "rtsp_connected": self.streams.is_connected(),
            "rtsp_url": mask_rtsp_url(self.settings.camera_rtsp_url),
            "stream_fps": self.settings.camera_stream_fps,
            "total_devices": len(runtime),
            "available_device_count": len(available),
            "detection_enabled_count": sum(item["face_detection_enabled"] for item in runtime),
            "available_devices": available,
            "devices": runtime,
        }
