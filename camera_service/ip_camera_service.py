import io
import os
import subprocess
import threading
import time
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar

from PIL import Image, ImageDraw, ImageFont


FFMPEG_CANDIDATES = [
    "ffmpeg",
    r"C:\ffmpeg-2025-08-20-git-4d7c609be3-full_build\bin\ffmpeg.exe",
]
CAMERA_PORT = 9101
DEFAULT_RTSP_URL = "rtsp://localhost:554/live"
RTSP_URL = os.getenv("IP_CAMERA_RTSP_URL", DEFAULT_RTSP_URL)
DEFAULT_OUTPUT_FPS = 30


def resolve_output_fps() -> str:
    raw_value = os.getenv("IP_CAMERA_OUTPUT_FPS", str(DEFAULT_OUTPUT_FPS))
    try:
        fps = max(1, int(raw_value))
    except ValueError:
        fps = DEFAULT_OUTPUT_FPS
    return str(fps)


OUTPUT_FPS = resolve_output_fps()


@dataclass(frozen=True)
class CameraEndpoint:
    name: str
    ip: str


CAMERAS: list[CameraEndpoint] = [
    CameraEndpoint(name="North Lobby Camera", ip="127.0.0.11"),
    CameraEndpoint(name="Parking Entrance Camera", ip="127.0.0.25"),
]


class FrameStore:
    def __init__(self):
        self._frame = self._make_placeholder("Waiting for RTSP stream")
        self._version = 0
        self._lock = threading.Lock()
        self._condition = threading.Condition(self._lock)

    def _make_placeholder(self, message: str) -> bytes:
        image = Image.new("RGB", (960, 540), "#14333b")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default()
        lines = [
            "Independent IP Camera Service",
            message,
            RTSP_URL,
            time.strftime("%Y-%m-%d %H:%M:%S"),
        ]
        y = 170
        for line in lines:
            draw.text((80, y), line, fill="#eef8f6", font=font)
            y += 28

        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=85)
        return buffer.getvalue()

    def update(self, frame_bytes: bytes):
        with self._condition:
            self._frame = frame_bytes
            self._version += 1
            self._condition.notify_all()

    def current(self) -> tuple[bytes, int]:
        with self._lock:
            return self._frame, self._version

    def wait_next(self, version: int, timeout: float = 3.0) -> tuple[bytes, int]:
        with self._condition:
            self._condition.wait_for(lambda: self._version > version, timeout=timeout)
            return self._frame, self._version

    def placeholder(self, message: str):
        self.update(self._make_placeholder(message))


FRAME_STORE = FrameStore()


def resolve_ffmpeg() -> str | None:
    for candidate in FFMPEG_CANDIDATES:
        try:
            completed = subprocess.run(
                [candidate, "-version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=5,
            )
            if completed.returncode == 0:
                return candidate
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def frame_capture_worker():
    ffmpeg_path = resolve_ffmpeg()
    if not ffmpeg_path:
        FRAME_STORE.placeholder("ffmpeg not found")
        return

    command = [
        ffmpeg_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-fflags",
        "nobuffer",
        "-flags",
        "low_delay",
        "-rtsp_transport",
        "tcp",
        "-i",
        RTSP_URL,
        "-an",
        "-vf",
        f"fps={OUTPUT_FPS}",
        "-q:v",
        "5",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "pipe:1",
    ]

    while True:
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
            )
        except OSError:
            FRAME_STORE.placeholder("Unable to start ffmpeg RTSP reader")
            return

        buffer = b""
        try:
            while True:
                chunk = process.stdout.read(4096) if process.stdout else b""
                if not chunk:
                    break
                buffer += chunk

                while True:
                    start = buffer.find(b"\xff\xd8")
                    end = buffer.find(b"\xff\xd9", start + 2)
                    if start == -1 or end == -1:
                        if len(buffer) > 2_000_000:
                            buffer = buffer[-200_000:]
                        break

                    frame = buffer[start : end + 2]
                    buffer = buffer[end + 2 :]
                    FRAME_STORE.update(frame)
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=3)

        FRAME_STORE.placeholder("RTSP stream disconnected, reconnecting")
        time.sleep(1)


def decorate_frame(base_frame: bytes, camera: CameraEndpoint) -> bytes:
    try:
        image = Image.open(io.BytesIO(base_frame)).convert("RGB")
    except Exception:
        image = Image.new("RGB", (960, 540), "#14333b")

    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    overlay_lines = [
        camera.name,
        f"IP: {camera.ip}",
        f"RTSP: {RTSP_URL}",
        time.strftime("%Y-%m-%d %H:%M:%S"),
    ]

    y = 20
    for line in overlay_lines:
        draw.rounded_rectangle((16, y - 4, 540, y + 20), radius=10, fill=(10, 25, 30))
        draw.text((28, y), line, fill="#eef8f6", font=font)
        y += 28

    output = io.BytesIO()
    image.save(output, format="JPEG", quality=85)
    return output.getvalue()


class IPCameraHandler(BaseHTTPRequestHandler):
    camera: ClassVar[CameraEndpoint]

    def do_GET(self):
        if self.path in {"/", "/index.html"}:
            body = (
                f"<html><body><h1>{self.camera.name}</h1>"
                f"<p>IP: {self.camera.ip}</p>"
                f"<p>RTSP source: {RTSP_URL}</p>"
                f"<ul><li><a href='/video.mjpg'>video.mjpg</a></li>"
                f"<li><a href='/snapshot.jpg'>snapshot.jpg</a></li>"
                f"<li><a href='/health'>health</a></li></ul></body></html>"
            ).encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == "/health":
            body = b'{"status":"ok"}'
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == "/snapshot.jpg":
            frame, _ = FRAME_STORE.current()
            payload = decorate_frame(frame, self.camera)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        if self.path == "/video.mjpg":
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.end_headers()
            version = -1
            while True:
                frame, version = FRAME_STORE.wait_next(version)
                payload = decorate_frame(frame, self.camera)
                try:
                    self.wfile.write(b"--frame\r\n")
                    self.wfile.write(b"Content-Type: image/jpeg\r\n")
                    self.wfile.write(f"Content-Length: {len(payload)}\r\n\r\n".encode())
                    self.wfile.write(payload)
                    self.wfile.write(b"\r\n")
                except (BrokenPipeError, ConnectionResetError):
                    break
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def log_message(self, *_):
        return


def make_handler(camera: CameraEndpoint):
    class CameraSpecificHandler(IPCameraHandler):
        pass

    CameraSpecificHandler.camera = camera
    return CameraSpecificHandler


def start_server(camera: CameraEndpoint):
    server = ThreadingHTTPServer((camera.ip, CAMERA_PORT), make_handler(camera))
    print(f"{camera.name} serving on http://{camera.ip}:{CAMERA_PORT}")
    server.serve_forever()


def main():
    capture_thread = threading.Thread(target=frame_capture_worker, daemon=True)
    capture_thread.start()

    threads = []
    for camera in CAMERAS:
        thread = threading.Thread(target=start_server, args=(camera,), daemon=True)
        thread.start()
        threads.append(thread)

    print(
        f"Independent IP camera service started from RTSP: {RTSP_URL} at {OUTPUT_FPS} fps"
    )
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Stopping IP camera service...")


if __name__ == "__main__":
    main()
