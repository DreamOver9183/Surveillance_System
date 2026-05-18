from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


DeviceStatus = Literal["online", "offline", "maintenance"]


class DeviceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    status: DeviceStatus
    location: str = Field(..., min_length=1, max_length=255)
    ip_address: str = Field(..., min_length=7, max_length=45)
    mac_address: str = Field(..., min_length=12, max_length=32)
    serial_number: str = Field(..., min_length=1, max_length=80)
    model: str = Field(..., min_length=1, max_length=120)
    manufacturer: str = Field(..., min_length=1, max_length=120)
    manufacture_date: date
    warranty_expiry: date


class DeviceCreate(DeviceBase):
    pass


class DeviceUpdate(DeviceBase):
    pass


class DeviceRead(DeviceBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    warranty_status: str
    stream_url: str
    snapshot_url: str
    rtsp_url: str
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
    status: DeviceStatus
    location: str
    ip_address: str
    stream_connected: bool
    available: bool
    face_detection_enabled: bool
    face_count: int | None


class CameraSummaryResponse(BaseModel):
    rtsp_connected: bool
    rtsp_url: str
    stream_fps: int
    total_devices: int
    available_device_count: int
    detection_enabled_count: int
    available_devices: list[CameraRuntimeDevice]
    devices: list[CameraRuntimeDevice]
