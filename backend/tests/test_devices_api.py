import json
import threading

import pytest

from .conftest import device_data

URL = "rtsp://user:pw-123@10.0.0.9/live"


def test_crud_roundtrip(client):
    created = client.post("/api/devices", json=device_data())
    assert created.status_code == 201
    device_id = created.json()["id"]
    assert client.get(f"/api/devices/{device_id}").json() == created.json()
    updated = client.put(f"/api/devices/{device_id}", json=device_data(name="Renamed"))
    assert updated.json()["name"] == "Renamed"
    assert client.delete(f"/api/devices/{device_id}").status_code == 204
    assert client.get(f"/api/devices/{device_id}").status_code == 404
    assert client.get("/api/devices").json() == []


def test_validation_errors_point_at_the_field(client):
    response = client.post("/api/devices", json=device_data(ip_address="x", rtsp_url="http://a"))
    assert response.status_code == 422
    assert {tuple(item["loc"]) for item in response.json()["detail"]} == {
        ("body", "ip_address"),
        ("body", "rtsp_url"),
    }
    cross_field = client.post("/api/devices", json=device_data(warranty_expiry="2020-01-01"))
    assert cross_field.json()["detail"][0]["loc"] == ["body"]


def test_duplicate_keeps_the_400_string_contract(client, add_device):
    add_device(1)
    response = client.post("/api/devices", json=device_data(2, ip_address="10.0.0.1"))
    assert response.status_code == 400
    assert isinstance(response.json()["detail"], str)


@pytest.mark.parametrize("field", ["rtsp_url", "bim_global_id"])
def test_put_omitted_keeps_and_null_clears(client, add_device, db, field):
    from app.models import Device

    value = URL if field == "rtsp_url" else "2O2Fr$t4X7Zf8NOew3FLOH"
    device_id = add_device(1, **{field: value})

    def stored():
        db.expire_all()
        return getattr(db.get(Device, device_id), field)

    assert client.put(f"/api/devices/{device_id}", json=device_data(name="New")).status_code == 200
    assert stored() == value
    assert client.put(f"/api/devices/{device_id}", json=device_data(**{field: None})).status_code == 200
    assert stored() is None


def test_put_rejects_the_masked_url(client, add_device):
    device_id = add_device(1, rtsp_url=URL)
    masked = client.get(f"/api/devices/{device_id}").json()["rtsp_url"]
    assert masked == "rtsp://user:***@10.0.0.9/live"
    response = client.put(f"/api/devices/{device_id}", json=device_data(rtsp_url=masked))
    assert response.status_code == 422


def test_one_bim_object_links_to_one_device(client, add_device):
    add_device(1, bim_global_id="GUID")
    device_id = add_device(2)
    response = client.put(f"/api/devices/{device_id}", json=device_data(2, bim_global_id="GUID"))
    assert response.status_code == 400
    assert "3D 對應" in response.json()["detail"]


def test_existing_invalid_device_can_still_change_other_fields(client, add_device):
    legacy = {"ip_address": "999.1.1.1", "mac_address": "legacy-mac-01", "warranty_expiry": "2020-01-01"}
    device_id = add_device(1, **legacy)
    assert client.get("/api/devices").status_code == 200
    renamed = client.put(f"/api/devices/{device_id}", json=device_data(name="Renamed", **legacy))
    assert renamed.status_code == 200, renamed.text
    changed = client.put(
        f"/api/devices/{device_id}", json=device_data(**{**legacy, "ip_address": "999.1.1.2"})
    )
    assert changed.status_code == 422


@pytest.mark.parametrize("status", ["offline", "maintenance"])
def test_leaving_online_clears_detection(client, add_device, streams, status):
    device_id = add_device(1)
    client.put(f"/api/devices/{device_id}/face-detection", json={"enabled": True})
    assert streams.detecting == {device_id}
    client.put(f"/api/devices/{device_id}", json=device_data(status=status))
    assert not streams.detecting
    assert client.put(f"/api/devices/{device_id}/face-detection", json={"enabled": True}).status_code == 409
    assert client.put(f"/api/devices/{device_id}/face-detection", json={"enabled": False}).status_code == 200


def test_rest_delete_clears_detection(client, add_device, streams):
    device_id = add_device(1)
    streams.detecting.add(device_id)
    client.delete(f"/api/devices/{device_id}")
    assert not streams.detecting


def test_shared_password_never_leaves_the_backend(client, add_device):
    add_device(1)
    for path in ("/health", "/api/devices", "/api/ai/camera-summary"):
        response = client.get(path)
        assert response.status_code == 200
        assert "shared-secret" not in response.text


def test_docs_page_lists_endpoints(client):
    response = client.get("/docs")
    assert response.status_code == 200
    assert "/api/devices" in response.text
    assert "{{" not in response.text


def test_only_the_dev_server_gets_cors_headers(client):
    def allowed_origin(origin):
        return client.get("/api/devices", headers={"Origin": origin}).headers.get("access-control-allow-origin")

    assert allowed_origin("http://localhost:5173") == "http://localhost:5173"
    assert allowed_origin("http://evil.example") is None


def test_mcp_accepts_only_known_hosts(client):
    def status(host):
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        headers = {"Accept": "application/json, text/event-stream", "Host": host}
        return client.post("/mcp/", json=body, headers=headers).status_code

    assert [status(h) for h in ("localhost:8000", "127.0.0.1:8000", "[::1]:8000", "backend:8000")] == [200] * 4
    assert status("evil.example") == 421


