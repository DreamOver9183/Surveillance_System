"""在乾淨的容器內重新轉檔 IFC，確認結果與版控中的模型一致。需要 Docker 與網路。"""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMITTED = ROOT / "frontend/public/building"
IMAGE = "python:3.11-slim"
EXPECTED_MESHES = 90

COMMAND = (
    "pip install -q --no-cache-dir --root-user-action=ignore --disable-pip-version-check"
    " -r /src/tools/requirements.txt && python /src/tools/convert_ifc.py --out-dir /out"
)


def mesh_nodes(path: Path) -> int:
    """GLB 的第一個區塊是 JSON；計算其中帶有網格的節點。"""
    data = path.read_bytes()
    length, kind = struct.unpack_from("<I4s", data, 12)
    if data[:4] != b"glTF" or kind != b"JSON":
        raise ValueError("不是有效的 GLB")
    return sum("mesh" in node for node in json.loads(data[20 : 20 + length])["nodes"])


def main() -> int:
    failures = 0

    def check(label: str, ok: bool, detail: str) -> None:
        nonlocal failures
        print(f"[{'PASS' if ok else 'FAIL'}] {label} - {detail}", flush=True)
        failures += not ok

    with tempfile.TemporaryDirectory() as out:
        command = [
            "docker", "run", "--rm",
            "-v", f"{ROOT / 'week13_smartbuilding-lab'}:/src:ro", "-v", f"{out}:/out",
            "-e", "PYTHONDONTWRITEBYTECODE=1", IMAGE, "sh", "-c", COMMAND,
        ]  # fmt: skip
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
        check("轉檔成功", result.returncode == 0, f"結束碼 {result.returncode}")
        if result.returncode != 0:
            print(result.stderr[-2000:])
            return 1

        produced, committed = (
            json.loads((folder / "metadata.json").read_text(encoding="utf-8")) for folder in (Path(out), COMMITTED)
        )
        check("metadata 與版控內容相等", produced == committed, f"{len(produced['cameras'])} 台攝影機")
        for label, folder in (("轉出的", Path(out)), ("版控中的", COMMITTED)):
            count = mesh_nodes(folder / "smart_building.glb")
            check(f"{label} GLB 有 {EXPECTED_MESHES} 個網格節點", count == EXPECTED_MESHES, f"{count} 個")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
