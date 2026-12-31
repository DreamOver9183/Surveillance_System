"""拒絕其他網站透過使用者的瀏覽器送來的請求。

系統沒有登入，因此「只限本機連線」擋不住使用者自己的瀏覽器：任何網頁都能在背景對 localhost
送出請求。CORS 只限制讀取回應，不會阻止請求執行，所以要在這裡檢查。
"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# backend 是 compose 內 Agent 連線使用的主機名稱
LOCAL_NAMES = {"localhost", "backend"}


class RequestGuard:
    """以純 ASGI 實作，不經過 BaseHTTPMiddleware，避免影響 MJPEG 串流。"""

    def __init__(self, app, *, allowed_hosts: Iterable[str] = (), allowed_origins: Iterable[str] = ()):
        self.app = app
        self.names = LOCAL_NAMES | {host.lower() for host in allowed_hosts}
        self.origins = set(allowed_origins)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and (rejection := self._check(scope["method"], Headers(scope=scope))):
            await rejection(scope, receive, send)
            return
        await self.app(scope, receive, send)

    def _check(self, method: str, headers: Headers) -> JSONResponse | None:
        host = headers.get("host", "")
        if not self._known_host(host):
            message = "不接受以這個主機名稱連線。請改用 localhost 或 IP 位址，或在 ALLOWED_HOSTS 加入此名稱。"
            return JSONResponse({"detail": message}, status_code=421)
        # 瀏覽器送出跨站寫入時一定帶 Origin；Agent 等非瀏覽器用戶端沒有
        origin = headers.get("origin")
        if method in SAFE_METHODS or origin is None or origin in self.origins:
            return None
        if origin.lower() in (f"http://{host.lower()}", f"https://{host.lower()}"):
            return None
        return JSONResponse({"detail": "拒絕其他網站送來的請求。"}, status_code=403)

    def _known_host(self, host: str) -> bool:
        """惡意網域可把自己的 DNS 指到 127.0.0.1，此時 Origin 與 Host 相同，只能靠名稱分辨。"""
        try:
            name = urlsplit(f"//{host}").hostname
        except ValueError:
            return False
        if not name:
            return False
        if name in self.names:
            return True
        try:
            ipaddress.ip_address(name)  # IP 位址不經過 DNS，無法用這個手法偽裝
        except ValueError:
            return False
        return True
