"""API 的資料格式。這裡只定義型別，寫入規則在 validation.py。"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

DeviceStatus = Literal["online", "offline", "maintenance"]


class DeviceWrite(BaseModel):
    name: str
    status: DeviceStatus
    location: str
    ip_address: str
    mac_address: str
    serial_number: str
    model: str
    manufacturer: str
    manufacture_date: date
    warranty_expiry: date
    # 更新時省略代表不變，null 代表清除
    rtsp_url: str | None = None
    bim_global_id: str | None = None


class DeviceRead(BaseModel):
    id: int
    name: str
    status: str
    location: str
    ip_address: str
    mac_address: str
    serial_number: str
    model: str
    manufacturer: str
    manufacture_date: date
    warranty_expiry: date
    warranty_status: str
    # 裝置自己的來源，密碼已遮蔽；null 代表沿用共用來源
    rtsp_url: str | None
    # 實際使用的來源，密碼已遮蔽；null 代表沒有任何來源
    effective_rtsp_url: str | None
    bim_global_id: str | None
    stream_url: str
    snapshot_url: str
    face_detection_enabled: bool
    created_at: datetime
    updated_at: datetime


class FaceDetectionToggle(BaseModel):
    enabled: bool


class FaceDetectionState(BaseModel):
    device_id: int
    enabled: bool


class CameraRuntimeDevice(BaseModel):
    id: int
    name: str
    status: str
    location: str
    ip_address: str
    stream_connected: bool
    available: bool
    face_detection_enabled: bool
    face_count: int | None


class CameraSummaryResponse(BaseModel):
    rtsp_connected: bool
    rtsp_url: str | None
    stream_fps: int
    total_devices: int
    available_device_count: int
    detection_enabled_count: int
    available_devices: list[CameraRuntimeDevice]
    devices: list[CameraRuntimeDevice]
