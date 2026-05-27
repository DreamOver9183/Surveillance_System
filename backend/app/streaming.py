import os
import threading
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO


DEFAULT_RTSP_URL = "rtsp://localhost:554/live"
DEFAULT_STREAM_FPS = 30
DEFAULT_DETECTION_FPS = 5
DEFAULT_FACE_MODEL_URL = (
    "https://github.com/YapaLab/yolo-face/releases/download/1.0.0/yolov8n-face.pt"
)


class RtspFaceStreamService:
    def __init__(self):
        self.rtsp_url = os.getenv("CAMERA_RTSP_URL", DEFAULT_RTSP_URL)
        self.stream_fps = max(
            1, int(os.getenv("CAMERA_STREAM_FPS", str(DEFAULT_STREAM_FPS)))
        )
        self.detection_fps = max(
            1, int(os.getenv("FACE_DETECTION_FPS", str(DEFAULT_DETECTION_FPS)))
        )
        self.model_url = os.getenv("YOLO_FACE_MODEL_URL", DEFAULT_FACE_MODEL_URL)
        self.model_path = (
            Path(__file__).resolve().parent.parent
            / "models"
            / Path(self.model_url).name
        )

        self._frame = self._placeholder_frame("Waiting for RTSP stream")
        self._detections: list[tuple[int, int, int, int, float]] = []
        self._version = 0
        self._connected = False
        self._detection_enabled: dict[int, bool] = {}
        self._condition = threading.Condition()
        self._worker: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._model: YOLO | None = None
        self._model_lock = threading.Lock()

    def start(self):
        if self._worker and self._worker.is_alive():
            return

        self._stop_event.clear()
        self._worker = threading.Thread(target=self._capture_loop, daemon=True)
        self._worker.start()

    def stop(self):
        self._stop_event.set()
        if self._worker and self._worker.is_alive():
            self._worker.join(timeout=5)

    def is_connected(self) -> bool:
        with self._condition:
            return self._connected

    def is_detection_enabled(self, device_id: int) -> bool:
        return self._detection_enabled.get(device_id, False)

    def set_detection_enabled(self, device_id: int, enabled: bool):
        self._detection_enabled[device_id] = enabled

    def any_detection_enabled(self) -> bool:
        return any(self._detection_enabled.values())

    def wait_for_next_frame(
        self,
        last_version: int,
        timeout: float = 1.0,
    ) -> tuple[np.ndarray, list[tuple[int, int, int, int, float]], int]:
        with self._condition:
            self._condition.wait_for(
                lambda: self._version > last_version, timeout=timeout
            )
            return self._frame.copy(), list(self._detections), self._version

    def latest_frame(self) -> tuple[np.ndarray, list[tuple[int, int, int, int, float]]]:
        with self._condition:
            return self._frame.copy(), list(self._detections)

    def latest_face_count(self) -> int:
        with self._condition:
            return len(self._detections)

    def render_jpeg(self, device_name: str, device_id: int) -> bytes:
        frame, detections = self.latest_frame()
        rendered = self._render_frame(
            frame=frame,
            device_name=device_name,
            detections=detections,
            detection_enabled=self.is_detection_enabled(device_id),
        )
        success, encoded = cv2.imencode(
            ".jpg", rendered, [cv2.IMWRITE_JPEG_QUALITY, 82]
        )
        if not success:
            fallback = self._placeholder_frame("JPEG encoding failed")
            success, encoded = cv2.imencode(
                ".jpg", fallback, [cv2.IMWRITE_JPEG_QUALITY, 82]
            )
            if not success:
                raise RuntimeError("Unable to encode frame as JPEG")
        return encoded.tobytes()

    def _publish_frame(
        self,
        frame: np.ndarray,
        detections: list[tuple[int, int, int, int, float]],
        connected: bool,
    ):
        with self._condition:
            self._frame = frame.copy()
            self._detections = list(detections)
            self._connected = connected
            self._version += 1
            self._condition.notify_all()

    def _capture_loop(self):
        last_detection_at = 0.0
        last_detections: list[tuple[int, int, int, int, float]] = []

        while not self._stop_event.is_set():
            capture = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
            capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            if not capture.isOpened():
                self._publish_frame(
                    self._placeholder_frame("Unable to open RTSP stream"),
                    [],
                    connected=False,
                )
                time.sleep(1)
                continue

            while not self._stop_event.is_set():
                ok, frame = capture.read()
                if not ok or frame is None:
                    break

                if self.any_detection_enabled():
                    now = time.monotonic()
                    if now - last_detection_at >= 1 / self.detection_fps:
                        last_detections = self._detect_faces(frame)
                        last_detection_at = now
                else:
                    last_detections = []

                self._publish_frame(frame, last_detections, connected=True)

            capture.release()
            self._publish_frame(
                self._placeholder_frame("RTSP stream disconnected, retrying"),
                [],
                connected=False,
            )
            time.sleep(1)

    def _detect_faces(
        self, frame: np.ndarray
    ) -> list[tuple[int, int, int, int, float]]:
        model = self._get_model()
        results = model.predict(
            frame, imgsz=640, conf=0.35, verbose=False, device="cpu"
        )
        detections: list[tuple[int, int, int, int, float]] = []
        for result in results:
            if result.boxes is None:
                continue
            for box in result.boxes:
                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int).tolist()
                confidence = float(box.conf[0].cpu().item())
                detections.append((x1, y1, x2, y2, confidence))
        return detections

    def _get_model(self) -> YOLO:
        with self._model_lock:
            if self._model is None:
                self._ensure_model()
                self._model = YOLO(str(self.model_path))
            return self._model

    def _ensure_model(self):
        if self.model_path.exists():
            return

        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(self.model_url, self.model_path)

    def _placeholder_frame(self, message: str) -> np.ndarray:
        frame = np.full((720, 1280, 3), (18, 46, 57), dtype=np.uint8)
        self._draw_label(frame, "RTSP Camera", (28, 48), scale=1.1)
        self._draw_label(frame, message, (28, 96))
        self._draw_label(frame, self.rtsp_url, (28, 144), color=(190, 225, 214))
        return frame

    def _render_frame(
        self,
        frame: np.ndarray,
        device_name: str,
        detections: list[tuple[int, int, int, int, float]],
        detection_enabled: bool,
    ) -> np.ndarray:
        rendered = frame.copy()

        if detection_enabled:
            for x1, y1, x2, y2, confidence in detections:
                center_x = int((x1 + x2) / 2)
                center_y = int((y1 + y2) / 2)
                cv2.rectangle(rendered, (x1, y1), (x2, y2), (79, 227, 194), 2)
                cv2.circle(rendered, (center_x, center_y), 6, (0, 99, 255), -1)
                cv2.putText(
                    rendered,
                    f"{confidence:.2f}",
                    (x1, max(24, y1 - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 99, 255),
                    2,
                    cv2.LINE_AA,
                )

        return rendered

    def _draw_label(
        self,
        frame: np.ndarray,
        text: str,
        origin: tuple[int, int],
        *,
        scale: float = 0.8,
        color: tuple[int, int, int] = (238, 248, 246),
    ):
        cv2.putText(
            frame,
            text,
            origin,
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            (8, 16, 20),
            5,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            text,
            origin,
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            color,
            2,
            cv2.LINE_AA,
        )
