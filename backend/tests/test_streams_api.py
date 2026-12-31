import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

from .conftest import device_data


def test_startup_registers_every_device(db, add_device, streams):
    online, offline = add_device(1), add_device(2, status="offline")
    with TestClient(create_app(Settings(), streams)):
        assert sorted(streams.synced) == [(online, "online"), (offline, "offline")]


def test_create_and_update_are_synced(client, streams):
    device_id = client.post("/api/devices", json=device_data()).json()["id"]
    client.put(f"/api/devices/{device_id}", json=device_data(status="offline"))
    assert streams.synced == [(device_id, "online"), (device_id, "offline")]


CALLS = [
    ("get", "/stream", None),
    ("get", "/snapshot", None),
    ("post", "/reconnect", None),
    ("put", "/face-detection", {"enabled": True}),
]


@pytest.mark.parametrize(("method", "path", "body"), CALLS)
@pytest.mark.parametrize("problem", ["offline", "maintenance", "no_source"])
def test_unavailable_devices_get_409(client, add_device, streams, method, path, body, problem):
    if problem == "no_source":
        device_id = add_device(1)
        streams.without_source.add(device_id)
    else:
        device_id = add_device(1, status=problem)
    url = f"/api/devices/{device_id}"
    response = client.request(method, url + path, json=body)
    assert response.status_code == 409
    assert isinstance(response.json()["detail"], str)
    # 關閉偵測一律允許
    assert client.put(f"{url}/face-detection", json={"enabled": False}).status_code == 200


@pytest.mark.parametrize(("method", "path", "body"), CALLS)
def test_unknown_device_gets_404(client, method, path, body):
    assert client.request(method, f"/api/devices/999999{path}", json=body).status_code == 404


def test_reconnect(client, add_device, streams):
    device_id = add_device(1)
    assert client.post(f"/api/devices/{device_id}/reconnect").status_code == 202
    assert streams.reconnected == [device_id]


@pytest.mark.parametrize(
    ("width", "status"), [(159, 422), (160, 200), (1280, 200), (1281, 422), ("abc", 422)]
)
def test_snapshot_width_limits(client, add_device, width, status):
    device_id = add_device(1)
    response = client.get(f"/api/devices/{device_id}/snapshot", params={"width": width})
    assert response.status_code == status
    if status == 200:
        assert response.content == f"jpeg {device_id} {width}".encode()


def test_summary_has_old_and_new_fields(client, add_device, streams):
    first = add_device(1)
    add_device(2, status="offline")
    client.put(f"/api/devices/{first}", json=device_data(1))
    streams.online.add(first)
    streams.detecting.add(first)
    body = client.get("/api/ai/camera-summary").json()
    assert body["rtsp_connected"] is True
    assert (body["total_devices"], body["available_device_count"]) == (2, 1)
    assert body["detection_enabled_count"] == 1
    online, offline = body["devices"]
    assert online["stream_connected"] and online["available"] and online["connected"]
    assert online["face_count"] == 2 and online["detector_status"] == "running"
    assert online["last_frame_at"].startswith("2023-11-14T")
    assert online["stream_version"] == "boot-1"
    assert offline["reason"] == "not_online" and offline["last_frame_at"] is None


def test_snapshot_tells_camera_frames_from_placeholders(client, add_device, streams):
    device_id = add_device(1)
    path = f"/api/devices/{device_id}/snapshot"
    assert client.get(path).headers["x-frame-live"] == "true"
    streams.disconnected.add(device_id)
    assert client.get(path).headers["x-frame-live"] == "false"
