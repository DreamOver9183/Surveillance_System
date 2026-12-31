"""串流管線：以假的影像來源與偵測器驗證，不需要網路、模型或資料庫。"""

import asyncio
import hashlib
import itertools
import socket
import threading
import time
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from app.config import Settings
from app.streaming import StreamManager, encoder
from app.streaming.detector import DetectorStopped, PermanentDetectorError, YoloFaceDetector
from app.streaming.source import BACKOFF_SECONDS, CameraSource

SHARED = "rtsp://shared/live"


def wait_until(condition, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.005)
    return False


class FakeCamera:
    """可控制的攝影機。alive=False 時開啟失敗；drop() 讓目前的讀取失敗。"""

    def __init__(self, alive=True, fps=100):
        self.alive, self.fps = alive, fps
        self.opened_at: list[float] = []
        self.open_threads: set[int] = set()
        self.stalled = False
        self._dropped = False

    def drop(self):
        self.alive, self._dropped = False, True

    def open(self, _url):
        self.opened_at.append(time.monotonic())
        self._dropped = False
        return self

    def isOpened(self):
        return self.alive

    def read(self):
        time.sleep(1 / self.fps)
        while self.stalled:
            time.sleep(0.01)
        self.open_threads.add(threading.get_ident())
        return (False, None) if self._dropped else (True, np.full((72, 128, 3), 90, np.uint8))

    def release(self): ...


class FakeDetector:
    def __init__(self):
        self.error: Exception | None = None
        self.calls = 0

    def load(self, _should_stop): ...

    def detect(self, _frame):
        self.calls += 1
        if self.error:
            raise self.error
        return [(1, 1, 20, 20, 0.9)]


class Rig:
    def __init__(self, shared=SHARED, **detector_options):
        self.cameras: dict[str, FakeCamera] = {}
        self.sources: list[CameraSource] = []
        self.detector = FakeDetector()
        self.source_options = {"backoff": (0.02, 0.04), "stale_after": 0.3}
        self.manager = StreamManager(
            Settings(camera_rtsp_url=shared, face_detection_fps=50),
            detector=self.detector,
            source_factory=self._create,
            detector_options=detector_options,
        )
        self.manager.start()

    def camera(self, url=SHARED) -> FakeCamera:
        return self.cameras.setdefault(url, FakeCamera())

    def _create(self, url):
        source = CameraSource(url, open_capture=self.camera(url).open, **self.source_options)
        self.sources.append(source)
        return source

    def sync(self, device_id, url=None, status="online"):
        self.manager.sync(SimpleNamespace(id=device_id, rtsp_url=url, status=status))

    def connected(self, *ids):
        return wait_until(lambda: all(self.manager.status(i).connected for i in ids))


@pytest.fixture
def rig():
    rigs = []

    def create(**options):
        rigs.append(Rig(**options))
        return rigs[-1]

    yield create
    for item in rigs:
        item.manager.stop()


# ---- 來源 ----


def test_devices_with_the_same_url_share_one_capture_thread(rig):
    r = rig()
    r.sync(1)
    r.sync(2)
    r.sync(3, SHARED)
    r.sync(4, "rtsp://other/live")
    assert r.connected(1, 2, 3, 4)
    assert len(r.sources) == 2
    assert len(r.camera().open_threads) == 1


def test_changing_url_ends_the_old_source(rig):
    r = rig()
    r.sync(1, "rtsp://a/live")
    assert r.connected(1)
    old_version = r.manager.status(1).stream_version
    r.sync(1, "rtsp://b/live")
    assert r.sources[0].join(2)
    assert r.connected(1)
    assert r.manager.status(1).stream_version != old_version
    # 修改其他欄位不得中斷觀看
    version = r.manager.status(1).stream_version
    r.sync(1, "rtsp://b/live")
    assert r.manager.status(1).stream_version == version


def test_going_offline_and_back_changes_the_stream_version(rig):
    r = rig()
    r.sync(1)
    before = r.manager.status(1).stream_version
    r.sync(1, status="offline")
    assert r.manager.status(1).reason == "not_online"
    r.sync(1)
    assert r.manager.status(1).stream_version != before


def test_device_without_any_source(rig):
    r = rig(shared="")
    r.sync(1)
    status = r.manager.status(1)
    assert (status.connected, status.reason) == (False, "no_source")
    assert not r.manager.has_source(1)
    assert not r.sources


