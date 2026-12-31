"""全系統共用一條偵測執行緒，輪流處理各來源的最新影格。

偵測失敗只影響偵測狀態，擷取執行緒不受影響。
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Protocol

import numpy as np

from ..config import Settings
from .source import CameraSource, Detection

logger = logging.getLogger(__name__)

RETRY_SECONDS = 60
DOWNLOAD_TIMEOUT_SECONDS = 10


class PermanentDetectorError(Exception):
    """重試也不會成功，需要使用者處理。訊息會直接顯示在介面上。"""


class DetectorStopped(Exception):
    pass


class Detector(Protocol):
    def load(self, should_stop: Callable[[], bool]) -> None: ...
    def detect(self, frame: np.ndarray) -> list[Detection]: ...


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


class YoloFaceDetector:
    def __init__(self, settings: Settings):
        self.url = settings.yolo_face_model_url
        self.sha256 = settings.yolo_face_model_sha256.lower()
        self.path = settings.models_dir / Path(self.url).name
        self.threads = max(1, settings.detection_threads)
        self._model = None

    def load(self, should_stop: Callable[[], bool]) -> None:
        if self._model is not None:
            return
        self.ensure_file(should_stop)
        # 匯入 ultralytics 需要數秒，用到時才載入
        from ultralytics import YOLO

        model = YOLO(str(self.path))
        self._predict(model, np.zeros((640, 640, 3), dtype=np.uint8))  # 預熱
        self._model = model

    def ensure_file(self, should_stop: Callable[[], bool]) -> None:
        if not self.path.exists():
            self._download(should_stop)
        elif self.sha256 and _sha256(self.path) != self.sha256:
            raise PermanentDetectorError(
                f"模型檔 {self.path.name} 驗證失敗，請更換檔案後重新開啟偵測"
            )

    def _download(self, should_stop: Callable[[], bool]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        partial = self.path.with_name(self.path.name + ".part")
        try:
            with (
                urllib.request.urlopen(self.url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response,
                partial.open("wb") as file,
            ):
                while chunk := response.read(256 * 1024):
                    if should_stop():
                        raise DetectorStopped
                    file.write(chunk)
            if self.sha256 and _sha256(partial) != self.sha256:
                raise PermanentDetectorError("下載的模型檔驗證失敗，請確認模型網址後重新開啟偵測")
            os.replace(partial, self.path)
        finally:
            partial.unlink(missing_ok=True)

    def detect(self, frame: np.ndarray) -> list[Detection]:
        result = self._predict(self._model, frame)
        boxes = result.boxes
        if boxes is None:
            return []
        return [
            (*map(int, xyxy), float(confidence))
            for xyxy, confidence in zip(boxes.xyxy.tolist(), boxes.conf.tolist(), strict=True)
        ]

    def _predict(self, model, frame: np.ndarray):
        import torch

        # ultralytics 初始化時會把執行緒數改回預設值，因此每次推論前都設定
        torch.set_num_threads(self.threads)
        return model.predict(frame, imgsz=640, conf=0.35, verbose=False, device="cpu")[0]


class DetectorWorker:
    def __init__(
        self,
        detector: Detector,
        sources: Callable[[], Iterable[CameraSource]],
        fps: int,
        *,
        retry_seconds: float = RETRY_SECONDS,
    ):
        self._detector = detector
        self._sources = sources  # 回傳目前需要偵測的來源
        self._interval = 1 / max(1, fps)
        self._retry_seconds = retry_seconds
        self._stopping = threading.Event()
        self._wake = threading.Event()
        # 只在偵測執行緒內使用：來源 → (下次可執行時間, 上次處理的影格版本)
        self._schedule: dict[CameraSource, tuple[float, int]] = {}
        self._reset = threading.Event()
        self._thread = threading.Thread(target=self._run, name="face-detector", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def signal_stop(self) -> None:
        self._stopping.set()
        self._wake.set()

    def join(self, timeout: float) -> bool:
        if self._thread.ident is None:
            return True
        self._thread.join(timeout)
        return not self._thread.is_alive()

    def retry_now(self) -> None:
        """使用者重新開啟偵測時呼叫：清除所有等待中的重試，包含永久錯誤。"""
        self._reset.set()
        self._wake.set()

    def _run(self) -> None:
        while not self._stopping.is_set():
            self._wake.clear()
            if self._reset.is_set():
                self._reset.clear()
                self._schedule.clear()

            sources = list(self._sources())
            self._schedule = {s: v for s, v in self._schedule.items() if s in sources}
            if not sources:
                self._wake.wait()
                continue

            did_work = False
            for source in sources:
                if self._stopping.is_set():
                    return
                due_at, seen_version = self._schedule.get(source, (0.0, -1))
                if time.monotonic() < due_at or source.version == seen_version or not source.connected:
                    continue
                did_work = True
                self._process(source)
            if not did_work:
                self._wake.wait(0.02)

    def _process(self, source: CameraSource) -> None:
        started = time.monotonic()
        version, frame = source.version, source.frame
        try:
            if source.detector_status != "running":
                source.detector_status, source.detector_error = "loading", None
                self._detector.load(self._stopping.is_set)
            detections = self._detector.detect(frame)
        except DetectorStopped:
            return
        except Exception as exc:
            permanent = isinstance(exc, PermanentDetectorError)
            logger.warning("人臉偵測失敗（%s）：%s", source.label, exc, exc_info=not permanent)
            source.detections = []
            source.detector_status = "error"
            source.detector_error = (
                str(exc)
                if permanent
                else f"偵測暫時無法使用，{self._retry_seconds:g} 秒後自動重試（{type(exc).__name__}）"
            )
            retry_at = float("inf") if permanent else time.monotonic() + self._retry_seconds
            self._schedule[source] = (retry_at, version)
            return
        if source.detecting:
            source.detections = detections
            source.detector_status, source.detector_error = "running", None
        self._schedule[source] = (started + self._interval, version)
