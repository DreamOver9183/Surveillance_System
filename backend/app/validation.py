"""寫入裝置時的規則，REST 與 MCP 共用。

規則不放在 pydantic schema，因為更新時只檢查「與現值不同」的欄位，
讓規則上線前就存在的不合規資料仍可修改其他欄位。
"""

from __future__ import annotations

import ipaddress
import re
from typing import Any

from .errors import InvalidDevice
from .rtsp import check_rtsp_url, normalize_rtsp_url

MAX_LENGTHS = {
    "name": 120,
    "location": 255,
    "ip_address": 45,
    "mac_address": 32,
    "serial_number": 80,
    "model": 120,
    "manufacturer": 120,
    "rtsp_url": 512,
    "bim_global_id": 64,
}
NULLABLE = {"rtsp_url", "bim_global_id"}


def normalize(values: dict[str, Any]) -> dict[str, Any]:
    """去除前後空白，並把可為空欄位的空字串轉成 None。"""
    result = {}
    for field, value in values.items():
        if isinstance(value, str):
            value = value.strip()
            if not value and field in NULLABLE:
                value = None
        result[field] = value
    return result


def validate_changes(changes: dict[str, Any], current: dict[str, Any] | None = None) -> dict[str, Any]:
    """檢查有變動的欄位並回傳正規化後的值；不合規時拋 InvalidDevice。"""
    result = dict(changes)
    errors: list[tuple[str | None, str]] = []

    for field, value in changes.items():
        if field not in MAX_LENGTHS or value is None:
            continue
        if not value:
            errors.append((field, "此欄位必填"))
        elif len(value) > MAX_LENGTHS[field]:
            errors.append((field, f"最多 {MAX_LENGTHS[field]} 個字元"))
        elif field == "ip_address":
            try:
                result[field] = str(ipaddress.ip_address(value))
            except ValueError:
                errors.append((field, "不是有效的 IP 位址，例如 192.168.1.10"))
        elif field == "mac_address":
            digits = re.sub(r"[:\-]", "", value)
            if re.fullmatch(r"(?i)([0-9a-f]{2}([:-]))([0-9a-f]{2}\2){4}[0-9a-f]{2}|[0-9a-f]{12}", value):
                result[field] = ":".join(digits[i : i + 2] for i in range(0, 12, 2)).upper()
            else:
                errors.append((field, "不是有效的 MAC 位址，例如 00:1A:C2:10:00:11"))
        elif field == "rtsp_url":
            if message := check_rtsp_url(value):
                errors.append((field, message))
            else:
                result[field] = normalize_rtsp_url(value)

    if changes.keys() & {"manufacture_date", "warranty_expiry"}:
        merged = {**(current or {}), **changes}
        if merged["warranty_expiry"] < merged["manufacture_date"]:
            errors.append((None, "保固到期日不得早於製造日期"))

    if errors:
        raise InvalidDevice(errors)
    return result
