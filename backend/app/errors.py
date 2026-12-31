"""裝置操作的錯誤。REST 與 MCP 各自轉成對應的回應格式。"""

from collections.abc import Iterable
from typing import Any

from pydantic import ValidationError


class DeviceError(Exception):
    """訊息可直接顯示給使用者。"""


class DeviceNotFound(DeviceError):
    pass


class AmbiguousDevice(DeviceError):
    pass


class DuplicateDevice(DeviceError):
    pass


class DeviceUnavailable(DeviceError):
    """裝置目前的狀態不允許這個操作。"""


class InvalidDevice(DeviceError):
    """errors 為 (欄位, 訊息)；跨欄位的錯誤其欄位為 None。"""

    def __init__(self, errors: list[tuple[str | None, str]]):
        self.errors = errors
        super().__init__("；".join(f"{field}：{msg}" if field else msg for field, msg in errors))


_MESSAGES = {
    "missing": "此欄位必填",
    "string_type": "必須是文字",
    "int_parsing": "必須是整數",
    "bool_parsing": "必須是 true 或 false",
    "date_parsing": "日期格式必須是 YYYY-MM-DD",
    "date_from_datetime_parsing": "日期格式必須是 YYYY-MM-DD",
    "date_type": "日期格式必須是 YYYY-MM-DD",
    "json_invalid": "內容不是有效的 JSON",
}


def describe_pydantic_errors(errors: Iterable[Any]) -> list[dict[str, Any]]:
    """只保留位置、訊息與類型。

    pydantic 預設會附上 input（使用者送來的原始值），其中可能含有 RTSP 密碼。
    """
    result = []
    for error in errors:
        kind = error["type"]
        if kind == "literal_error":
            message = f"只接受 {error.get('ctx', {}).get('expected', '')}"
        else:
            message = _MESSAGES.get(kind, error["msg"])
        result.append({"loc": list(error["loc"]), "msg": message, "type": kind})
    return result


def summarize_validation_error(exc: ValidationError) -> str:
    return "；".join(
        f"{'.'.join(str(part) for part in item['loc'])}：{item['msg']}"
        for item in describe_pydantic_errors(exc.errors())
    )
