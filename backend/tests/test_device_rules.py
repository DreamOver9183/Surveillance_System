"""新增裝置的規則必須在三個入口都成立：REST、/mcp/、/api/mcp。"""

import json
import logging

import pytest

from .conftest import device_data

PASSWORD = "p4ssw0rd-secret"


def _rpc(client, path, method, params):
    return client.post(
        path,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        headers={"Accept": "application/json, text/event-stream"},
    )


class Entry:
    """把三個入口包成相同的介面，回傳 (是否成功, 內容文字)。"""

    def __init__(self, client, kind):
        self.client, self.kind = client, kind

    def tool(self, name, arguments):
        path = {"mcp": "/mcp/", "bridge": "/api/mcp"}[self.kind]
        response = _rpc(self.client, path, "tools/call", {"name": name, "arguments": arguments})
        assert response.status_code == 200, response.text
        result = response.json()["result"]
        return not result["isError"], result["content"][0]["text"]

    def create(self, data):
        if self.kind == "rest":
            response = self.client.post("/api/devices", json=data)
            return response.status_code == 201, response.text
        return self.tool("create_camera", data)


@pytest.fixture(params=["rest", "mcp", "bridge"])
def entry(request, client):
    return Entry(client, request.param)


@pytest.fixture(params=["mcp", "bridge"])
def tool_entry(request, client):
    return Entry(client, request.param)


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"ip_address": "999.1.1.1"}, "IP"),
        ({"ip_address": "not-an-ip"}, "IP"),
        ({"mac_address": "ZZ:1A:C2:10:00:11"}, "MAC"),
        ({"mac_address": "00:1A-C2:10-00:11"}, "MAC"),
        ({"warranty_expiry": "2020-01-01"}, "保固到期日不得早於製造日期"),
        ({"name": "   "}, "必填"),
        ({"name": "x" * 121}, "120"),
        ({"status": "broken"}, "online"),
        ({"manufacture_date": "15/01/2024"}, "YYYY-MM-DD"),
        ({"rtsp_url": "http://10.0.0.1/live"}, "rtsp://"),
        ({"rtsp_url": "file:///etc/passwd"}, "網址"),
        ({"rtsp_url": "/etc/passwd"}, "網址"),
        ({"rtsp_url": "rtsp://user:***@10.0.0.1/live"}, "遮蔽"),
        ({"rtsp_url": f"rtsp://user:{PASSWORD}/x@10.0.0.1/live"}, "百分比編碼"),
        ({"rtsp_url": f"rtsp://user:{PASSWORD}@10.0.0.1:bad/live"}, "網址"),
    ],
)
def test_invalid_input_is_rejected_without_echoing_secrets(entry, db, overrides, expected):
    ok, text = entry.create(device_data(**overrides))
    assert not ok
    assert expected in text
    assert PASSWORD not in text


def test_missing_field_error_does_not_echo_the_password(entry, caplog):
    caplog.set_level(logging.DEBUG)
    data = device_data(rtsp_url=f"rtsp://user:{PASSWORD}@10.0.0.1/live")
    del data["name"]
    ok, text = entry.create(data)
    assert not ok
    assert "name" in text and "必填" in text
    assert PASSWORD not in text
    assert PASSWORD not in caplog.text


def test_valid_input_is_normalized_and_password_masked(entry, caplog):
    caplog.set_level(logging.DEBUG)
    ok, text = entry.create(
        device_data(
            name="  Lobby  ",
            mac_address="001ac2100011",
            rtsp_url=f"rtsp://user:{PASSWORD}@10.0.0.1:554/live?channel=1",
        )
    )
    assert ok, text
    body = json.loads(text)
    device = body.get("device", body)
    assert device["name"] == "Lobby"
    assert device["mac_address"] == "00:1A:C2:10:00:11"
    assert device["rtsp_url"] == "rtsp://user:***@10.0.0.1:554/live?channel=1"
    assert PASSWORD not in text
    assert PASSWORD not in caplog.text


def test_blank_rtsp_url_means_shared_source(entry):
    ok, text = entry.create(device_data(rtsp_url="  "))
    assert ok, text
    body = json.loads(text)
    device = body.get("device", body)
    assert device["rtsp_url"] is None
    assert device["effective_rtsp_url"] == "rtsp://viewer:***@shared.example:554/live"


@pytest.mark.parametrize(
    ("field", "label"),
    [("ip_address", "IP 位址"), ("mac_address", "MAC 位址"), ("serial_number", "序號")],
)
def test_duplicate_values_get_a_readable_message(entry, add_device, field, label):
    add_device(1)
    ok, text = entry.create(device_data(2, **{field: device_data(1)[field]}))
    assert not ok
    assert f"{label}已被其他裝置使用" in text
    assert "INSERT" not in text and "psycopg" not in text


def test_same_name_is_ambiguous_and_lists_ids(tool_entry, add_device, db):
    first, second = add_device(1, name="Gate"), add_device(2, name="gate")
    for tool in ("delete_camera", "get_camera_info"):
        ok, text = tool_entry.tool(tool, {"device_name": "GATE"})
        assert not ok
        assert str(first) in text and str(second) in text


@pytest.mark.parametrize("name", ["%", "_", "\\"])
def test_like_wildcards_are_literal(tool_entry, add_device, name):
    add_device(1)
    ok, text = tool_entry.tool("delete_camera", {"device_name": name})
    assert not ok
    assert "找不到" in text


def test_exact_name_wins_over_partial_match(tool_entry, add_device):
    target = add_device(1, name="Gate")
    add_device(2, name="Gate 2")
    ok, text = tool_entry.tool("get_camera_info", {"device_name": "gate"})
    assert ok
    assert json.loads(text)["device"]["id"] == target


def test_delete_clears_detection(tool_entry, add_device, streams):
    device_id = add_device(1)
    streams.detecting.add(device_id)
    ok, _ = tool_entry.tool("delete_camera", {"device_id": device_id})
    assert ok
    assert streams.removed == [device_id] and not streams.detecting


def test_both_mcp_entries_expose_the_same_tools(client):
    names = []
    for path in ("/mcp/", "/api/mcp"):
        tools = _rpc(client, path, "tools/list", {}).json()["result"]["tools"]
        names.append({tool["name"]: tool["inputSchema"] for tool in tools})
    assert names[0] == names[1]
    assert set(names[0]) == {
        "list_camera_status",
        "get_camera_info",
        "create_camera",
        "delete_camera",
        "get_face_detection_summary",
    }


@pytest.mark.parametrize("payload", [[], [1], "text", 1, None])
def test_bridge_rejects_non_object_requests(client, payload):
    response = client.post("/api/mcp", content=json.dumps(payload))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == -32600


def test_bridge_protocol_errors(client):
    assert client.post("/api/mcp", content="{").json()["error"]["code"] == -32700
    assert _rpc(client, "/api/mcp", "nope", {}).json()["error"]["code"] == -32601
    assert _rpc(client, "/api/mcp", "tools/call", [1]).json()["error"]["code"] == -32602
    unknown = _rpc(client, "/api/mcp", "tools/call", {"name": "nope"}).json()["result"]
    assert unknown["isError"]
