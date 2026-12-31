"""量測同時解碼多路 720p、30 fps H.264 RTSP 的 CPU。

直接建立 CameraSource，不經 API、不寫資料庫。CPU 以 100% 代表一個核心。
15 路超過 400%，或任一路低於 27 fps 時，以非零碼結束。

    docker compose -p surv-e2e ... exec backend python scripts/bench_decode.py
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

MEASURE_SECONDS = 15
MIN_FPS = 27
MAX_CPU = 400


def main() -> int:
    from app.streaming.source import CameraSource

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="rtsp-test:8554")
    host = parser.parse_args().host

    failures = 0
    for count in (1, 8, 15):
        sources = [CameraSource(f"rtsp://{host}/cam{index}") for index in range(1, count + 1)]
        for source in sources:
            source.start()
        # OpenCV 逐一開啟串流，每路約 1.3 秒
        deadline = time.monotonic() + 45
        while not all(source.connected for source in sources):
            if time.monotonic() > deadline:
                missing = [source.label for source in sources if not source.connected]
                print(f"[FAIL] 無法連線：{', '.join(missing)}")
                return 1
            time.sleep(0.1)
        time.sleep(1)

        versions = [source.version for source in sources]
        cpu, wall = time.process_time(), time.monotonic()
        time.sleep(MEASURE_SECONDS)
        elapsed = time.monotonic() - wall
        cpu_percent = (time.process_time() - cpu) / elapsed * 100
        fps = [(source.version - before) / elapsed for source, before in zip(sources, versions, strict=True)]
        for source in sources:
            source.signal_stop()
        for source in sources:
            source.join(6)

        ok = min(fps) >= MIN_FPS and cpu_percent <= MAX_CPU
        failures += not ok
        print(
            f"[{'PASS' if ok else 'FAIL'}] {count:2} 路　CPU {cpu_percent:.0f}%　"
            f"最慢 {min(fps):.1f} fps　平均 {sum(fps) / count:.1f} fps",
            flush=True,
        )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