def test_malformed_shared_url_is_ignored_without_logging_the_password(rig, caplog):
    r = rig(shared="rtsp://admin:Abc123/x@10.0.0.5/live")
    r.sync(1)
    assert r.manager.status(1).reason == "no_source"
    assert "CAMERA_RTSP_URL" in caplog.text
    assert "Abc123" not in caplog.text


def test_shared_url_scheme_is_normalized(rig):
    r = rig(shared=SHARED.replace("rtsp://", "RTSP://"))
    r.sync(1)
    assert r.connected(1)
    assert r.sources[0].url == SHARED


def test_backoff_grows_and_reconnect_resets_it(rig):
    assert BACKOFF_SECONDS[0] == 1 and BACKOFF_SECONDS[-1] == 30
    r = rig()
    r.source_options["backoff"] = (0.05, 0.1, 0.2, 30)
    camera = r.camera()
    camera.alive = False
    r.sync(1)
    assert wait_until(lambda: len(camera.opened_at) == 4)
    gaps = [b - a for a, b in itertools.pairwise(camera.opened_at)]
    assert all(gap >= low for gap, low in zip(gaps, (0.05, 0.1, 0.2), strict=True))
    assert r.manager.status(1).reason == "unreachable"
    # 此時在等 30 秒；重新連線必須立即重試
    camera.alive = True
    r.manager.reconnect(1)
    assert r.connected(1)


def test_reconnect_does_not_interrupt_a_connected_source(rig):
    r = rig()
    r.sync(1)
    assert r.connected(1)
    r.manager.reconnect(1)
    time.sleep(0.1)
    assert len(r.camera().opened_at) == 1


def test_stalled_source_is_reported_as_disconnected(rig):
    r = rig()
    r.sync(1)
    assert r.connected(1)
    r.camera().stalled = True
    assert wait_until(lambda: r.manager.status(1).reason == "stalled")
    r.camera().stalled = False
    assert r.connected(1)


def test_capture_exception_does_not_kill_the_thread(rig):
    r = rig()
    camera = r.camera()
    original, failures = camera.read, [RuntimeError("bad frame")]

    def read():
        if failures:
            raise failures.pop()
        return original()

    camera.read = read
    r.sync(1)
    assert r.connected(1)
    assert len(camera.opened_at) == 2


def test_real_capture_uses_timeouts(monkeypatch):
    from app.streaming import source

    seen = {}
    monkeypatch.setattr(source, "probe_rtsp", lambda _url: None)
    monkeypatch.setattr(cv2, "VideoCapture", lambda url, api, params: seen.update(params=params))
    source.open_rtsp("rtsp://x/live")
    params = dict(zip(seen["params"][::2], seen["params"][1::2], strict=True))
    assert params[cv2.CAP_PROP_OPEN_TIMEOUT_MSEC] == 5000
    assert params[cv2.CAP_PROP_READ_TIMEOUT_MSEC] == 5000


@pytest.mark.parametrize("behaviour", ["refuse", "silent", "close"])
def test_dead_cameras_never_reach_opencv(monkeypatch, behaviour):
    """OpenCV 的開啟動作有全域鎖，沒有回應的攝影機不得進入。"""
    from app.streaming import source

    monkeypatch.setattr(cv2, "VideoCapture", lambda *_: pytest.fail("不應開啟"))
    monkeypatch.setattr(source.probe_rtsp, "__defaults__", (0.2,))
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        if behaviour == "refuse":
            server.close()
        elif behaviour == "close":
            threading.Thread(target=lambda: server.accept()[0].close(), daemon=True).start()
        with pytest.raises(OSError):
            source.open_rtsp(f"rtsp://user:pw@127.0.0.1:{port}/live")


def test_refused_connection_is_reported_as_unreachable(rig):
    r = rig()

    def refuse(_url):
        raise ConnectionRefusedError

    r.camera().open = refuse
    r.sync(1)
    assert wait_until(lambda: r.manager.status(1).reason == "unreachable")


# ---- 偵測 ----


