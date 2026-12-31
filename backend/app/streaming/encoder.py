"""把影格轉成 JPEG。同一影格、同樣的輸出設定只編碼一次，由所有觀看者共用。"""

from __future__ import annotations

import asyncio
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from typing import NamedTuple
from weakref import WeakKeyDictionary

import cv2
import numpy as np

from .source import CameraSource, Detection

JPEG_QUALITY = 82

_REASON_TEXT = {
    "connecting": "Connecting to RTSP stream",
    "unreachable": "Unable to open RTSP stream, retrying",
    "disconnected": "RTSP stream disconnected, retrying",
    "stalled": "No new frames, waiting for the camera",
    "error": "Capture error, retrying",
}


class Image(NamedTuple):
    jpeg: bytes
    # False 代表這是斷線時的說明圖，不是攝影機的畫面
    live: bool


class JpegEncoder:
    def __init__(self, workers: int = 4):
        self._executor = ThreadPoolExecutor(workers, thread_name_prefix="jpeg")
        self._lock = threading.Lock()
        # 來源 → {(是否畫框, 寬度): (影格識別, 結果)}，只保留最新影格
        self._cache: WeakKeyDictionary[CameraSource, dict] = WeakKeyDictionary()

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    @staticmethod
    def token(source: CameraSource) -> tuple[str, int] | tuple[str, str]:
        """畫面內容的識別；值相同代表畫面沒有變化。"""
        reason = source.reason
        return ("frame", source.version) if reason is None else ("placeholder", reason)

    async def encode(self, source: CameraSource, *, annotate: bool, width: int | None = None) -> Image:
        live, future = self._submit(source, annotate, width)
        # shield：某位觀看者離線時，不可取消其他人共用的編碼工作
        return Image(await asyncio.shield(asyncio.wrap_future(future)), live)

    def _submit(self, source: CameraSource, annotate: bool, width: int | None) -> tuple[bool, Future[bytes]]:
        key = (annotate, width)
        with self._lock:
            token = self.token(source)
            live = token[0] == "frame"
            entries = self._cache.setdefault(source, {})
            cached = entries.get(key)
            if cached and cached[0] == token:
                return live, cached[1]
            for stale in [k for k, (old, _) in entries.items() if old != token]:
                del entries[stale]
            if live:
                detections = list(source.detections) if annotate else []
                future = self._executor.submit(render_frame, source.frame, detections, width)
            else:
                future = self._executor.submit(render_placeholder, token[1], source.label, width)
            entries[key] = (token, future)
            return live, future


def render_frame(frame: np.ndarray, detections: list[Detection], width: int | None) -> bytes:
    if detections:
        frame = frame.copy()  # 影格由所有人共用，畫框前必須複製
        for x1, y1, x2, y2, confidence in detections:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (79, 227, 194), 2)
            cv2.circle(frame, ((x1 + x2) // 2, (y1 + y2) // 2), 6, (0, 99, 255), -1)
            cv2.putText(
                frame, f"{confidence:.2f}", (x1, max(24, y1 - 10)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 99, 255), 2, cv2.LINE_AA,
            )  # fmt: skip
    return _to_jpeg(frame, width)


def render_placeholder(reason: str, label: str, width: int | None) -> bytes:
    frame = np.full((720, 1280, 3), (46, 38, 30), dtype=np.uint8)
    lines = (
        ("RTSP Camera", 1.1, (238, 248, 246)),
        (_REASON_TEXT.get(reason, reason), 0.8, (238, 248, 246)),
        (label, 0.8, (190, 200, 205)),
    )
    for row, (text, scale, color) in enumerate(lines):
        cv2.putText(
            frame, text, (32, 60 + row * 48), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 2, cv2.LINE_AA
        )
    return _to_jpeg(frame, width)


def _to_jpeg(frame: np.ndarray, width: int | None) -> bytes:
    if width and width < frame.shape[1]:
        height = round(frame.shape[0] * width / frame.shape[1])
        frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    if not ok:
        raise RuntimeError("JPEG 編碼失敗")
    return encoded.tobytes()
