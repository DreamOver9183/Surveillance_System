"""在主機上檢查執行中的隔離環境（surv-e2e）。只用標準函式庫，任一項失敗即以非零碼結束。

    python scripts/verify_stack.py --project surv-e2e
"""

from __future__ import annotations

import argparse
import http.client
import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
COLORS = dict(line.split() for line in (ROOT / "e2e/rtsp/colors.txt").read_text().splitlines())

# 在 backend 容器內執行：經 API 取快照並印出中央像素（R G B）
READ_CENTER = """
import sys, urllib.request, cv2, numpy as np
data = urllib.request.urlopen(f"http://127.0.0.1:8000/api/devices/{sys.argv[1]}/snapshot").read()
image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
print(*image[image.shape[0] // 2, image.shape[1] // 2][::-1])
"""


class Stack:
    def __init__(self, project: str):
        self.compose = [
            "docker", "compose", "-p", project,
            "-f", "docker-compose.yml", "-f", "docker-compose.e2e.yml", "--profile", "agent",
        ]  # fmt: skip
        self.failures: list[str] = []
        # 不用 localhost：Windows 會先試 ::1，每次連線多等約 2 秒
        self.api = "http://127.0.0.1:18000"
        self.web = "http://127.0.0.1:13000"

    def run(self, *args: str, compose: bool = True) -> str:
        command = [*self.compose, *args] if compose else list(args)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        if result.returncode != 0:
            raise RuntimeError(f"{' '.join(args)[:80]}：{result.stderr.strip()[-400:]}")
        return result.stdout

    def python(self, service: str, code: str, *args: str) -> str:
        return self.run("exec", "-T", service, "python", "-c", code, *args)

    def request(self, method: str, url: str, body=None, headers=None):
        """回傳 (狀態碼, 標頭, 內容)；4xx、5xx 不拋例外。"""
        request = urllib.request.Request(
            url,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers, error.read()

    def check(self, label: str, test) -> None:
        """test 回傳 (是否通過, 說明)；拋例外視為失敗。"""
        try:
            ok, detail = test()
        except Exception as error:
            ok, detail = False, f"{type(error).__name__}: {error}"
        print(f"[{'PASS' if ok else 'FAIL'}] {label} - {detail}", flush=True)
        if not ok:
            self.failures.append(label)


def camera(index: int) -> dict:
    return {
        "name": f"verify-cam{index}", "status": "online", "location": "verify",
        "ip_address": f"10.250.0.{index}", "mac_address": f"02:00:00:00:FE:{index:02X}",
        "serial_number": f"VERIFY-{index}", "model": "-", "manufacturer": "-",
        "manufacture_date": "2024-01-01", "warranty_expiry": "2030-01-01",
        "rtsp_url": f"rtsp://rtsp-test:8554/cam{index}",
    }  # fmt: skip


def detect_faces(stack: Stack, created: dict[int, int]):
    """首次執行需要連網下載模型。"""
    for device_id in created.values():
        stack.request("PUT", f"{stack.api}/api/devices/{device_id}/face-detection", {"enabled": True})
    found = {}
    for _ in range(60):
        _, _, body = stack.request("GET", f"{stack.api}/api/ai/camera-summary")
        by_id = {device["id"]: device for device in json.loads(body)["devices"]}
        found = {f"cam{i}": (by_id[d]["detector_status"], by_id[d]["face_count"]) for i, d in created.items()}
        if any(status == "error" for status, _ in found.values()):
            break
        if (found["cam1"][1] or 0) >= 1 and found["cam2"][1] == 0:
            return True, str(found)
        time.sleep(0.5)
    return False, str(found)


def check_sources(stack: Stack) -> None:
    """每台裝置各自使用自己的 RTSP 來源。"""
    created: dict[int, int] = {}
    try:
        for index in (1, 2):
            status, _, body = stack.request("POST", f"{stack.api}/api/devices", camera(index))
            if status != 201:
                raise RuntimeError(f"無法建立測試裝置：{status} {body.decode()}")
            created[index] = json.loads(body)["id"]

        for index, device_id in created.items():

            def center(index=index, device_id=device_id):
                expected = bytes.fromhex(COLORS[str(index)])
                actual: list[int] = []
                for _ in range(20):
                    actual = [int(value) for value in stack.python("backend", READ_CENTER, str(device_id)).split()]
                    if all(abs(a - b) <= 25 for a, b in zip(actual, expected, strict=True)):
                        return True, f"RGB {actual}"
                    time.sleep(0.5)
                return False, f"RGB {actual}，預期接近 {list(expected)}"

            stack.check(f"cam{index} 的快照是自己的畫面", center)

        stack.check("真實模型只在有人臉的 cam1 偵測到人臉", lambda: detect_faces(stack, created))
    finally:
        for device_id in created.values():
            stack.request("DELETE", f"{stack.api}/api/devices/{device_id}")


def check_graceful_stop(stack: Stack) -> None:
    """有人在看串流時，停止服務仍須在時限內正常結束。"""

    def stop():
        _, _, body = stack.request("GET", f"{stack.api}/api/devices")
        device = next(item for item in json.loads(body) if item["status"] == "online")
        watching = threading.Event()

        def watch():
            try:
                with urllib.request.urlopen(f"{stack.api}/api/devices/{device['id']}/stream", timeout=10) as feed:
                    while feed.read(4096):
                        watching.set()
            except (OSError, http.client.HTTPException):
                pass  # 伺服器停止時連線會中斷

        threading.Thread(target=watch, daemon=True).start()
        if not watching.wait(10):
            return False, "收不到 MJPEG"
        container = stack.run("ps", "-q", "backend").strip()
        try:
            started = time.monotonic()
            stack.run("stop", "backend")
            elapsed = time.monotonic() - started
            code = int(stack.run("docker", "inspect", "-f", "{{.State.ExitCode}}", container, compose=False))
        finally:
            stack.run("up", "-d", "--wait", "--no-build", "backend")
        return elapsed <= 8 and code != 137, f"{elapsed:.1f} 秒，結束碼 {code}"

    stack.check("觀看中停止 backend：8 秒內且未被強制終止", stop)


# 在 agent 容器內執行，經 compose 網路連到 backend
MCP_INITIALIZE = """
import json, sys, urllib.error, urllib.request
body = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
    "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "verify", "version": "1"}}}
request = urllib.request.Request("http://backend:8000/mcp/", json.dumps(body).encode(), {
    "Content-Type": "application/json", "Accept": "application/json, text/event-stream", "Host": sys.argv[1]})
try:
    print(urllib.request.urlopen(request, timeout=10).status)
except urllib.error.HTTPError as error:
    print(error.code)
"""

AGENT_TOOLS = """
import asyncio, json
from camera_agent.agent import camera_mcp_toolset as toolset

async def main():
    tools = {tool.name: tool for tool in await toolset.get_tools()}
    session = await toolset._mcp_session_manager.create_session()
    result = await session.call_tool("list_camera_status", {})
    data = json.loads(result.content[0].text)
    print(json.dumps({"tools": sorted(tools), "devices": len(data["devices"])}))
    await toolset.close()

asyncio.run(main())
"""

EXPECTED_TOOLS = [
    "create_camera", "delete_camera", "get_camera_info", "get_face_detection_summary", "list_camera_status",
]  # fmt: skip


def published_ports(stack: Stack, files: list[str]) -> list[str]:
    output = stack.run("docker", "compose", *files, "--profile", "agent", "config", "--format", "json", compose=False)
    return [
        f"{name}={port.get('host_ip', '0.0.0.0')}:{port['published']}"
        for name, service in json.loads(output)["services"].items()
        for port in service.get("ports", [])
        if "published" in port
    ]


def check_access(stack: Stack) -> None:
    """只有本機連得進來，且瀏覽器只需要同源的 /api。"""
    main_file = ["-f", "docker-compose.yml"]
    for label, files in (("正式", main_file), ("測試", [*main_file, "-f", "docker-compose.e2e.yml"])):

        def local_only(files=files):
            ports = published_ports(stack, files)
            return len(ports) == 3 and all("=127.0.0.1:" in port for port in ports), ", ".join(ports)

        stack.check(f"{label}環境的 port 都只綁 127.0.0.1", local_only)

    def running():
        names = stack.run("ps", "--format", "json").splitlines()
        bound = [p for line in names for p in json.loads(line)["Publishers"] or [] if p["PublishedPort"]]
        return bound and all(p["URL"] == "127.0.0.1" for p in bound), f"{len(bound)} 個對外 port"

    stack.check("執行中的容器都只綁 127.0.0.1", running)

    def rest():
        status, _, body = stack.request("GET", f"{stack.web}/api/devices")
        return status == 200 and len(json.loads(body)) > 0, f"HTTP {status}"

    stack.check("nginx 代理 REST", rest)

    def mjpeg():
        # online 只代表管理狀態；連不上的攝影機每秒只有一張佔位圖，不能用來量
        give_up = time.monotonic() + 20
        while True:
            _, _, body = stack.request("GET", f"{stack.web}/api/ai/camera-summary")
            device = next((item for item in json.loads(body)["devices"] if item["connected"]), None)
            if device:
                break
            if time.monotonic() > give_up:
                return False, "沒有任何攝影機連線成功"
            time.sleep(0.5)
        frames, deadline = 0, time.monotonic() + 3
        with urllib.request.urlopen(f"{stack.web}/api/devices/{device['id']}/stream", timeout=3) as feed:
            while time.monotonic() < deadline:
                frames += feed.read1(65536).count(b"Content-Type: image/jpeg")
        return frames >= 75, f"3 秒內 {frames} 個影格"

    stack.check("nginx 代理 MJPEG 不緩衝", mjpeg)

    def cors():
        header = "Access-Control-Allow-Origin"
        _, allowed, _ = stack.request("GET", f"{stack.api}/api/devices", headers={"Origin": "http://localhost:5173"})
        _, denied, _ = stack.request("GET", f"{stack.api}/api/devices", headers={"Origin": "http://evil.example"})
        return allowed[header] == "http://localhost:5173" and denied[header] is None, f"未允許的來源：{denied[header]}"

    stack.check("CORS 只允許 Vite 開發伺服器", cors)

    def cross_site():
        """模擬惡意網頁：text/plain 不會先發預檢請求，瀏覽器會直接送出。"""
        call = {"name": "delete_camera", "arguments": {"device_id": 0}}
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": call}
        host = urlsplit(stack.web).netloc
        cases = {
            "其他網站": ({"Origin": "https://evil.example"}, 403),
            "DNS rebinding": ({"Origin": "http://evil.example", "Host": "evil.example"}, 421),
            "本系統": ({"Origin": f"http://{host}"}, 200),
        }
        actual = {}
        for label, (headers, _) in cases.items():
            headers = {"Content-Type": "text/plain", **headers}
            actual[label] = stack.request("POST", f"{stack.web}/api/mcp", headers=headers, body=body)[0]
        return actual == {label: expected for label, (_, expected) in cases.items()}, str(actual)

    stack.check("拒絕其他網站送來的寫入請求", cross_site)


def check_agent(stack: Stack) -> None:
    for host, expected in (("backend:8000", 200), ("evil.example", 421)):

        def initialize(host=host, expected=expected):
            status = int(stack.python("agent", MCP_INITIALIZE, host))
            return status == expected, f"HTTP {status}"

        stack.check(f"MCP initialize，Host 為 {host}", initialize)

    def tools():
        result = json.loads(stack.python("agent", AGENT_TOOLS).strip().splitlines()[-1])
        return result["tools"] == EXPECTED_TOOLS and result["devices"] > 0, str(result)

    stack.check("Agent 用 McpToolset 列出並呼叫工具", tools)

    def cross_site():
        host = stack.run("port", "agent", "8501").strip()
        cases = {
            "其他網站": ({"Origin": "https://evil.example"}, 403),
            "DNS rebinding": ({"Origin": "http://evil.example", "Host": "evil.example"}, 403),
            "自己的介面": ({"Origin": f"http://{host}"}, 200),
        }
        url = f"http://{host}/apps/camera_agent/users/verify/sessions"
        actual = {label: stack.request("POST", url, body={}, headers=h)[0] for label, (h, _) in cases.items()}
        return actual == {label: expected for label, (_, expected) in cases.items()}, str(actual)

    stack.check("Agent 拒絕其他網站送來的請求", cross_site)

    def no_env_file():
        found = stack.run("exec", "-T", "agent", "find", "/", "-xdev", "-name", ".env", "-type", "f").split()
        return not found, "找不到 .env" if not found else str(found)

    stack.check("Agent 映像不含 .env", no_env_file)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="surv-e2e")
    stack = Stack(parser.parse_args().project)

    check_access(stack)
    check_agent(stack)
    check_sources(stack)
    check_graceful_stop(stack)

    print(f"\n{len(stack.failures)} 項失敗" if stack.failures else "\n全部通過")
    return 1 if stack.failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
