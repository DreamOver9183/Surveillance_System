"""管理裝置與影像來源的對應。其他模組只透過 StreamManager 使用串流功能。"""

from __future__ import annotations

import asyncio
import logging
import secrets
import threading
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any

from ..config import Settings
from .detector import Detector, DetectorWorker, YoloFaceDetector
from .encoder import Image, JpegEncoder
from .source import CameraSource

logger = logging.getLogger(__name__)

STOP_TIMEOUT_SECONDS = 3
# 沒有新影格時仍定期送出畫面，避免代理伺服器因逾時中斷連線
KEEPALIVE_SECONDS = 1

_BOUNDARY = b"--frame\r\n"


@dataclass(frozen=True)
class DeviceStream:
    """某台裝置目前的串流狀態。"""

    connected: bool
    reason: str | None
    last_frame_at: float | None
    detecting: bool
    face_count: int | None
    detector_status: str
    detector_error: str | None
    stream_version: str


@dataclass
class _Entry:
    url: str | None
    source: CameraSource | None


class StreamManager:
    def __init__(
        self,
        settings: Settings,
        *,
        detector: Detector | None = None,
        source_factory: Callable[[str], CameraSource] = CameraSource,
        detector_options: dict[str, Any] | None = None,
    ):
        self.stream_fps = max(1, settings.camera_stream_fps)
        self._shared_url = settings.shared_rtsp_url
        if settings.shared_rtsp_error:
            logger.error("CAMERA_RTSP_URL 無法使用，視為沒有設定：%s", settings.shared_rtsp_error)
        self._source_factory = source_factory
        self._encoder = JpegEncoder()
        self._detector = DetectorWorker(
            detector or YoloFaceDetector(settings),
            self._detecting_sources,
            settings.face_detection_fps,
            **(detector_options or {}),
        )
        self._lock = threading.RLock()
        self._entries: dict[int, _Entry] = {}
        self._sources: dict[str, CameraSource] = {}
        # 裝置每次換來源就遞增，移除後仍保留，確保重新上線時前端會重連
        self._revisions: dict[int, int] = {}
        self._boot_id = secrets.token_hex(4)

    # ---- 生命週期 ----

    def start(self) -> None:
        self._detector.start()

    def stop(self) -> None:
        with self._lock:
            workers = [self._detector, *self._sources.values()]
            self._entries.clear()
            self._sources.clear()
        for worker in workers:
            worker.signal_stop()
        deadline = time.monotonic() + STOP_TIMEOUT_SECONDS
        for worker in workers:
            worker.join(max(0.0, deadline - time.monotonic()))
        self._encoder.close()

    # ---- 裝置 ----

    def sync(self, device) -> None:
        """裝置新增、修改或服務啟動時呼叫，讓來源與資料庫一致。"""
        if device.status != "online":
            self.remove(device.id)
            return
        url = device.rtsp_url or self._shared_url
        with self._lock:
            current = self._entries.get(device.id)
            if current and current.url == url:
                return
            detecting = bool(current and current.source and device.id in current.source.detecting)
            self._detach(device.id)
            source = self._sources.get(url) if url else None
            if url and source is None:
                source = self._sources[url] = self._source_factory(url)
                source.start()
            if source:
                source.devices.add(device.id)
            self._entries[device.id] = _Entry(url, source)
            self._revisions[device.id] = self._revisions.get(device.id, 0) + 1
            if detecting and source:
                self.set_detection_enabled(device.id, True)

    def remove(self, device_id: int) -> None:
        with self._lock:
            self._detach(device_id)

    def _detach(self, device_id: int) -> None:
        entry = self._entries.pop(device_id, None)
        if entry is None or entry.source is None:
            return
        source = entry.source
        self._stop_detecting(source, device_id)
        source.devices.discard(device_id)
        if not source.devices:
            del self._sources[source.url]
            source.signal_stop()
        source.notify()  # 讓這台裝置的 MJPEG 連線立即發現自己該結束

    def has_source(self, device_id: int) -> bool:
        with self._lock:
            entry = self._entries.get(device_id)
            return bool(entry and entry.source)

    def reconnect(self, device_id: int) -> None:
        with self._lock:
            self._source(device_id).reconnect()

    def _source(self, device_id: int) -> CameraSource:
        entry = self._entries.get(device_id)
        if entry is None or entry.source is None:
            raise LookupError(f"裝置 {device_id} 沒有影像來源")
        return entry.source

    def any_connected(self) -> bool:
        with self._lock:
            return any(source.connected for source in self._sources.values())

    def status(self, device_id: int) -> DeviceStream:
        with self._lock:
            entry = self._entries.get(device_id)
            version = f"{self._boot_id}-{self._revisions.get(device_id, 0)}"
            source = entry.source if entry else None
            if source is None:
                reason = "no_source" if entry else "not_online"
                return DeviceStream(False, reason, None, False, None, "off", None, version)
            reason = source.reason
            detecting = device_id in source.detecting
            counting = detecting and reason is None and source.detector_status == "running"
            return DeviceStream(
                connected=reason is None,
                reason=reason,
                last_frame_at=source.last_frame_at,
                detecting=detecting,
                face_count=len(source.detections) if counting else None,
                detector_status=source.detector_status if detecting else "off",
                detector_error=source.detector_error if detecting else None,
                stream_version=version,
            )

    # ---- 偵測 ----

    def is_detection_enabled(self, device_id: int) -> bool:
        with self._lock:
            entry = self._entries.get(device_id)
            return bool(entry and entry.source and device_id in entry.source.detecting)

    def set_detection_enabled(self, device_id: int, enabled: bool) -> None:
        with self._lock:
            if not enabled:
                entry = self._entries.get(device_id)
                if entry and entry.source:
                    self._stop_detecting(entry.source, device_id)
                return
            source = self._source(device_id)
            source.detecting.add(device_id)
            if source.detector_status in ("off", "error"):
                source.detector_status, source.detector_error = "loading", None
        self._detector.retry_now()

    def _stop_detecting(self, source: CameraSource, device_id: int) -> None:
        source.detecting.discard(device_id)
        if not source.detecting:
            source.detections = []
            source.detector_status, source.detector_error = "off", None

    def _detecting_sources(self) -> list[CameraSource]:
        with self._lock:
            return [source for source in self._sources.values() if source.detecting]

    # ---- 影像 ----

    async def snapshot(self, device_id: int, width: int | None = None) -> Image:
        with self._lock:
            source = self._source(device_id)
            annotate = device_id in source.detecting
        return await self._encoder.encode(source, annotate=annotate, width=width)

    async def mjpeg(self, device_id: int) -> AsyncIterator[bytes]:
        """multipart/x-mixed-replace 的內容；裝置移除、停用或換來源時結束。"""
        with self._lock:
            entry = self._entries.get(device_id)
        if entry is None or entry.source is None:
            return
        source = entry.source
        loop = asyncio.get_running_loop()
        interval = 1 / self.stream_fps
        changed = asyncio.Event()
        last_token = None
        sent_at = float("-inf")
        next_at = loop.time()

        with source.listen(changed):
            yield _BOUNDARY
            while self._entries.get(device_id) is entry and not source.stopping:
                changed.clear()
                token = self._encoder.token(source)
                if token == last_token and loop.time() - sent_at < KEEPALIVE_SECONDS:
                    try:
                        await asyncio.wait_for(changed.wait(), KEEPALIVE_SECONDS)
                    except TimeoutError:
                        pass
                    continue

                payload = (await self._encoder.encode(source, annotate=device_id in source.detecting)).jpeg
                # boundary 放在每格的結尾：瀏覽器收到下一個 boundary 才會畫出這一格
                yield (
                    b"Content-Type: image/jpeg\r\nContent-Length: "
                    + str(len(payload)).encode()
                    + b"\r\n\r\n"
                    + payload
                    + b"\r\n"
                    + _BOUNDARY
                )
                last_token, sent_at = token, loop.time()
                # 以截止時間控速；落後時最多補一格，不累積
                next_at = max(next_at + interval, sent_at - interval)
                if (delay := next_at - loop.time()) > 0:
                    await asyncio.sleep(delay)