def test_detection_failure_never_freezes_the_picture(rig):
    r = rig(retry_seconds=0.2)
    r.detector.error = RuntimeError("model exploded")
    r.sync(1)
    r.manager.set_detection_enabled(1, True)
    assert wait_until(lambda: r.manager.status(1).detector_status == "error")
    status = r.manager.status(1)
    assert status.connected and status.face_count is None and "自動重試" in status.detector_error
    version = r.sources[0].version
    assert wait_until(lambda: r.sources[0].version > version + 5)
    # 暫時性錯誤排除後自動恢復
    r.detector.error = None
    assert wait_until(lambda: r.manager.status(1).face_count == 1)
    assert r.manager.status(1).detector_error is None


def test_permanent_error_waits_for_the_user(rig):
    r = rig(retry_seconds=0.01)
    r.detector.error = PermanentDetectorError("模型檔驗證失敗")
    r.sync(1)
    r.manager.set_detection_enabled(1, True)
    assert wait_until(lambda: r.manager.status(1).detector_error == "模型檔驗證失敗")
    calls = r.detector.calls
    time.sleep(0.2)
    assert r.detector.calls == calls
    r.detector.error = None
    r.manager.set_detection_enabled(1, False)
    r.manager.set_detection_enabled(1, True)
    assert wait_until(lambda: r.manager.status(1).face_count == 1)


@pytest.mark.parametrize("action", ["disable", "remove"])
def test_shared_source_keeps_detecting_for_the_other_device(rig, action):
    r = rig()
    for device_id in (1, 2):
        r.sync(device_id)
        r.manager.set_detection_enabled(device_id, True)
    assert wait_until(lambda: r.manager.status(2).face_count == 1)
    if action == "disable":
        r.manager.set_detection_enabled(1, False)
    else:
        r.manager.remove(1)
    assert r.manager.status(1).face_count is None
    calls = r.detector.calls
    assert wait_until(lambda: r.detector.calls > calls + 3)
    assert r.manager.status(2).face_count == 1 and r.manager.status(2).connected


def test_only_devices_with_detection_report_faces(rig):
    r = rig()
    r.sync(1)
    r.sync(2)
    r.manager.set_detection_enabled(1, True)
    assert wait_until(lambda: r.manager.status(1).face_count == 1)
    assert r.manager.status(2).face_count is None
    assert r.manager.status(2).detector_status == "off"


@pytest.mark.parametrize("change", [{"status": "offline"}, None])
def test_detection_stops_with_the_last_device(rig, change):
    r = rig()
    r.sync(1)
    r.manager.set_detection_enabled(1, True)
    assert wait_until(lambda: r.detector.calls > 0)
    r.sync(1, **change) if change else r.manager.remove(1)
    time.sleep(0.05)
    calls = r.detector.calls
    time.sleep(0.1)
    assert r.detector.calls == calls


def test_detection_follows_the_device_to_its_new_source(rig):
    r = rig(shared="")
    r.sync(1, "rtsp://a/live")
    r.manager.set_detection_enabled(1, True)
    r.sync(1, "rtsp://b/live")
    assert r.manager.is_detection_enabled(1)
    assert wait_until(lambda: r.manager.status(1).face_count == 1)
    r.sync(1, None)
    assert not r.manager.is_detection_enabled(1)


# ---- 模型檔 ----


class FakeResponse:
    def __init__(self, data=b"", error=None):
        self.data, self.error = data, error

    def __enter__(self):
        return self

    def __exit__(self, *_): ...

    def read(self, _size):
        if self.error:
            raise self.error
        data, self.data = self.data, b""
        return data


@pytest.fixture
def model(tmp_path, monkeypatch):
    def create(response: FakeResponse, sha256=hashlib.sha256(b"good").hexdigest()):
        seen = {}

        def urlopen(_url, timeout):
            seen["timeout"] = timeout
            return response

        monkeypatch.setattr("urllib.request.urlopen", urlopen)
        settings = Settings(
            models_dir=tmp_path, yolo_face_model_url="http://x/m.pt", yolo_face_model_sha256=sha256
        )
        return YoloFaceDetector(settings), tmp_path, seen

    return create


def test_model_download_is_verified_and_atomic(model):
    detector, folder, seen = model(FakeResponse(b"good"))
    detector.ensure_file(lambda: False)
    assert [path.name for path in folder.iterdir()] == ["m.pt"]
    assert seen["timeout"] == 10
    detector.ensure_file(lambda: False)


