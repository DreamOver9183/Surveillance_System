"""RTSP 網址的檢查與密碼遮蔽。"""

import re
from urllib.parse import urlsplit

MASK = "***"

# 有些攝影機把帳密放在路徑或查詢字串，例如 /user=admin&password=1234&channel=1
_SECRET_PARAM = re.compile(r"(?i)(password|passwd|pass|pwd|token|secret)=[^&/;?#\s]*")


def _split(url: str):
    parts = urlsplit(url)
    _ = parts.port  # 連接埠不合法時拋 ValueError
    if not parts.scheme or not parts.hostname:
        raise ValueError("缺少通訊協定或主機")
    if "@" in url.split(parts.netloc, 1)[1]:
        # 密碼含有未編碼的 / 時，@ 會落在主機之後，此時無法可靠地切出密碼
        raise ValueError("帳號或密碼含有未編碼的特殊字元")
    return parts


def mask_rtsp_url(url: str | None) -> str | None:
    """把密碼換成 ***；無法可靠解析時整段遮蔽。"""
    if not url:
        return None
    try:
        parts = _split(url)
    except ValueError:
        return MASK
    userinfo, at, host = parts.netloc.rpartition("@")
    if ":" in userinfo:
        userinfo = f"{userinfo.split(':', 1)[0]}:{MASK}"
    masked = parts._replace(netloc=f"{userinfo}{at}{host}").geturl()
    return _SECRET_PARAM.sub(rf"\1={MASK}", masked)


def normalize_rtsp_url(url: str) -> str:
    """通訊協定改為小寫；FFmpeg 不認得 RTSP://。"""
    scheme, separator, rest = url.partition("://")
    return f"{scheme.lower()}{separator}{rest}"


def check_rtsp_url(url: str) -> str | None:
    """回傳錯誤訊息；合法時回傳 None。訊息不得包含網址內容。"""
    if MASK in url:
        return "這是遮蔽後的網址，請輸入完整網址；不修改時請省略此欄位"
    if re.search(r"[\s\x00-\x1f]", url):
        return "網址不可包含空白或控制字元"
    try:
        parts = _split(url)
    except ValueError:
        return "網址格式不正確；帳號或密碼中的特殊字元請用百分比編碼（例如 @ 寫成 %40）"
    if parts.scheme.lower() not in ("rtsp", "rtsps"):
        return "只接受 rtsp:// 或 rtsps:// 開頭的網址"
    return None
