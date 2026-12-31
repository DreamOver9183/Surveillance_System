"""檢查 git 沒有追蹤建置產物，且測試 RTSP 伺服器的影像規格正確。只用標準函式庫。"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN = re.compile(r"(^|/)(node_modules|\.venv|dist|__pycache__|test-results)/|\.tsbuildinfo$")
MAX_TRACKED_FILES = 150


def run(*args: str) -> str:
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(args)}\n{result.stderr.strip()}")
    return result.stdout


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="surv-e2e")
    project = parser.parse_args().project
    failures: list[str] = []

    def check(label: str, ok: bool, detail: str = "") -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}{f' - {detail}' if detail else ''}")
        if not ok:
            failures.append(label)

    files = run("git", "ls-files").splitlines()
    bad = [name for name in files if FORBIDDEN.search(name)]
    check(f"追蹤檔案少於 {MAX_TRACKED_FILES}", len(files) < MAX_TRACKED_FILES, f"{len(files)} 個")
    check("沒有追蹤建置產物", not bad, ", ".join(bad[:3]))

    compose = ["docker", "compose", "-p", project, "-f", "docker-compose.yml", "-f", "docker-compose.e2e.yml"]
    for camera in ("cam1", "cam2", "cam15"):
        try:
            output = run(
                *compose, "exec", "-T", "rtsp-test",
                "ffprobe", "-v", "error", "-rtsp_transport", "tcp", "-select_streams", "v:0",
                "-show_entries", "stream=codec_name,width,height,r_frame_rate", "-of", "json",
                f"rtsp://localhost:8554/{camera}",
            )
            stream = json.loads(output)["streams"][0]
            actual = (stream["codec_name"], stream["width"], stream["height"], stream["r_frame_rate"])
            check(f"{camera} 為 720p30 H.264", actual == ("h264", 1280, 720, "30/1"), str(actual))
        except (RuntimeError, KeyError, IndexError, ValueError) as error:
            check(f"{camera} 可讀取", False, str(error))

    print(f"\n{len(failures)} 項失敗" if failures else "\n全部通過")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