@pytest.mark.parametrize(
    ("response", "stop", "expected"),
    [
        (FakeResponse(b"tampered"), False, PermanentDetectorError),
        (FakeResponse(error=TimeoutError()), False, TimeoutError),
        (FakeResponse(b"good"), True, DetectorStopped),
    ],
)
def test_failed_download_leaves_no_file(model, response, stop, expected):
    detector, folder, _ = model(response)
    with pytest.raises(expected):
        detector.ensure_file(lambda: stop)
    assert list(folder.iterdir()) == []


def test_existing_corrupt_model_is_a_permanent_error(model):
    detector, folder, _ = model(FakeResponse(b"good"))
    (folder / "m.pt").write_bytes(b"corrupt")
    with pytest.raises(PermanentDetectorError, match="驗證失敗"):
        detector.ensure_file(lambda: False)
    assert (folder / "m.pt").read_bytes() == b"corrupt"


# ---- 編碼與 MJPEG ----


def test_one_frame_is_encoded_once_for_all_viewers(rig, monkeypatch):
    r = rig()
    r.sync(1)
    r.sync(2)
    assert r.connected(1, 2)
    r.camera().stalled = True
    time.sleep(0.05)
    calls = []
    original = encoder.render_frame

    def slow(*args):
        calls.append(args)
        time.sleep(0.05)
        return original(*args)

    monkeypatch.setattr(encoder, "render_frame", slow)

    async def run():
        requests = [asyncio.create_task(r.manager.snapshot(1 + i % 2)) for i in range(8)]
        await asyncio.sleep(0.01)
        requests[0].cancel()  # 一位觀看者離線，不得影響其他人
        return await asyncio.gather(*requests, return_exceptions=True)

    results = asyncio.run(run())
    assert isinstance(results[0], asyncio.CancelledError)
    assert len({item.jpeg for item in results[1:]}) == 1
    assert len(calls) == 1


def test_snapshot_width(rig):
    r = rig()
    r.sync(1)
    assert r.connected(1)

    def size(width):
        data = asyncio.run(r.manager.snapshot(1, width)).jpeg
        return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR).shape[:2]

    assert size(64) == (36, 64)
    assert size(None) == (72, 128)
    assert size(999) == (72, 128)  # 不放大


@pytest.mark.parametrize(
    "end",
    [
        lambda r: r.manager.remove(1),
        lambda r: r.sync(1, status="maintenance"),
        lambda r: r.sync(1, "rtsp://b/live"),
    ],
)
def test_mjpeg_ends_when_the_device_leaves_its_source(rig, end):
    r = rig()
    r.sync(1)
    r.sync(2)
    assert r.connected(1)

    async def run():
        parts = 0
        async with asyncio.timeout(3):
            async for _ in r.manager.mjpeg(1):
                parts += 1
                if parts == 5:
                    end(r)
        return parts

    assert asyncio.run(run()) >= 5
    assert r.manager.status(2).connected
    assert not r.sources[0]._listeners


def test_mjpeg_keeps_sending_while_disconnected(rig):
    r = rig()
    r.camera().alive = False
    r.sync(1)

    async def run():
        stream = r.manager.mjpeg(1)
        started = time.monotonic()
        async with asyncio.timeout(5):
            parts = [await anext(stream) for _ in range(4)]
        await stream.aclose()
        return time.monotonic() - started, parts

    elapsed, parts = asyncio.run(run())
    assert parts[0] == b"--frame\r\n"
    assert all(b"image/jpeg" in part for part in parts[1:])
    assert 0.5 < elapsed < 4


def test_stop_is_bounded_even_if_a_camera_hangs(rig):
    r = rig()
    r.sync(1)
    assert r.connected(1)
    r.camera().stalled = True
    time.sleep(0.05)
    started = time.monotonic()
    r.manager.stop()
    assert time.monotonic() - started < 3.5
    r.camera().stalled = False


def test_placeholder_never_draws_the_password(rig, monkeypatch):
    r = rig(shared="rtsp://user:pw-123@10.0.0.1/live")
    r.camera("rtsp://user:pw-123@10.0.0.1/live").alive = False
    r.sync(1)
    drawn = []
    monkeypatch.setattr(cv2, "putText", lambda _frame, text, *_a, **_k: drawn.append(text))
    assert asyncio.run(r.manager.snapshot(1)).live is False
    assert any("user:***@" in text for text in drawn)
    assert not any("pw-123" in text for text in drawn)