def _simple_delete(client, device_id, path, **headers):
    """瀏覽器不必預檢就能跨站送出的刪除請求。"""
    if path == "/api/mcp":
        call = {"name": "delete_camera", "arguments": {"device_id": device_id}}
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": call})
        return client.post(path, content=body, headers={"Content-Type": "text/plain", **headers})
    return client.delete(f"{path}/{device_id}", headers=headers)


@pytest.mark.parametrize("path", ["/api/mcp", "/api/devices"])
@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "null"}, 403),  # 沙盒 iframe
        ({"Origin": "http://localhost:9999"}, 403),  # 本機的其他網站
        ({"Origin": "http://localhost:8000.evil.example"}, 403),
        ({"Origin": "http://evil.example:8000", "Host": "evil.example:8000"}, 421),  # DNS rebinding
        ({"Host": "127.0.0.1.evil.example"}, 421),
        ({"Host": "[bad"}, 421),
    ],
)
def test_other_websites_cannot_change_anything(client, add_device, path, headers, expected):
    device_id = add_device(1)
    assert _simple_delete(client, device_id, path, **headers).status_code == expected
    assert client.get(f"/api/devices/{device_id}").status_code == 200


@pytest.mark.parametrize("path", ["/api/mcp", "/api/devices"])
@pytest.mark.parametrize(
    "headers",
    [
        {},  # Agent 與命令列工具不帶 Origin
        {"Origin": "http://localhost:8000"},
        {"Origin": "http://localhost:5173"},  # Vite 開發伺服器
        {"Origin": "http://192.168.1.20:3000", "Host": "192.168.1.20:3000"},  # 開放區網後以 IP 連線
        {"Origin": "http://[::1]:3000", "Host": "[::1]:3000"},
    ],
)
def test_own_pages_and_tools_can_make_changes(client, add_device, path, headers):
    device_id = add_device(1)
    assert _simple_delete(client, device_id, path, **headers).status_code in (200, 204)
    assert client.get(f"/api/devices/{device_id}").status_code == 404


def test_other_websites_cannot_read_through_dns_rebinding(client):
    assert client.get("/api/devices", headers={"Host": "evil.example"}).status_code == 421


def test_extra_host_names_can_be_allowed(db, streams):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    app = create_app(Settings(allowed_hosts="Monitor.lan, other"), streams)
    with TestClient(app, base_url="http://monitor.lan:3000") as client:
        assert client.get("/api/devices").status_code == 200
        assert client.get("/api/devices", headers={"Host": "evil.example"}).status_code == 421


@pytest.mark.parametrize("stored", ["aa:bb:cc:dd:ee:ff", "AA-BB-CC-DD-EE-FF", "aabbccddeeff"])
def test_mac_stored_in_another_format_still_counts_as_duplicate(client, add_device, stored):
    add_device(1, mac_address=stored)
    other = add_device(2)
    created = client.post("/api/devices", json=device_data(3, mac_address="aa:bb:cc:dd:ee:ff"))
    updated = client.put(f"/api/devices/{other}", json=device_data(2, mac_address="AA:BB:CC:DD:EE:FF"))
    for response in (created, updated):
        assert (response.status_code, response.json()["detail"]) == (400, "MAC 位址已被其他裝置使用")


def test_scheme_is_saved_in_lower_case(client, db):
    from app.models import Device

    created = client.post("/api/devices", json=device_data(rtsp_url="RTSP://10.0.0.9/Live"))
    assert db.get(Device, created.json()["id"]).rtsp_url == "rtsp://10.0.0.9/Live"


def test_delete_during_an_update_never_leaves_the_stream_running(client, add_device, streams, monkeypatch):
    device_id = add_device(1)
    syncing = threading.Event()
    deleted = threading.Event()
    order = []

    def slow_sync(device):
        syncing.set()
        deleted.wait(0.5)  # 修正前，刪除會在這段時間內完成
        order.append("sync")

    def remove(_device_id):
        order.append("remove")
        deleted.set()

    monkeypatch.setattr(streams, "sync", slow_sync)
    monkeypatch.setattr(streams, "remove", remove)
    url = f"/api/devices/{device_id}"
    responses = []
    update = threading.Thread(
        target=lambda: responses.append(client.put(url, json=device_data(name="New")).status_code)
    )
    update.start()
    assert syncing.wait(5)
    assert client.delete(url).status_code == 204
    update.join(5)
    assert order == ["sync", "remove"]
    assert responses == [200]


@pytest.mark.parametrize("changes", [{"name": "New"}, {}], ids=["changed", "unchanged"])
def test_updating_a_device_deleted_meanwhile_is_not_found(db, streams, add_device, changes):
    from sqlalchemy import delete

    from app.config import Settings
    from app.database import SessionLocal
    from app.errors import DeviceNotFound
    from app.models import Device
    from app.schemas import DeviceWrite
    from app.services.devices import DeviceService

    device_id = add_device(1)
    service = DeviceService(db, streams, Settings())
    service.get(device_id)
    with SessionLocal() as other:
        other.execute(delete(Device))
        other.commit()
    with pytest.raises(DeviceNotFound):
        service.update(device_id, DeviceWrite(**device_data(**changes)))
    assert streams.synced == []


def test_waiting_writers_do_not_hold_database_connections(db, streams, add_device):
    from app.config import Settings
    from app.database import engine
    from app.services import devices

    device_id = add_device(1)
    db.rollback()
    before = engine.pool.checkedout()
    service = devices.DeviceService(db, streams, Settings())
    service.get(device_id)
    assert engine.pool.checkedout() == before + 1
    with devices._WRITE_LOCK:
        waiting = threading.Thread(target=service.delete, args=(device_id,))
        waiting.start()
        waiting.join(0.3)
        assert waiting.is_alive()
        assert engine.pool.checkedout() == before
    waiting.join(5)
    assert streams.removed == [device_id]
