from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, text

from app.config import Settings
from app.database import SessionLocal, engine
from app.main import create_app
from app.migrate import upgrade
from app.models import Device
from app.streaming import DeviceStream
from app.streaming.encoder import Image

SHARED_RTSP_URL = "rtsp://viewer:shared-secret@shared.example:554/live"


class FakeStreams:
    """不連線也不載入模型的串流服務，記錄收到的呼叫。"""

    def __init__(self):
        self.detecting: set[int] = set()
        self.synced: list[tuple[int, str]] = []
        self.removed: list[int] = []
        self.reconnected: list[int] = []
        self.online: set[int] = set()
        self.without_source: set[int] = set()
        self.disconnected: set[int] = set()

    def start(self): ...

    def stop(self): ...

    def sync(self, device):
        self.synced.append((device.id, device.status))
        if device.status == "online":
            self.online.add(device.id)
        else:
            self.online.discard(device.id)
            self.detecting.discard(device.id)

    def remove(self, device_id):
        self.removed.append(device_id)
        self.online.discard(device_id)
        self.detecting.discard(device_id)

    def any_connected(self):
        return bool(self.online)

    def has_source(self, device_id):
        return device_id not in self.without_source

    def reconnect(self, device_id):
        self.reconnected.append(device_id)

    def is_detection_enabled(self, device_id):
        return device_id in self.detecting

    def set_detection_enabled(self, device_id, enabled):
        (self.detecting.add if enabled else self.detecting.discard)(device_id)

    def status(self, device_id):
        connected = device_id in self.online
        detecting = device_id in self.detecting
        return DeviceStream(
            connected=connected,
            reason=None if connected else "not_online",
            last_frame_at=1_700_000_000.0 if connected else None,
            detecting=detecting,
            face_count=2 if detecting else None,
            detector_status="running" if detecting else "off",
            detector_error=None,
            stream_version="boot-1",
        )

    async def snapshot(self, device_id, width=None):
        return Image(f"jpeg {device_id} {width}".encode(), live=device_id not in self.disconnected)

    async def mjpeg(self, device_id):
        yield b"--frame\r\n"


@pytest.fixture(scope="session", autouse=True)
def _database():
    assert engine.url.database.endswith("_test"), "測試只能在 *_test 資料庫執行"
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    upgrade(engine)


@pytest.fixture
def db():
    with SessionLocal() as session:
        session.execute(delete(Device))
        session.commit()
        yield session


@pytest.fixture
def streams():
    return FakeStreams()


@pytest.fixture
def client(db, streams):
    settings = Settings(camera_rtsp_url=SHARED_RTSP_URL)
    # MCP 會檢查 Host，測試用戶端必須使用允許清單內的主機
    with TestClient(create_app(settings, streams), base_url="http://localhost:8000") as test_client:
        yield test_client


def device_data(index: int = 1, **overrides):
    return {
        "name": f"Camera {index}",
        "status": "online",
        "location": "1F",
        "ip_address": f"10.0.0.{index}",
        "mac_address": f"00:1A:C2:10:00:{index:02X}",
        "serial_number": f"SN-{index}",
        "model": "C200",
        "manufacturer": "SecureEye",
        "manufacture_date": "2024-01-15",
        "warranty_expiry": "2027-01-15",
        **overrides,
    }


@pytest.fixture
def add_device(db):
    """繞過驗證直接寫入資料庫，用來準備既有資料。"""

    def add(index: int = 1, **overrides) -> int:
        values = device_data(index, **overrides)
        for field in ("manufacture_date", "warranty_expiry"):
            values[field] = date.fromisoformat(values[field])
        device = Device(**values)
        db.add(device)
        db.commit()
        return device.id

    return add
