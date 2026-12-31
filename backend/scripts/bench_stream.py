"""量測觀看者數量與偵測對 backend CPU 的影響（不含 RTSP 解碼）。

在自身程序內啟動真正的 app，影像來源改為 30 fps、1280x720 的記憶體影像；
觀看者在另一個程序，不計入 CPU。CPU 以 100% 代表一個核心。
任一門檻未通過時以非零碼結束。

    docker compose --profile test run --rm backend-test python scripts/bench_stream.py
"""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from datetime import date
from pathlib import Path

PORT = 8099
SOURCE_FPS = 30
MEASURE_SECONDS = 5

# 觀看者：只收資料並計算影格數
VIEWER = """
import socket, sys, threading, time
port, device, count, seconds = map(int, sys.argv[1:])
frames = [0] * count
def view(index):
    with socket.create_connection(("127.0.0.1", port), timeout=10) as conn:
        conn.sendall(f"GET /api/devices/{device}/stream HTTP/1.1\\r\\nHost: localhost\\r\\n\\r\\n".encode())
        started, tail = None, b""
        while True:
            data = conn.recv(1 << 18)
            now = time.monotonic()
            started = started or now
            if now - started >= seconds + 1:
                return
            if now - started >= 1:  # 略過剛連線的第一秒
                joined = tail + data
                frames[index] += joined.count(b"Content-Type: image/jpeg")
            tail = data[-23:]
threads = [threading.Thread(target=view, args=(i,)) for i in range(count)]
[t.start() for t in threads]; [t.join() for t in threads]
print(min(frames) / seconds)
"""


class MemoryCapture:
    """依時鐘以 30 fps 提供影格的假攝影機。"""

    def __init__(self, frames):
        self.frames, self.index, self.started = frames, 0, time.perf_counter()

    def isOpened(self):
        return True

    def release(self): ...

    def read(self):
        self.index += 1
        delay = self.started + self.index / SOURCE_FPS - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        return True, self.frames[self.index % len(self.frames)].copy()


def main() -> int:
    import cv2
    import numpy as np
    import ultralytics
    import uvicorn
    from sqlalchemy import delete

    from app.config import Settings
    from app.database import SessionLocal, engine
    from app.main import create_app
    from app.migrate import upgrade
    from app.models import Device
    from app.streaming import StreamManager
    from app.streaming.source import CameraSource

    if not engine.url.database.endswith("_test"):
        print("為避免動到正式資料，只能在 *_test 資料庫執行", file=sys.stderr)
        return 2

    photo = cv2.imread(str(Path(ultralytics.__file__).parent / "assets" / "zidane.jpg"))
    photo = cv2.resize(photo, (1280, 720))
    frames = [np.roll(photo, shift * 4, axis=1) for shift in range(30)]

    upgrade(engine)
    with SessionLocal() as db:
        db.execute(delete(Device))
        device = Device(
            name="bench", status="online", location="-", ip_address="10.9.9.9", mac_address="-",
            serial_number="-", model="-", manufacturer="-",
            manufacture_date=date(2024, 1, 1), warranty_expiry=date(2030, 1, 1),
        )  # fmt: skip
        db.add(device)
        db.commit()
        device_id = device.id

    settings = Settings(camera_rtsp_url="rtsp://memory/live", camera_stream_fps=SOURCE_FPS)
    sources: list[CameraSource] = []

    def create_source(url):
        sources.append(CameraSource(url, open_capture=lambda _url: MemoryCapture(frames)))
        return sources[-1]

    streams = StreamManager(settings, source_factory=create_source)
    server = uvicorn.Server(
        uvicorn.Config(create_app(settings, streams), port=PORT, log_level="warning", timeout_graceful_shutdown=1)
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not (server.started and sources and sources[0].connected):
        time.sleep(0.05)

    failures = 0

    def measure(viewers: int, detecting: bool, max_cpu: float | None, min_view: float, min_capture: float):
        nonlocal failures
        command = [sys.executable, "-c", VIEWER, *map(str, (PORT, device_id, viewers, MEASURE_SECONDS))]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, text=True) if viewers else None
        time.sleep(1.5)
        cpu, wall, version = time.process_time(), time.monotonic(), sources[0].version
        time.sleep(MEASURE_SECONDS - 1)
        elapsed = time.monotonic() - wall
        cpu_percent = (time.process_time() - cpu) / elapsed * 100
        capture_fps = (sources[0].version - version) / elapsed
        view_fps = float(process.communicate()[0]) if process else None
        ok = (
            (max_cpu is None or cpu_percent <= max_cpu)
            and capture_fps >= min_capture
            and (view_fps is None or view_fps >= min_view)
        )
        failures += not ok
        shown = "-" if view_fps is None else f"{view_fps:.1f}"
        print(
            f"[{'PASS' if ok else 'FAIL'}] 觀看者 {viewers}　偵測 {'開' if detecting else '關'}　"
            f"CPU {cpu_percent:.0f}%　擷取 {capture_fps:.1f} fps　最慢的觀看者 {shown} fps",
            flush=True,
        )

    for viewers in (0, 1, 4):
        measure(viewers, False, None, 28, 29)
    measure(8, False, 45, 28, 29)

    streams.set_detection_enabled(device_id, True)
    deadline = time.monotonic() + 60
    while streams.status(device_id).detector_status != "running":
        status = streams.status(device_id)
        if status.detector_status == "error" or time.monotonic() > deadline:
            print(f"[FAIL] 偵測無法啟動：{status.detector_error}")
            return 1
        time.sleep(0.2)
    time.sleep(1)
    measure(1, True, 220, 28, 29)

    server.should_exit = True
    thread.join(10)
    with SessionLocal() as db:
        db.execute(delete(Device))
        db.commit()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
