"""一個 RTSP 網址對應一個 CameraSource，擁有一條擷取執行緒。"""

from __future__ import annotations

import asyncio
import logging
import socket
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from typing import Protocol
from urllib.parse import urlsplit

import cv2
import numpy as np

from ..rtsp import mask_rtsp_url

logger = logging.getLogger(__name__)

Detection = tuple[int, int, int, int, float]

READ_TIMEOUT_SECONDS = 5
DECODE_THREADS = 2
BACKOFF_SECONDS = (1, 2, 4, 8, 16, 30)


class Capture(Protocol):
    def isOpened(self) -> bool: ...
    def read(self) -> tuple[bool, np.ndarray | None]: ...
    def release(self) -> None: ...


def probe_rtsp(url: str, timeout: float = READ_TIMEOUT_SECONDS) -> None:
    """確認對方有回應，否則拋 OSError。

    OpenCV 以全域鎖保護 FFmpeg 的開啟動作，一台沒有回應的攝影機會占住鎖直到逾時，
    拖住其他攝影機的連線。因此先在鎖外確認對方可連線。
    """
    parts = urlsplit(url)
    secure = parts.scheme.lower() == "rtsps"
    address = (parts.hostname, parts.port or (322 if secure else 554))
    with socket.create_connection(address, timeout) as connection:
        if secure:
            return
        host = f"[{address[0]}]" if ":" in address[0] else address[0]
        connection.sendall(f"OPTIONS rtsp://{host}:{address[1]}/ RTSP/1.0\r\nCSeq: 1\r\n\r\n".encode())
        if not connection.recv(16):
            raise ConnectionError("對方未回應 RTSP 請求就關閉連線")


def open_rtsp(url: str) -> Capture:
    probe_rtsp(url)
    timeout_ms = READ_TIMEOUT_SECONDS * 1000
    return cv2.VideoCapture(
        url,
        cv2.CAP_FFMPEG,
        [
            cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, timeout_ms,
            cv2.CAP_PROP_READ_TIMEOUT_MSEC, timeout_ms,
            # 預設每路都開滿 CPU 核心數的執行緒，多路時大多花在切換
            cv2.CAP_PROP_N_THREADS, DECODE_THREADS,
        ],  # fmt: skip
    )


class CameraSource:
    """擷取執行緒寫入最新影格；其他執行緒只讀，影格陣列發布後不再修改。"""

    def __init__(
        self,
        url: str,
        *,
        open_capture: Callable[[str], Capture] = open_rtsp,
        backoff: tuple[float, ...] = BACKOFF_SECONDS,
        stale_after: float = READ_TIMEOUT_SECONDS,
    ):
        self.url = url
        self.label = mask_rtsp_url(url) or ""
        self._open_capture = open_capture
        self._backoff = backoff
        self._stale_after = stale_after

        # 由 StreamManager 在它的鎖內維護
        self.devices: set[int] = set()
        self.detecting: set[int] = set()

        self.frame: np.ndarray | None = None
        self.version = 0
        self.last_frame_at: float | None = None  # time.time()，供畫面顯示
        self._last_frame_mono: float | None = None
        self._reason = "connecting"

        self.detections: list[Detection] = []
        self.detector_status = "off"  # off / loading / running / error
        self.detector_error: str | None = None

        self._lock = threading.Lock()
        self._listeners: set[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = set()
        self._stopping = threading.Event()
        self._wake = threading.Event()  # 提早結束退避等待
        self._attempt = 0
        self._thread = threading.Thread(target=self._run, name=f"capture {self.label}", daemon=True)

    # ---- 生命週期 ----

    def start(self) -> None:
        self._thread.start()

    def signal_stop(self) -> None:
        self._stopping.set()
        self._wake.set()
        self.notify()

    def join(self, timeout: float) -> bool:
        self._thread.join(timeout)
        return not self._thread.is_alive()

    @property
    def stopping(self) -> bool:
        return self._stopping.is_set()

    # ---- 狀態 ----

    @property
    def connected(self) -> bool:
        last = self._last_frame_mono
        return last is not None and time.monotonic() - last < self._stale_after

    @property
    def reason(self) -> str | None:
        """未連線的原因；連線中為 None。"""
        if self.connected:
            return None
        return "stalled" if self._last_frame_mono is not None else self._reason

    def reconnect(self) -> None:
        """重置退避並立即重試；已連線時不做任何事，避免中斷共用者。"""
        if not self.connected:
            self._attempt = 0
            self._wake.set()

    # ---- 通知 ----

    @contextmanager
    def listen(self, event: asyncio.Event):
        entry = (asyncio.get_running_loop(), event)
        with self._lock:
            self._listeners.add(entry)
        try:
            yield
        finally:
            with self._lock:
                self._listeners.discard(entry)

    def notify(self) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for loop, event in listeners:
            try:
                loop.call_soon_threadsafe(event.set)
            except RuntimeError:  # 服務關閉時事件迴圈可能已結束
                pass

    # ---- 擷取 ----

    def _run(self) -> None:
        while not self._stopping.is_set():
            self._wake.clear()
            try:
                self._capture_until_lost()
            except Exception:
                logger.exception("擷取發生例外，稍後重試：%s", self.label)
                self._mark_lost("error")
            if self._stopping.is_set():
                break
            delay = self._backoff[min(self._attempt, len(self._backoff) - 1)]
            self._attempt += 1
            self._wake.wait(delay)

    def _capture_until_lost(self) -> None:
        try:
            capture = self._open_capture(self.url)
        except OSError as exc:
            logger.info("無法連線 %s：%s", self.label, exc)
            self._mark_lost("unreachable")
            return
        try:
            if not capture.isOpened():
                self._mark_lost("unreachable")
                return
            while not self._stopping.is_set():
                ok, frame = capture.read()
                if not ok or frame is None:
                    self._mark_lost("disconnected")
                    return
                self._publish(frame)
        finally:
            capture.release()

    def _publish(self, frame: np.ndarray) -> None:
        self.frame = frame
        self.last_frame_at = time.time()
        self._last_frame_mono = time.monotonic()
        self._attempt = 0
        self.version += 1
        self.notify()

    def _mark_lost(self, reason: str) -> None:
        self._reason = reason
        self._last_frame_mono = None
        self.detections = []
        self.notify()
